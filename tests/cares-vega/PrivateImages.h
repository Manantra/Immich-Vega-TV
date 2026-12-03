// SPDX-License-Identifier: GPL-3.0-only
// Evaluation only. Private per-session directory, bounded native file leases.
#pragma once
#include <array>
#include <cerrno>
#include <cstdlib>
#include <fcntl.h>
#include <sys/stat.h>
#include <unistd.h>
#include <string>
#include <string_view>
#include <optional>
#include <algorithm>
#include <openssl/sha.h>

namespace immich::candidate {
class PrivateImages {
public:
    static constexpr std::size_t maxBytes=6*1024*1024;
    struct Lease {std::string id,path,sha256;std::size_t bytes=0;};
    explicit PrivateImages(std::string root="/tmp"):root_(std::move(root)){}
    PrivateImages(const PrivateImages&)=delete;
    PrivateImages& operator=(const PrivateImages&)=delete;
    ~PrivateImages(){clear();}
    bool open(){
        if(!directory_.empty()||failed_)return false;
        // Fixed app-private sandbox root. No caller/remote-supplied path.
        std::string path=root_+"/immich-probe-XXXXXX";
        if(!::mkdtemp(path.data()))return false;
        try{directory_=path;}catch(...){::rmdir(path.c_str());return false;}
        struct stat st{};
        if(::lstat(path.c_str(),&st)!=0||!S_ISDIR(st.st_mode)||(st.st_mode&0777)!=0700){
            clear();return false;
        }
        return true;
    }
    bool available()const noexcept{
        return !failed_&&!directory_.empty()&&count()<files_.size();
    }
    std::size_t count()const noexcept{
        return static_cast<std::size_t>(std::count_if(files_.begin(),files_.end(),[](const auto& f){return f.has_value();}));
    }
    std::optional<Lease> put(const std::string& id,const std::string& mime,std::string_view data,std::size_t limit){
        if(!available()||!validId(id)||data.empty()||data.size()>maxBytes||data.size()>limit)return {};
        const char* ext=mime=="image/png"?".png":mime=="image/jpeg"?".jpg":mime=="image/webp"?".webp":nullptr;
        if(!ext)return {};
        for(const auto& f:files_)if(f&&f->id==id)return {};
        auto it=std::find_if(files_.begin(),files_.end(),[](const auto& f){return !f;});
        Lease lease{id,directory_+"/"+id+ext,"",data.size()};
        unsigned char digest[SHA256_DIGEST_LENGTH];
        if(!SHA256(reinterpret_cast<const unsigned char*>(data.data()),data.size(),digest))return {};
        constexpr char hex[]="0123456789abcdef";
        for(auto c:digest){lease.sha256+=hex[c>>4];lease.sha256+=hex[c&15];}
        // Prepare ownership before opening; no allocation needed for cleanup.
        *it=lease;
        int fd=::open(lease.path.c_str(),O_WRONLY|O_CREAT|O_EXCL|O_NOFOLLOW|O_CLOEXEC,0600);
        if(fd<0){it->reset();return {};}
        bool ok=true;
        std::size_t offset=0;
        while(offset<data.size()){
            const auto n=::write(fd,data.data()+offset,data.size()-offset);
            if(n<0&&errno==EINTR)continue;
            if(n<=0){ok=false;break;}
            offset+=static_cast<std::size_t>(n);
        }
        struct stat st{};
        if(::fstat(fd,&st)!=0||!S_ISREG(st.st_mode)||(st.st_mode&0777)!=0600||
           st.st_nlink!=1||st.st_size!=static_cast<off_t>(data.size()))ok=false;
        if(::close(fd)!=0)ok=false;
        if(!ok){remove(*it);return {};}
        return lease;
    }
    bool release(const std::string& id)noexcept{
        for(auto& f:files_)if(f&&f->id==id)return remove(f);
        return false;
    }
    bool clear()noexcept{
        bool ok=true;
        for(auto& f:files_)if(f&&!remove(f))ok=false;
        if(!directory_.empty()){
            if(::rmdir(directory_.c_str())==0||errno==ENOENT)directory_.clear();
            else ok=false;
        }
        if(!ok)failed_=true;
        return ok&&!failed_;
    }
private:
    static bool validId(std::string_view id){
        constexpr std::string_view prefix="immich-";
        if(id.size()<=prefix.size()||id.size()>prefix.size()+20||id.substr(0,prefix.size())!=prefix||id[prefix.size()]=='0')return false;
        return std::all_of(id.begin()+prefix.size(),id.end(),[](char c){return c>='0'&&c<='9';});
    }
    bool remove(std::optional<Lease>& f)noexcept{
        if(::unlink(f->path.c_str())!=0&&errno!=ENOENT){failed_=true;return false;}
        f.reset();return true;
    }
    const std::string root_;
    std::string directory_;
    std::array<std::optional<Lease>,2> files_{};
    bool failed_=false;
};
}
