// SPDX-License-Identifier: GPL-3.0-only
#include "ScopedTransportCore.h"
#include "StaticImageFixtures.h"
#include <cassert>
#include <chrono>
#include <iostream>
#include <thread>
#include <limits>
#include <fstream>
#include <iterator>
#include <vector>
namespace s=immich::scoped;
namespace t=immich::transport;
constexpr auto uuid="12345678-1234-4234-8234-000000000002";
const std::string base=std::string("/assets/")+uuid+"/thumbnail?size=";
const auto thumbnail=base+"thumbnail",preview=base+"preview";
static std::string poll(s::ScopedTransportCore& core,const std::string& token,const std::string& id){
    const auto deadline=std::chrono::steady_clock::now()+std::chrono::seconds(3);
    while(std::chrono::steady_clock::now()<deadline){
        auto result=core.take(token,id);
        if(result!="pending")return result;
        std::this_thread::sleep_for(std::chrono::milliseconds(1));
    }
    assert(false&&"worker deadline");return {};
}
static std::string filePath(const std::string& result){
    assert(result.rfind("file:",0)==0&&result.size()<=512);
    const auto start=result.find("\"path\":\"");
    assert(start!=std::string::npos);
    const auto end=result.find('"',start+8);
    assert(end!=std::string::npos);
    return result.substr(start+8,end-start-8);
}
static bool exists(const std::string& p){struct stat st{};return ::lstat(p.c_str(),&st)==0;}
int main(){
    constexpr auto small=512*1024,meta=2*1024*1024,large=6*1024*1024;
    assert(s::admitted("/server/version","GET","",65536));
    assert(s::admitted("/albums","GET","",meta));
    assert(s::admitted(std::string("/albums/")+uuid,"GET","",meta));
    assert(s::admitted("/people?withHidden=false&size=12&page=1","GET","",meta));
    assert(s::admitted("/search/metadata","POST","{}",meta));
    assert(s::admitted(thumbnail,"GET","",small)&&s::admitted(preview,"GET","",large));
    for(const auto& route:std::vector<std::string>{"/users/me","/assets","/albums?shared=true",
        "/people?withHidden=true&size=12&page=1",std::string("/people/")+uuid+"/thumbnail",
        std::string("/assets/")+uuid+"/original",std::string("/assets/")+uuid+"/video/playback",
        thumbnail+"&x=1",thumbnail+"\n","/albums/../server/version","https://other.invalid/api/albums",
        std::string("/albums\0/x",10)})
        assert(!s::admitted(route,"GET","",small));
    for(const auto& method:{"PUT","DELETE","PATCH","HEAD","POST"})
        assert(!s::admitted("/albums",method,"",meta));
    assert(!s::admitted("/search/metadata","POST","",meta));
    assert(!s::admitted("/search/metadata","POST",std::string(16385,'x'),meta));
    assert(!s::admitted("/albums","GET","{}",meta));
    for(double cap:{0.0,1.5,-1.0,std::numeric_limits<double>::infinity(),std::numeric_limits<double>::quiet_NaN(),double(meta+1)})
        assert(!s::admitted("/albums","GET","",cap));

    char temp[]="/tmp/immich-production-host-XXXXXX";
    assert(::mkdtemp(temp));const std::string root=temp;
    std::atomic_uint calls{0};std::atomic_bool entered{false},stall{false};
    auto performer=[&](const t::Request& r,const std::atomic_bool& stop)->t::Response{
        assert(r.origin=="https://example.test"&&r.caFile=="/pkg/assets/immich-public-ca.pem"&&!r.anonymous);
        assert(r.apiKey=="synthetic-a"||r.apiKey=="synthetic-b");
        assert(r.path.rfind("/photos/api/",0)==0&&r.timeoutMs==12000);
        ++calls;
        if(stall){
            entered=true;
            while(!stop.load())std::this_thread::sleep_for(std::chrono::milliseconds(1));
            return {t::Error::cancelled,0,{}};
        }
        if(r.path=="/photos/api/server/version")return {t::Error::none,200,"{}","application/json"};
        if(r.path=="/photos/api/search/metadata"){
            assert(r.post&&r.json=="{}"&&r.maxBytes==meta);
            return {t::Error::none,200,std::string(70000,' '),"application/json"};
        }
        if(r.path=="/photos/api/albums")return {t::Error::none,403,"private server error","text/plain"};
        assert(r.path=="/photos/api"+thumbnail||r.path=="/photos/api"+preview);
        return {t::Error::none,200,r.apiKey=="synthetic-a"?image_fixture::pngA:image_fixture::pngB,"image/png"};
    };
    {
        s::ScopedTransportCore core(root,performer);
        const auto token=core.open("https://example.test","/photos/api","synthetic-a","gallery");
        assert(!token.empty()&&core.open("https://example.test","/photos/api","synthetic-b","gallery").empty());
        assert(core.start(token,"immich-1",std::string("/people/")+uuid+"/thumbnail","GET","",small)=="invalid_input");
        assert(core.start(token,"immich-1",preview,"GET","",large)=="invalid_input");
        assert(core.start(token,"immich-1",thumbnail,"GET","",small+1)=="invalid_input");
        assert(calls==0);
        assert(core.start(token,"immich-1","/server/version","GET","",65536)=="none");
        assert(poll(core,token,"immich-1")=="done:{\"error\":\"none\",\"status\":200,\"mime\":\"application/json\",\"body\":\"e30=\"}");
        assert(core.start(token,"immich-2","/search/metadata","POST","{}",meta)=="none");
        auto json=poll(core,token,"immich-2");
        assert(json.rfind("done:{\"error\":\"none\",\"status\":200,",0)==0&&json.size()>90000);
        assert(core.start(token,"immich-3","/albums","GET","",meta)=="none");
        assert(poll(core,token,"immich-3")=="done:{\"error\":\"none\",\"status\":403,\"mime\":\"\",\"body\":\"\"}");
        assert(core.start(token,"immich-4",thumbnail,"GET","",small)=="none");
        auto firstResult=poll(core,token,"immich-4");auto first=filePath(firstResult);
        assert(exists(first)&&firstResult.find("image/png")!=std::string::npos&&firstResult.find("synthetic-a")==std::string::npos);
        assert(core.switchScope(token,"viewer")&&!exists(first));
        assert(core.start(token,"immich-5",preview,"GET","",large)=="none");
        auto second=filePath(poll(core,token,"immich-5"));assert(exists(second)&&second!=first);
        stall=true;
        assert(core.start(token,"immich-6",preview,"GET","",large)=="none");
        const auto deadline=std::chrono::steady_clock::now()+std::chrono::seconds(3);
        while(!entered&&std::chrono::steady_clock::now()<deadline)std::this_thread::sleep_for(std::chrono::milliseconds(1));
        assert(entered&&core.cancel(token,"immich-6"));
        assert(poll(core,token,"immich-6")==s::failure("cancelled"));
        assert(core.close(token)&&!exists(second));
        stall=false;
        const auto next=core.open("https://example.test","/photos/api","synthetic-b","gallery");
        assert(!next.empty()&&next!=token);
        assert(core.start(token,"immich-7",thumbnail,"GET","",small)=="invalid_session");
        assert(core.start(next,"immich-1",thumbnail,"GET","",small)=="none");
        auto third=filePath(poll(core,next,"immich-1"));
        assert(exists(third)&&third!=first&&!core.close(token)&&!core.release(token,"immich-1"));
        std::ifstream input(third,std::ios::binary);
        const std::string content((std::istreambuf_iterator<char>(input)),{});
        assert(content==image_fixture::pngB);input.close();
        assert(core.release(next,"immich-1")&&!exists(third)&&core.close(next));
    }
    assert(::unlink((root+"/gallery/owner.lock").c_str())==0&&::rmdir((root+"/gallery").c_str())==0);
    assert(::unlink((root+"/viewer/owner.lock").c_str())==0&&::rmdir((root+"/viewer").c_str())==0);
    assert(::unlink((root+"/scope.lock").c_str())==0&&::rmdir(root.c_str())==0);
    assert(::symlink("/tmp",root.c_str())==0);
    {
        s::ScopedTransportCore core(root,performer);
        const auto before=calls.load();
        assert(core.open("https://example.test","/photos/api","synthetic-a","gallery").empty());
        assert(calls==before);
    }
    assert(::unlink(root.c_str())==0);
    std::cout<<"PASS production scoped route policy, metadata/file envelopes, account replacement, cancellation and private-root rejection\n";
}
