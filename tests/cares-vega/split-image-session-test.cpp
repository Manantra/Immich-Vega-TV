// SPDX-License-Identifier: GPL-3.0-only
#include "SplitImageSession.h"
#include <cassert>
#include <chrono>
#include <iostream>
using immich::candidate::SplitImageSession;
using namespace immich::transport;
const char* path="/assets/12345678-1234-4234-8234-123456789002/thumbnail?size=preview";
std::string wait(SplitImageSession& s,const std::string& token,const char* id){
    auto deadline=std::chrono::steady_clock::now()+std::chrono::seconds(3);
    while(std::chrono::steady_clock::now()<deadline){
        auto r=s.take(token,id);if(r!="pending")return r;
        std::this_thread::sleep_for(std::chrono::milliseconds(2));
    }
    return "timeout";
}
int main(){
    SplitImageSession s([](const Request& r,const std::atomic_bool&){
        if(r.path=="/api/server/version")return Response{Error::none,200,"{}","application/json"};
        return Response{Error::none,200,"ABC","image/png"};
    },[](const Response& r){return r.error==Error::cancelled?"cancelled":"metadata";});
    auto token=s.open("https://example.test","/api","synthetic");
    assert(!token.empty());
    const auto start=[&](const char* id,double limit=6*1024*1024){return std::string(s.start(token,id,path,"GET","",limit));};
    assert(start("immich-1")=="none");
    assert(s.takeImageBody(token,"immich-1").empty());
    const auto metadata="image:{\"status\":200,\"mime\":\"image/png\",\"byteLength\":3}";
    assert(wait(s,token,"immich-1")==metadata);
    assert(start("immich-2")=="busy");
    assert(s.take(token,"immich-1")=="invalid_request");
    assert(s.takeImageBody("wrong","immich-1").empty());
    assert(s.takeImageBody(token,"immich-2").empty());
    assert(!s.cancel("wrong","immich-1")&&!s.close("wrong"));
    assert(s.takeImageBody(token,"immich-1")=="QUJD");
    assert(s.takeImageBody(token,"immich-1").empty());
    assert(start("immich-1")=="invalid_input");
    assert(start("immich-2")=="none"&&wait(s,token,"immich-2")==metadata);
    assert(s.cancel(token,"immich-2")&&s.takeImageBody(token,"immich-2").empty());
    assert(start("immich-3",1)=="none");
    assert(wait(s,token,"immich-3")=="done:{\"error\":\"limit\"}");
    assert(s.takeImageBody(token,"immich-3").empty());
    assert(std::string(s.start(token,"immich-4","/server/version","GET","",65536))=="none");
    assert(wait(s,token,"immich-4")=="metadata");
    assert(start("immich-5")=="none"&&wait(s,token,"immich-5")==metadata);
    const auto old=token;
    assert(s.close(old));token=s.open("https://example.test","/api","synthetic");
    assert(!token.empty()&&token!=old);
    assert(start("immich-5")=="none"&&wait(s,token,"immich-5")==metadata);
    assert(s.takeImageBody(old,"immich-5").empty()&&!s.cancel(old,"immich-5"));
    assert(s.takeImageBody(token,"immich-5")=="QUJD"&&s.close(token));
    for(const auto& response:{
        Response{Error::none,200,"ABC","application/json"},
        Response{Error::none,200,"","image/png"},
        Response{Error::none,204,"ABC","image/png"},
        Response{Error::none,205,"ABC","image/png"},
        Response{Error::none,302,"ABC","image/png"}}){
        SplitImageSession invalid([response](const Request&,const std::atomic_bool&){return response;},
                                  [](const Response&){return std::string("unexpected");});
        auto t=invalid.open("https://example.test","/api","synthetic");
        assert(!t.empty()&&std::string(invalid.start(t,"immich-1",path,"GET","",65536))=="none");
        assert(wait(invalid,t,"immich-1")=="done:{\"error\":\"response\"}");
        assert(invalid.takeImageBody(t,"immich-1").empty()&&invalid.close(t));
    }
    {
        SplitImageSession denied([](const Request&,const std::atomic_bool&){
            return Response{Error::none,403,"private","application/json"};
        },[](const Response& response){assert(response.status==403);return std::string("http403");});
        auto t=denied.open("https://example.test","/api","synthetic");
        assert(!t.empty()&&std::string(denied.start(t,"immich-1",path,"GET","",65536))=="none");
        assert(wait(denied,t,"immich-1")=="http403"&&denied.takeImageBody(t,"immich-1").empty());
        assert(denied.close(t));
    }
    std::cout<<"PASS single image slot, one-shot body, cancellation, limits, stale token and metadata\n";
}
