// SPDX-License-Identifier: GPL-3.0-only
#include "FileImageSession.h"
#include <cassert>
#include <chrono>
#include <fstream>
#include <iostream>
using immich::candidate::FileImageSession;
using namespace immich::transport;
const char* path="/assets/12345678-1234-4234-8234-123456789002/thumbnail?size=preview";
std::string wait(FileImageSession& s,const std::string& t,const char* id){
    auto deadline=std::chrono::steady_clock::now()+std::chrono::seconds(3);
    while(std::chrono::steady_clock::now()<deadline){
        auto r=s.take(t,id);if(r!="pending")return r;
        std::this_thread::sleep_for(std::chrono::milliseconds(2));
    }
    return "timeout";
}
std::string file(const std::string& r){
    const std::string marker="\"path\":\"";
    assert(r.rfind("file:",0)==0&&r.find(marker)!=std::string::npos);
    auto start=r.find(marker)+marker.size();
    return r.substr(start,r.find('"',start)-start);
}
bool exists(const std::string& p){struct stat st{};return ::lstat(p.c_str(),&st)==0;}
int main(){
    std::atomic_bool stall{false},entered{false};
    FileImageSession s([&](const Request& r,const std::atomic_bool& stop){
        if(stall){entered=true;while(!stop)std::this_thread::sleep_for(std::chrono::milliseconds(1));return Response{Error::cancelled,0,{}};}
        if(r.path=="/api/server/version")return Response{Error::none,200,"{}","application/json"};
        return Response{Error::none,200,"ABC","image/png"};
    },[](const Response& r){return r.error==Error::cancelled?"cancelled":r.error==Error::limit?"limit":"metadata";});
    auto t=s.open("https://example.test","/api","synthetic");
    assert(!t.empty()&&s.open("https://example.test","/api","synthetic").empty());
    auto start=[&](const char* id,double limit=65536){return std::string(s.start(t,id,path,"GET","",limit));};
    assert(start("immich-1")=="none");
    auto a=file(wait(s,t,"immich-1"));
    assert(exists(a)&&s.take(t,"immich-1")=="invalid_request");
    assert(!s.releaseImage("wrong","immich-1"));
    assert(start("immich-2")=="none");
    assert(!s.releaseImage(t,"immich-1")); // worker owns file store
    auto b=file(wait(s,t,"immich-2"));
    assert(exists(b)&&start("immich-3")=="busy");
    assert(s.releaseImage(t,"immich-1")&&!exists(a));
    assert(start("immich-3",1)=="none"&&wait(s,t,"immich-3")=="limit");
    assert(start("immich-4")=="none");
    auto c=file(wait(s,t,"immich-4"));
    assert(s.close(t)&&!exists(b)&&!exists(c));
    auto old=t;t=s.open("https://example.test","/api","synthetic");
    assert(!t.empty()&&t!=old&&!s.close(old));
    assert(start("immich-4")=="none");
    auto d=file(wait(s,t,"immich-4"));
    assert(!s.releaseImage(old,"immich-4")&&exists(d));
    stall=true;assert(start("immich-5")=="none");
    auto deadline=std::chrono::steady_clock::now()+std::chrono::seconds(3);
    while(!entered&&std::chrono::steady_clock::now()<deadline)std::this_thread::sleep_for(std::chrono::milliseconds(1));
    assert(entered&&s.close(t)&&!exists(d));
    // A worker can finish writing just before the owner cancels. Its
    // unpublished file must still be removed when the result is suppressed.
    stall=false;t=s.open("https://example.test","/api","synthetic");
    assert(!t.empty()&&start("immich-1")=="none");
    auto first=file(wait(s,t,"immich-1"));
    auto pending=first.substr(0,first.find_last_of('/'))+"/immich-2.png";
    assert(start("immich-2")=="none");
    deadline=std::chrono::steady_clock::now()+std::chrono::seconds(3);
    while(!exists(pending)&&std::chrono::steady_clock::now()<deadline)std::this_thread::sleep_for(std::chrono::milliseconds(1));
    assert(exists(pending)&&s.cancel(t,"immich-2"));
    assert(wait(s,t,"immich-2")=="cancelled"&&!exists(pending)&&exists(first));
    assert(s.close(t)&&!exists(first));
    std::cout<<"PASS worker-owned image files, single request, two leases, cancellation, stale session and close\n";
}
