// SPDX-License-Identifier: GPL-3.0-only
// Evaluation only. Inspect native-issued synthetic paths, never delete them.
#pragma once
#include <array>
#include <cstddef>
#include <utility>
#include <cerrno>
#include <cstdint>
#include <string>
#include <string_view>
#include <sys/stat.h>
#include <unistd.h>

namespace immich::candidate::offline {
class IssuedImageAudit final {
public:
    static constexpr std::size_t capacity=256;
    explicit IssuedImageAudit(std::string root):root_(std::move(root)){}
    bool record(const std::string& path,std::size_t bytes){
        if(failed_)return false;
        try{
            if(count_==capacity||!validPath(path)||!bytes||!safeDirectories()||
               !privateDirectory(path.substr(0,path.rfind('/'))))return fail();
            for(std::size_t i=0;i<count_;++i)if(paths_[i]==path)return fail();
            struct stat st{};
            if(::lstat(path.c_str(),&st)!=0||!S_ISREG(st.st_mode)||st.st_uid!=::geteuid()||
               (st.st_mode&07777)!=0600||st.st_nlink!=1||st.st_size<0||
               static_cast<std::uintmax_t>(st.st_size)!=bytes)return fail();
            paths_[count_++]=path;
            return true;
        }catch(...){return fail();}
    }
    // Call only after a successful scope transition or native session close.
    // ENOENT is the sole accepted negative result. Symlinks and other
    // errors are failures; permission denial is not proof of absence.
    bool absent(){
        if(failed_)return false;
        try{
            if(!safeDirectories())return fail();
            for(std::size_t i=0;i<count_;++i){
                const auto& path=paths_[i];
                const auto parent=path.substr(0,path.rfind('/'));
                struct stat st{};
                if(::lstat(parent.c_str(),&st)==0){
                    if(!privateDirectory(parent))return fail();
                }else if(errno!=ENOENT)return fail();
                if(::lstat(path.c_str(),&st)==0||errno!=ENOENT)return fail();
            }
            return true;
        }catch(...){return fail();}
    }
    bool finish(){
        if(!absent())return false;
        for(std::size_t i=0;i<count_;++i)paths_[i].clear();
        count_=0;
        return true;
    }
    bool failed()const noexcept{return failed_;}
    void invalidate()noexcept{failed_=true;}
    std::size_t count()const noexcept{return count_;}
private:
    bool fail()noexcept{failed_=true;return false;}
    static bool privateDirectory(const std::string& path){
        struct stat st{};
        return ::lstat(path.c_str(),&st)==0&&S_ISDIR(st.st_mode)&&
            st.st_uid==::geteuid()&&(st.st_mode&07777)==0700;
    }
    bool safeDirectories()const{
        return privateDirectory(root_)&&privateDirectory(root_+"/gallery")&&privateDirectory(root_+"/viewer");
    }
    bool validPath(std::string_view path)const{
        if(path.size()>512||path.substr(0,root_.size())!=root_)return false;
        path.remove_prefix(root_.size());
        std::string_view directoryPrefix,filePrefix;
        if(path.substr(0,9)=="/gallery/"){path.remove_prefix(9);directoryPrefix="gallery-page-";filePrefix="thumb-";}
        else if(path.substr(0,8)=="/viewer/"){path.remove_prefix(8);directoryPrefix="immich-probe-";filePrefix="immich-";}
        else return false;
        const auto slash=path.find('/');
        if(slash!=directoryPrefix.size()+6||path.substr(0,directoryPrefix.size())!=directoryPrefix)return false;
        for(char c:path.substr(directoryPrefix.size(),6))
            if(!((c>='0'&&c<='9')||(c>='a'&&c<='z')||(c>='A'&&c<='Z')))return false;
        path.remove_prefix(slash+1);
        if(path.substr(0,filePrefix.size())!=filePrefix)return false;
        path.remove_prefix(filePrefix.size());
        if(path.size()<5||path.size()>24||path.substr(path.size()-4)!=".png"||path.front()=='0')return false;
        for(char c:path.substr(0,path.size()-4))if(c<'0'||c>'9')return false;
        return true;
    }
    const std::string root_;
    std::array<std::string,capacity> paths_{};
    std::size_t count_=0;
    bool failed_=false;
};
}
