// SPDX-License-Identifier: GPL-3.0-only
// Host-only gallery-store candidate. The path is injected by an isolated
// synthetic host fixture, never by JS, a server or a remote request.
// One serial owner, no network/renderer access, no recursive cleanup.
#pragma once
#include "GalleryPageBudget.h"
#include <cerrno>
#include <charconv>
#include <cstdlib>
#include <dirent.h>
#include <fcntl.h>
#include <sys/file.h>
#include <sys/stat.h>
#include <unistd.h>
#include <openssl/sha.h>
#include <string>
#include <string_view>
#include <utility>

namespace immich::candidate {
class GalleryPrivatePage final {
public:
    using Budget=GalleryPageBudget;
    struct Lease {std::uint64_t id;std::string path,sha256;std::size_t bytes;};
    explicit GalleryPrivatePage(std::string root):rootPath_(std::move(root)){}
    GalleryPrivatePage(const GalleryPrivatePage&)=delete;
    GalleryPrivatePage& operator=(const GalleryPrivatePage&)=delete;
    ~GalleryPrivatePage(){close();releaseHandles();}

    // A one-shot owner. Reopening requires a new object and checked recovery.
    bool open(){
        if(attempted_||closed_)return false;
        attempted_=true;
        try{
            if(::mkdir(rootPath_.c_str(),0700)!=0&&errno!=EEXIST)return fail();
            root_=::open(rootPath_.c_str(),O_RDONLY|O_DIRECTORY|O_NOFOLLOW|O_CLOEXEC);
            struct stat st{};
            if(root_<0||::fstat(root_,&st)!=0||!directory(st))return fail();
            lock_=::openat(root_,"owner.lock",O_RDWR|O_CREAT|O_NOFOLLOW|O_NONBLOCK|O_CLOEXEC,0600);
            if(lock_<0||::fstat(lock_,&st)!=0||!regular(st)||st.st_size!=0||
               ::flock(lock_,LOCK_EX|LOCK_NB)!=0)return fail();
            if(!recover())return fail();
            std::string pattern=rootPath_+"/gallery-page-XXXXXX";
            // Allocate the name before creating the directory.
            if(!::mkdtemp(pattern.data()))return fail();
            const auto offset=rootPath_.size()+1;
            // sessionName_ is fixed-size and requires no allocation.
            std::copy_n(pattern.data()+offset,sessionName_.size(),sessionName_.data());
            session_=::openat(root_,sessionName_.data(),O_RDONLY|O_DIRECTORY|O_NOFOLLOW|O_CLOEXEC);
            if(session_<0||::fstat(session_,&st)!=0||!directory(st))return fail();
            sessionIdentity_=st;opened_=true;return true;
        }catch(...){return fail();}
    }
    std::optional<std::size_t> reserve(std::uint64_t id) noexcept {
        if(!opened_)return {};
        const auto limit=budget_.reserve(id);
        if(limit){pendingId_=id;pendingLimit_=*limit;}
        return limit;
    }
    // Called only by the serial native owner after the reserved response
    // has arrived. A future transport must use reserve's cap BEFORE reading.
    std::optional<Lease> writeReserved(std::uint64_t id,std::string_view mime,std::string_view data){
        if(!opened_||budget_.failed()||!pendingId_)return {};
        if(id!=pendingId_){fail();return {};}
        const char* ext=mime=="image/png"?".png":mime=="image/jpeg"?".jpg":mime=="image/webp"?".webp":nullptr;
        if(!ext||data.empty()||data.size()>pendingLimit_){discard(id);return {};}
        try{
            auto slot=std::find_if(files_.begin(),files_.end(),[](const File& f){return !f.id;});
            if(slot==files_.end()){fail();return {};}
            const auto name="thumb-"+std::to_string(id)+ext;
            Lease lease{id,rootPath_+"/"+sessionName_.data()+"/"+name,"",data.size()};
            unsigned char digest[SHA256_DIGEST_LENGTH];
            if(!SHA256(reinterpret_cast<const unsigned char*>(data.data()),data.size(),digest)){discard(id);return {};}
            constexpr char hex[]="0123456789abcdef";
            lease.sha256.reserve(64);
            for(auto c:digest){lease.sha256+=hex[c>>4];lease.sha256+=hex[c&15];}
            // All potentially allocating preparation precedes file creation.
            std::copy(name.begin(),name.end(),slot->name.begin());slot->id=id;
            const int fd=::openat(session_,slot->name.data(),O_WRONLY|O_CREAT|O_EXCL|O_NOFOLLOW|O_CLOEXEC,0600);
            if(fd<0){*slot=File{};fail();return {};}
            struct stat initial{};
            bool ok=::fstat(fd,&initial)==0&&regular(initial)&&initial.st_size==0;
            if(ok){slot->identity=initial;slot->known=true;}
            std::size_t offset=0;
            while(ok&&offset<data.size()){
                const auto n=::write(fd,data.data()+offset,data.size()-offset);
                if(n<0&&errno==EINTR)continue;
                if(n<=0){ok=false;break;}
                offset+=static_cast<std::size_t>(n);
            }
            struct stat completed{};
            if(::fstat(fd,&completed)!=0||!regular(completed)||!same(initial,completed)||
               completed.st_size!=static_cast<off_t>(data.size()))ok=false;
            if(::close(fd)!=0)ok=false;
            if(!ok||!budget_.commit(id,data.size())){fail();return {};}
            pendingId_=0;pendingLimit_=0;
            return lease;
        }catch(...){fail();return {};}
    }
    // Caller has confirmed no worker is using the store and no file exists
    // for the pending request. This host candidate has no concurrent worker.
    bool discard(std::uint64_t id)noexcept{
        if(!opened_||budget_.failed()||!pendingId_||id!=pendingId_){fail();return false;}
        if(!budget_.discardConfirmed(id))return fail();
        pendingId_=0;pendingLimit_=0;return true;
    }
    bool release(std::uint64_t id)noexcept{
        if(!opened_||!budget_.canRelease(id))return false;
        auto slot=std::find_if(files_.begin(),files_.end(),[id](const File& f){return f.id==id;});
        if(slot==files_.end()||!remove(*slot))return fail();
        if(!budget_.releaseConfirmed(id))return fail();
        return true;
    }
    bool close()noexcept{
        if(closed_)return clean_;
        closed_=true;opened_=false;
        // Only recorded, inode-matched files. Unexpected entries are left
        // untouched and prevent directory removal. No recursive traversal.
        bool ok=!budget_.failed();
        if(ok&&pendingId_){
            ok=budget_.discardConfirmed(pendingId_);
            if(ok){pendingId_=0;pendingLimit_=0;}
        }
        if(session_>=0){
            for(auto& f:files_)if(f.id){
                const auto id=f.id;
                if(!remove(f))ok=false;
                else if(!budget_.failed()&&!budget_.releaseConfirmed(id))ok=false;
            }
            struct stat st{};
            if(::fstatat(root_,sessionName_.data(),&st,AT_SYMLINK_NOFOLLOW)!=0||
               !directory(st)||!same(st,sessionIdentity_)||
               ::unlinkat(root_,sessionName_.data(),AT_REMOVEDIR)!=0)ok=false;
            if(::close(session_)!=0)ok=false;
            session_=-1;
        }else if(sessionName_[0])ok=false;
        if(!ok)budget_.invalidate();
        if(!releaseHandles()){ok=false;budget_.invalidate();}
        clean_=ok;return clean_;
    }
    std::size_t count()const noexcept{return budget_.count();}
    std::size_t chargedBytes()const noexcept{return budget_.chargedBytes();}
    std::size_t recovered()const noexcept{return recovered_;}
    bool failed()const noexcept{return budget_.failed();}
private:
    struct File {std::uint64_t id=0;std::array<char,40> name{};struct stat identity{};bool known=false;};
    struct RecoveryEntries {std::array<File,Budget::maxFiles> files{};std::size_t count=0;};
    bool fail()noexcept{budget_.invalidate();return false;}
    static bool directory(const struct stat& st)noexcept{
        return S_ISDIR(st.st_mode)&&(st.st_mode&07777)==0700&&st.st_uid==::geteuid();
    }
    static bool regular(const struct stat& st)noexcept{
        return S_ISREG(st.st_mode)&&(st.st_mode&07777)==0600&&st.st_uid==::geteuid()&&st.st_nlink==1;
    }
    static bool same(const struct stat& a,const struct stat& b)noexcept{
        return a.st_dev==b.st_dev&&a.st_ino==b.st_ino;
    }
    static bool pageName(std::string_view name)noexcept{
        constexpr std::string_view prefix="gallery-page-";
        if(name.size()!=prefix.size()+6||name.substr(0,prefix.size())!=prefix)return false;
        for(char c:name.substr(prefix.size()))if(!((c>='0'&&c<='9')||(c>='a'&&c<='z')||(c>='A'&&c<='Z')))return false;
        return true;
    }
    static std::uint64_t serial(std::string_view name)noexcept{
        constexpr std::string_view prefix="thumb-";
        const auto dot=name.find('.');
        if(dot==std::string_view::npos||dot<=prefix.size()||dot>prefix.size()+20||
           name.substr(0,prefix.size())!=prefix||name[prefix.size()]=='0')return 0;
        const auto ext=name.substr(dot);
        if(ext!=".png"&&ext!=".jpg"&&ext!=".webp")return 0;
        std::uint64_t result=0;
        const auto end=name.data()+dot;
        const auto parsed=std::from_chars(name.data()+prefix.size(),end,result);
        return parsed.ec==std::errc{}&&parsed.ptr==end?result:0;
    }
    static DIR* scan(int fd)noexcept{
        const int copy=::openat(fd,".",O_RDONLY|O_DIRECTORY|O_NOFOLLOW|O_CLOEXEC);
        if(copy<0)return nullptr;
        DIR* d=::fdopendir(copy);
        if(!d)::close(copy);
        return d;
    }
    bool scanRoot(std::array<char,20>& name,struct stat& identity)noexcept{
        DIR* d=scan(root_);if(!d)return false;
        bool ok=true,seenLock=false;
        struct stat lockIdentity{};
        if(::fstat(lock_,&lockIdentity)!=0)ok=false;
        while(ok){
            errno=0;const auto* e=::readdir(d);
            if(!e){if(errno)ok=false;break;}
            const std::string_view n(e->d_name);
            if(n=="."||n=="..")continue;
            struct stat st{};
            if(::fstatat(root_,e->d_name,&st,AT_SYMLINK_NOFOLLOW)!=0){ok=false;break;}
            if(n=="owner.lock"){
                if(seenLock||!regular(st)||st.st_size!=0||!same(st,lockIdentity)){ok=false;break;}
                seenLock=true;continue;
            }
            if(name[0]||!pageName(n)||!directory(st)){ok=false;break;}
            std::copy(n.begin(),n.end(),name.begin());identity=st;
        }
        if(::closedir(d)!=0)ok=false;
        return ok&&seenLock;
    }
    static bool scanPage(int fd,RecoveryEntries& entries)noexcept{
        DIR* d=scan(fd);if(!d)return false;
        GalleryRecoveryBudget budget;
        bool ok=true;
        while(ok){
            errno=0;const auto* e=::readdir(d);
            if(!e){if(errno)ok=false;break;}
            const std::string_view n(e->d_name);
            if(n=="."||n=="..")continue;
            const auto id=serial(n);
            struct stat st{};
            if(!id||entries.count>=entries.files.size()||
               std::any_of(entries.files.begin(),entries.files.end(),[id](const File& f){return f.id==id;})||
               ::fstatat(fd,e->d_name,&st,AT_SYMLINK_NOFOLLOW)!=0||!regular(st)||st.st_size<0||
               st.st_size>static_cast<off_t>(Budget::maxFileBytes)||!budget.observe(static_cast<std::size_t>(st.st_size))){
                ok=false;break;
            }
            auto& f=entries.files[entries.count++];f.id=id;f.identity=st;f.known=true;
            std::copy(n.begin(),n.end(),f.name.begin());
        }
        if(::closedir(d)!=0)ok=false;
        return ok;
    }
    static bool matches(int fd,const File& f,bool exactSize=false)noexcept{
        struct stat st{};
        return f.known&&::fstatat(fd,f.name.data(),&st,AT_SYMLINK_NOFOLLOW)==0&&
               regular(st)&&same(st,f.identity)&&(!exactSize||st.st_size==f.identity.st_size);
    }
    bool recover()noexcept{
        std::array<char,20> name{};struct stat identity{};
        if(!scanRoot(name,identity))return false;
        if(!name[0])return true;
        const int fd=::openat(root_,name.data(),O_RDONLY|O_DIRECTORY|O_NOFOLLOW|O_CLOEXEC);
        if(fd<0)return false;
        struct stat st{};RecoveryEntries entries;
        bool ok=::fstat(fd,&st)==0&&directory(st)&&same(st,identity)&&scanPage(fd,entries);
        // Entire validated directory, bounded names only. Recheck each inode
        // before removing it. Assumes no hostile same-UID concurrent writer.
        if(ok)for(std::size_t i=0;i<entries.count;++i){
            const auto& f=entries.files[i];
            if(!matches(fd,f,true)||::unlinkat(fd,f.name.data(),0)!=0){ok=false;break;}
            ++recovered_;
        }
        if(::close(fd)!=0)ok=false;
        if(ok&&(::fstatat(root_,name.data(),&st,AT_SYMLINK_NOFOLLOW)!=0||!directory(st)||
               !same(st,identity)||::unlinkat(root_,name.data(),AT_REMOVEDIR)!=0))ok=false;
        return ok;
    }
    bool remove(File& f)noexcept{
        if(!matches(session_,f)||::unlinkat(session_,f.name.data(),0)!=0)return false;
        f=File{};return true;
    }
    bool releaseHandles()noexcept{
        bool ok=true;
        if(lock_>=0){if(::close(lock_)!=0)ok=false;lock_=-1;}
        if(root_>=0){if(::close(root_)!=0)ok=false;root_=-1;}
        return ok;
    }
    const std::string rootPath_;
    int root_=-1,lock_=-1,session_=-1;
    std::array<char,20> sessionName_{};
    struct stat sessionIdentity_{};
    Budget budget_;
    std::array<File,Budget::maxFiles> files_{};
    std::uint64_t pendingId_=0;
    std::size_t pendingLimit_=0,recovered_=0;
    bool attempted_=false,opened_=false,closed_=false,clean_=false;
};
}
