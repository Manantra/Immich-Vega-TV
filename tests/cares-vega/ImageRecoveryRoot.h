// SPDX-License-Identifier: GPL-3.0-only
// Evaluation only. Dedicated private root, bounded stale-file recovery.
#pragma once
#include <array>
#include <cerrno>
#include <cstring>
#include <dirent.h>
#include <fcntl.h>
#include <sys/file.h>
#include <sys/stat.h>
#include <unistd.h>
#include <string>
#include <string_view>
#include <utility>

namespace immich::candidate {
class ImageRecoveryRoot {
public:
    // The path is fixed in the native module. The host test injects an isolated root.
    explicit ImageRecoveryRoot(std::string path):path_(std::move(path)){}
    ImageRecoveryRoot(const ImageRecoveryRoot&)=delete;
    ImageRecoveryRoot& operator=(const ImageRecoveryRoot&)=delete;
    ~ImageRecoveryRoot(){close();}
    const std::string& path()const noexcept{return path_;}
    bool open(){
        if(root_>=0)return false;
        if(::mkdir(path_.c_str(),0700)!=0&&errno!=EEXIST)return false;
        root_=::open(path_.c_str(),O_RDONLY|O_DIRECTORY|O_NOFOLLOW|O_CLOEXEC);
        if(root_<0)return false;
        struct stat st{};
        if(::fstat(root_,&st)!=0||!directory(st)){close();return false;}
        lock_=::openat(root_,"owner.lock",O_RDWR|O_CREAT|O_NOFOLLOW|O_CLOEXEC|O_NONBLOCK,0600);
        if(lock_<0||::fstat(lock_,&st)!=0||!regular(st)||st.st_size!=0||
           ::flock(lock_,LOCK_EX|LOCK_NB)!=0){close();return false;}
        // No root directory or lock unlink: another process could otherwise
        // open a different inode and hold a second lock concurrently.
        if(!recover()){close();return false;}
        return true;
    }
    void close()noexcept{
        if(lock_>=0){::close(lock_);lock_=-1;}
        if(root_>=0){::close(root_);root_=-1;}
    }
    std::size_t recovered()const noexcept{return recovered_;}
private:
    struct Entries{
        std::array<std::array<char,64>,2> names{};
        std::size_t count=0;
    };
    static bool directory(const struct stat& st){
        return S_ISDIR(st.st_mode)&&(st.st_mode&07777)==0700&&st.st_uid==::geteuid();
    }
    static bool regular(const struct stat& st){
        return S_ISREG(st.st_mode)&&(st.st_mode&07777)==0600&&st.st_uid==::geteuid()&&st.st_nlink==1;
    }
    static bool sessionName(std::string_view name){
        constexpr std::string_view prefix="immich-probe-";
        if(name.size()!=prefix.size()+6||name.substr(0,prefix.size())!=prefix)return false;
        for(char c:name.substr(prefix.size()))if(!((c>='a'&&c<='z')||(c>='A'&&c<='Z')||(c>='0'&&c<='9')))return false;
        return true;
    }
    static bool imageName(std::string_view name){
        constexpr std::string_view prefix="immich-";
        const auto dot=name.find('.');
        if(dot==std::string_view::npos||dot<=prefix.size()||dot>prefix.size()+20||
           name.substr(0,prefix.size())!=prefix||name[prefix.size()]=='0')return false;
        for(char c:name.substr(prefix.size(),dot-prefix.size()))if(c<'0'||c>'9')return false;
        const auto ext=name.substr(dot);
        return ext==".png"||ext==".jpg"||ext==".webp";
    }
    // Scan at most the allowed entries plus the first unexpected entry.
    // Validate the entire directory before unlinking anything in it.
    static bool enumerate(int fd,bool root,Entries& out){
        const int scan=::openat(fd,".",O_RDONLY|O_DIRECTORY|O_NOFOLLOW|O_CLOEXEC);
        if(scan<0)return false;
        DIR* d=::fdopendir(scan);
        if(!d){::close(scan);return false;}
        bool ok=true,seenLock=false;
        for(;;){
            errno=0;
            const auto* entry=::readdir(d);
            if(!entry){if(errno!=0)ok=false;break;}
            const std::string_view name(entry->d_name);
            if(name=="."||name=="..")continue;
            if(root&&name=="owner.lock"){seenLock=true;continue;}
            if((root?!sessionName(name):!imageName(name))||out.count>=(root?1:2)||name.size()>=out.names[0].size()){
                ok=false;break;
            }
            struct stat st{};
            if(::fstatat(fd,entry->d_name,&st,AT_SYMLINK_NOFOLLOW)!=0||
               (root?!directory(st):(!regular(st)||st.st_size<0||st.st_size>6*1024*1024))){
                ok=false;break;
            }
            std::memcpy(out.names[out.count++].data(),name.data(),name.size());
        }
        if(::closedir(d)!=0)ok=false;
        return ok&&(!root||seenLock);
    }
    bool recover(){
        recovered_=0;
        Entries sessions;
        if(!enumerate(root_,true,sessions))return false;
        if(!sessions.count)return true;
        const char* name=sessions.names[0].data();
        const int fd=::openat(root_,name,O_RDONLY|O_DIRECTORY|O_NOFOLLOW|O_CLOEXEC);
        if(fd<0)return false;
        struct stat st{};
        Entries images;
        bool ok=::fstat(fd,&st)==0&&directory(st)&&enumerate(fd,false,images);
        if(ok)for(std::size_t i=0;i<images.count;i++){
            // Never recurse or follow a symlink.
            if(::unlinkat(fd,images.names[i].data(),0)!=0){ok=false;break;}
            ++recovered_;
        }
        if(::close(fd)!=0)ok=false;
        if(ok&&::unlinkat(root_,name,AT_REMOVEDIR)!=0)ok=false;
        return ok;
    }
    std::string path_;
    int root_=-1,lock_=-1;
    std::size_t recovered_=0;
};
}
