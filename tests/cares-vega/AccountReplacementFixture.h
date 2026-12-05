// SPDX-License-Identifier: GPL-3.0-only
// Offline test only. Run the same native ownership scenario on host and Vega.
#pragma once
#include "ScopedImageSession.h"
#include "RecoveryFixture.h"
#include <chrono>
namespace immich::candidate::fixture {
inline constexpr auto accountPass="PASS distinct keys; old worker joined; stale tokens refused; private files removed";
inline std::string accountReplacementFixture(){
    using S=ScopedImageSession;
    using Scope=S::Scope;
    using namespace immich::transport;
    char path[]="/tmp/immich-account-fixture-XXXXXX";
    if(!::mkdtemp(path))return "FAIL root";
    const std::string root=path;
    const std::string target="/assets/12345678-1234-4234-8234-123456789002/thumbnail?size=thumbnail";
    const std::string origin="https://example.test",a="synthetic-account-a",b="synthetic-account-b";
    const std::string oldBytes="old-account-synthetic-bytes",newBytes="new-account-synthetic-bytes";
    const auto now=[](){return std::chrono::steady_clock::now();};
    std::atomic_bool entered{false},stopped{false},unexpected{false};
    std::atomic_uint oldCalls{0},newCalls{0};
    const char* outcome="FAIL setup";
    try{
        outcome=[&]()->const char*{
            S s(root,[&](const Request& r,const std::atomic_bool& stop)->Response{
                if(r.origin!=origin||r.path!="/api"+target||r.post){unexpected=true;return {Error::invalid_input,0,{}};}
                if(r.apiKey==a){
                    if(++oldCalls==2){
                        entered=true;
                        const auto end=now()+std::chrono::seconds(3);
                        while(!stop&&now()<end)std::this_thread::sleep_for(std::chrono::milliseconds(1));
                        if(!stop){unexpected=true;return {Error::cancelled,0,{}};}
                        stopped=true; // Deliberately return late success.
                    }
                    return {Error::none,200,oldBytes,"image/png"};
                }
                if(r.apiKey==b){++newCalls;return {Error::none,200,newBytes,"image/png"};}
                unexpected=true;return {Error::invalid_input,0,{}};
            });
            auto wait=[&](const std::string& token,const std::string& id)->S::Poll{
                const auto end=now()+std::chrono::seconds(3);
                while(now()<end){auto r=s.take(token,id);if(std::string_view(r.error)!="pending")return r;
                    std::this_thread::sleep_for(std::chrono::milliseconds(2));}
                return {"timeout",{},{}};
            };
            auto start=[&](const std::string& token,const std::string& id){return std::string_view(s.start(token,id,target,"GET","",65536));};
            auto valid=[](const S::Poll& r){return std::string_view(r.error)=="none"&&r.response&&r.response->error==Error::none&&r.response->body.empty()&&r.file;};
            const auto old=s.open(origin,"/api",a,Scope::gallery);
            if(old.empty()||start(old,"immich-1")!="none")return "FAIL old open";
            auto first=wait(old,"immich-1");
            if(!valid(first)||!matches(first.file->path,oldBytes))return "FAIL old file";
            const auto oldFile=first.file->path;
            if(start(old,"immich-2")!="none")return "FAIL old worker";
            const auto end=now()+std::chrono::seconds(3);
            while(!entered&&now()<end)std::this_thread::sleep_for(std::chrono::milliseconds(1));
            if(!entered||!s.open(origin,"/api",b,Scope::gallery).empty())return "FAIL live replacement";
            if(!s.close(old)||!stopped||!absent(oldFile))return "FAIL old close";
            const auto fresh=s.open(origin,"/api",b,Scope::gallery);
            if(fresh.empty()||fresh==old||start(fresh,"immich-1")!="none")return "FAIL new open";
            if(s.cancel(old,"immich-1")||s.close(old)||s.switchScope(old,Scope::viewer))return "FAIL stale mutation";
            auto stale=s.take(old,"immich-1");
            if(std::string_view(stale.error)!="invalid_request"||stale.response||stale.file||start(old,"immich-2")!="invalid_session")return "FAIL stale request";
            auto next=wait(fresh,"immich-1");
            if(!valid(next)||next.file->path==oldFile||!absent(oldFile)||!matches(next.file->path,newBytes)||
               s.releaseImage(old,"immich-1")||!matches(next.file->path,newBytes)||oldCalls!=2||newCalls!=1||unexpected)return "FAIL new file";
            if(!s.close(fresh)||!absent(next.file->path))return "FAIL new close";
            return accountPass;
        }();
    }catch(...){outcome="FAIL exception";}
    // Only known lock names in the new private root; never recurse or delete unexpected data.
    bool clean=true;
    for(const auto* scope:{"gallery","viewer"}){
        const auto dir=root+"/"+scope,lock=dir+"/owner.lock";
        if(::unlink(lock.c_str())!=0&&errno!=ENOENT)clean=false;
        if(::rmdir(dir.c_str())!=0&&errno!=ENOENT)clean=false;
    }
    if(::unlink((root+"/scope.lock").c_str())!=0&&errno!=ENOENT)clean=false;
    if(::rmdir(root.c_str())!=0||!absent(root))clean=false;
    return clean?outcome:"FAIL fixture cleanup";
}
}
