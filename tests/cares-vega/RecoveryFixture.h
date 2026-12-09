// SPDX-License-Identifier: GPL-3.0-only
// Test-only, deliberately seed known stale artifacts inside a new random root.
#pragma once
#include "RecoverablePrivateImages.h"
#include <sys/stat.h>
namespace immich::candidate {
namespace fixture {
inline bool absent(const std::string& path){
    struct stat st{};
    return ::lstat(path.c_str(),&st)==-1&&errno==ENOENT;
}
inline bool create(const std::string& path,std::string_view bytes){
    int fd=::open(path.c_str(),O_WRONLY|O_CREAT|O_EXCL|O_NOFOLLOW|O_CLOEXEC,0600);
    if(fd<0)return false;
    bool ok=bytes.empty()||::write(fd,bytes.data(),bytes.size())==static_cast<ssize_t>(bytes.size());
    return ::close(fd)==0&&ok;
}
inline bool matches(const std::string& path,std::string_view bytes){
    int fd=::open(path.c_str(),O_RDONLY|O_NOFOLLOW|O_NONBLOCK|O_CLOEXEC);
    if(fd<0)return false;
    struct stat st{};
    char data[32]{};
    bool ok=::fstat(fd,&st)==0&&S_ISREG(st.st_mode)&&st.st_uid==::geteuid()&&
        (st.st_mode&07777)==0600&&st.st_nlink==1&&st.st_size==static_cast<off_t>(bytes.size())&&
        bytes.size()<sizeof(data)&&::read(fd,data,sizeof(data))==static_cast<ssize_t>(bytes.size())&&
        std::string_view(data,bytes.size())==bytes;
    return ::close(fd)==0&&ok;
}
inline std::string recoveryFixture(){
    char path[]="/tmp/immich-recovery-fixture-XXXXXX";
    if(!::mkdtemp(path))return "FAIL root";
    const std::string base=path,root=base+"/store",foreign=base+"/foreign";
    const std::string session=root+"/immich-probe-Ab12Cd";
    const std::string full=session+"/immich-1.png",partial=session+"/immich-2.jpg",
        unknown=session+"/unexpected.txt";
    // Only the known test names, never a recursive traversal.
    auto cleanup=[&](){
        bool ok=true;
        for(const auto* p:{&full,&partial,&unknown,&foreign})
            if(::unlink(p->c_str())!=0&&errno!=ENOENT)ok=false;
        if(::rmdir(session.c_str())!=0&&errno!=ENOENT)ok=false;
        const auto lock=root+"/owner.lock";
        if(::unlink(lock.c_str())!=0&&errno!=ENOENT)ok=false;
        if(::rmdir(root.c_str())!=0&&errno!=ENOENT)ok=false;
        if(::rmdir(base.c_str())!=0)ok=false;
        return ok&&absent(base);
    };
    const char* result="FAIL setup";
    try{
        result=[&]()->const char*{
            ImageRecoveryRoot seed(root);
            if(!seed.open()||seed.recovered()!=0||::mkdir(session.c_str(),0700)!=0||
               !create(full,"ABC")||!create(partial,"")||!create(foreign,"foreign"))
                return "FAIL seed";
            RecoverablePrivateImages contender(root);
            if(contender.open()||!matches(full,"ABC")||!matches(partial,""))
                return "FAIL live owner";
            seed.close();
            if(!create(unknown,"sentinel"))return "FAIL sentinel";
            {
                RecoverablePrivateImages rejected(root);
                if(rejected.open()||!matches(full,"ABC")||!matches(partial,"")||
                   !matches(unknown,"sentinel")||!matches(foreign,"foreign"))
                    return "FAIL unknown refusal";
            }
            if(::unlink(unknown.c_str())!=0)return "FAIL sentinel removal";
            RecoverablePrivateImages recovered(root);
            if(!recovered.open()||recovered.recovered()!=2||
               !absent(full)||!absent(partial)||!absent(session)||!matches(foreign,"foreign"))
                return "FAIL stale recovery";
            auto fresh=recovered.put("immich-1","image/png","XYZ",3);
            if(!fresh||!matches(fresh->path,"XYZ")||!recovered.clear()||!absent(fresh->path))
                return "FAIL fresh lease";
            if(!recovered.open()||recovered.recovered()!=0||!recovered.clear()||!matches(foreign,"foreign"))
                return "FAIL clean reopen";
            return "PASS recovered 2; partial removed; live owner and unknown refused; foreign unchanged; clean reopen";
        }();
    }catch(...){result="FAIL exception";}
    if(!cleanup())return "FAIL fixture cleanup";
    return result;
}
}
}
