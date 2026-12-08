// SPDX-License-Identifier: GPL-3.0-only
// Host integration only: the injected performer substitutes a disposable
// local test CA. The SDK adapter never receives this injection.
#include "ScopedTransportCore.h"
#include <cassert>
#include <chrono>
#include <fstream>
#include <filesystem>
#include <array>
#include <iostream>
#include <iterator>
#include <thread>

namespace s=immich::scoped;
namespace t=immich::transport;
const std::string asset="/assets/12345678-1234-4234-8234-000000000002/thumbnail?size=";
static std::string poll(s::ScopedTransportCore& core,const std::string& token,const std::string& id){
    auto deadline=std::chrono::steady_clock::now()+std::chrono::seconds(6);
    while(std::chrono::steady_clock::now()<deadline){
        auto result=core.take(token,id);
        if(result!="pending")return result;
        std::this_thread::sleep_for(std::chrono::milliseconds(2));
    }
    assert(false&&"worker deadline");return {};
}
static std::string request(s::ScopedTransportCore& core,const std::string& token,const std::string& id,
                           const std::string& path,double limit=65536,const std::string& method="GET",const std::string& body=""){
    assert(core.start(token,id,path,method,body,limit)=="none");
    return poll(core,token,id);
}
static std::string filePath(const std::string& result,const std::string& root,const std::string& digest){
    assert(result.rfind("file:",0)==0&&result.size()<=512);
    assert(result.find("\"sha256\":\""+digest+"\"")!=std::string::npos);
    const auto start=result.find("\"path\":\"");
    assert(start!=std::string::npos);
    const auto end=result.find('"',start+8);
    assert(end!=std::string::npos);
    const auto path=result.substr(start+8,end-start-8);
    assert(path.rfind(root+"/",0)==0);
    std::ifstream input(path,std::ios::binary);
    assert(input.good());
    const std::string bytes((std::istreambuf_iterator<char>(input)),{});
    assert(bytes.size()>8&&bytes.substr(0,8)=="\x89PNG\r\n\x1a\n");
    unsigned char hash[SHA256_DIGEST_LENGTH];
    SHA256(reinterpret_cast<const unsigned char*>(bytes.data()),bytes.size(),hash);
    constexpr char hex[]="0123456789abcdef";
    std::string actual;
    for(unsigned char c:hash){actual+=hex[c>>4];actual+=hex[c&15];}
    assert(actual==digest);
    return path;
}
static std::string fixtureAsset(int suffix,const std::string& size="thumbnail"){
    return "/assets/12345678-1234-4234-8234-00000000000"+std::to_string(suffix)+"/thumbnail?size="+size;
}
static void noImageFiles(const std::string& root){
    for(const auto& item:std::filesystem::recursive_directory_iterator(root)){
        const auto status=item.symlink_status();
        if(std::filesystem::is_directory(status))continue;
        assert(std::filesystem::is_regular_file(status));
        const auto name=item.path().filename().string();
        assert((name=="owner.lock"||name=="scope.lock")&&item.file_size()==0);
    }
}
static bool absent(const std::string& path){
    struct stat st{};return ::lstat(path.c_str(),&st)==-1&&errno==ENOENT;
}
int main(int argc,char** argv){
    if(argc!=9)return 2;
    const std::string root=argv[1],origin=argv[2],mismatch=argv[3],ca=argv[4],wrong=argv[5],hashA=argv[6],hashB=argv[7],hashWide=argv[8];
    // This runner may only connect to a loopback fixture.
    for(const auto& url:{origin,mismatch})
        assert(std::regex_match(url,std::regex("^https://127[.]0[.]0[.]1:[0-9]{1,5}$")));
    std::string trust=ca;
    s::ScopedTransportCore core(root,[&](const t::Request& r,const std::atomic_bool& stop){
        assert(r.caFile=="/pkg/assets/immich-public-ca.pem"&&(r.origin==origin||r.origin==mismatch));
        auto local=r;
        local.caFile=trust; // host-only fixture injection; TLS verification stays on
        local.timeoutMs=4000;
        return t::perform(local,stop);
    });
    auto token=core.open(origin,"/api","synthetic-a","gallery");
    assert(!token.empty());
    assert(request(core,token,"immich-1","/server/version")==
        "done:{\"error\":\"none\",\"status\":200,\"mime\":\"application/json\",\"body\":\"e30=\"}");
    assert(request(core,token,"immich-2","/search/metadata",65536,"POST","{}")==
        "done:{\"error\":\"none\",\"status\":200,\"mime\":\"application/json\",\"body\":\"e30=\"}");
    assert(request(core,token,"immich-3","/albums")==s::failure("redirect"));
    auto first=filePath(request(core,token,"immich-4",asset+"thumbnail",512*1024),root,hashA);
    assert(core.switchScope(token,"viewer")&&absent(first));
    auto second=filePath(request(core,token,"immich-5",asset+"preview",6*1024*1024),root,hashA);
    assert(core.close(token)&&absent(second));
    auto next=core.open(origin,"/api","synthetic-b","gallery");
    assert(!next.empty()&&next!=token);
    assert(!core.close(token)&&!core.release(token,"immich-1"));
    auto third=filePath(request(core,next,"immich-1",asset+"thumbnail",512*1024),root,hashB);
    assert(first!=third&&second!=third);
    assert(core.release(next,"immich-1")&&absent(third)&&core.close(next));
    // Actual TLS failures must not produce leases or consume gallery slots.
    // Fourteen rejected requests exceed the number of simultaneous gallery files.
    next=core.open(origin,"/api","synthetic-a","gallery");
    assert(!next.empty());
    const std::string denied="done:{\"error\":\"none\",\"status\":403,\"mime\":\"\",\"body\":\"\"}";
    const std::array<std::string,7> outcomes={denied,s::failure("response"),
        s::failure("response"),s::failure("limit"),s::failure("redirect"),s::failure("response"),s::failure("limit")};
    for(int i=0;i<14;++i){
        const auto id="immich-"+std::to_string(i+1);
        assert(request(core,next,id,fixtureAsset(3+i%7),512*1024)==outcomes[i%7]);
        assert(!core.release(next,id));
        assert(core.take(next,id)=="invalid_request");
        noImageFiles(root);
    }
    const auto recovered=filePath(request(core,next,"immich-15",asset+"thumbnail",512*1024),root,hashA);
    assert(core.release(next,"immich-15")&&absent(recovered));
    assert(request(core,next,"immich-16","/people?withHidden=false&size=12&page=1")==denied);
    assert(request(core,next,"immich-17","/people?withHidden=false&size=12&page=2")==s::failure("response"));
    assert(request(core,next,"immich-18","/server/version")==
        "done:{\"error\":\"none\",\"status\":200,\"mime\":\"application/json\",\"body\":\"e30=\"}");
    assert(core.switchScope(next,"viewer"));
    auto wide=filePath(request(core,next,"immich-19",fixtureAsset(9,"preview"),6*1024*1024),root,hashWide);
    assert(core.release(next,"immich-19")&&absent(wide));
    assert(request(core,next,"immich-20",fixtureAsset(8,"preview"),6*1024*1024)==s::failure("limit"));
    assert(!core.release(next,"immich-20"));
    noImageFiles(root);
    assert(core.close(next));
    noImageFiles(root);
    // Wait for the independent TLS peer to report a flushed partial body
    // before cancelling. No sleeps as proof of network activity.
    const std::string partial="/assets/12345678-1234-4234-8234-000000000010/thumbnail?size=";
    auto awaitPartial=[](){
        std::string command;
        assert(std::getline(std::cin,command)&&command=="partial-ready");
    };
    next=core.open(origin,"/api","synthetic-a","gallery");
    assert(!next.empty());
    assert(core.start(next,"immich-1",partial+"thumbnail","GET","",512*1024)=="none");
    awaitPartial();
    assert(core.take(next,"immich-1")=="pending");
    assert(core.cancel(next,"immich-1"));
    assert(poll(core,next,"immich-1")==s::failure("cancelled"));
    assert(!core.release(next,"immich-1")&&core.take(next,"immich-1")=="invalid_request");
    noImageFiles(root);
    auto afterCancel=filePath(request(core,next,"immich-2",asset+"thumbnail",512*1024),root,hashA);
    assert(core.switchScope(next,"viewer")&&absent(afterCancel));
    auto held=filePath(request(core,next,"immich-3",asset+"preview",6*1024*1024),root,hashA);
    assert(core.start(next,"immich-4",partial+"preview","GET","",6*1024*1024)=="none");
    awaitPartial();
    assert(core.take(next,"immich-4")=="pending");
    assert(core.close(next)&&absent(held));
    assert(core.take(next,"immich-4")=="invalid_request");
    noImageFiles(root);
    auto replacement=core.open(origin,"/api","synthetic-b","gallery");
    assert(!replacement.empty()&&replacement!=next);
    assert(!core.close(next)&&!core.cancel(next,"immich-4"));
    auto afterClose=filePath(request(core,replacement,"immich-1",asset+"thumbnail",512*1024),root,hashB);
    assert(core.release(replacement,"immich-1")&&absent(afterClose)&&core.close(replacement));
    noImageFiles(root);
    std::cout<<"PASS partial image cancellation, active close, scope cleanup and replacement account\n";
    trust=wrong;
    next=core.open(origin,"/api","synthetic-a","gallery");
    assert(!next.empty());
    assert(request(core,next,"immich-1","/server/version")==s::failure("tls")&&core.close(next));
    trust=ca;
    next=core.open(mismatch,"/api","synthetic-a","gallery");
    assert(!next.empty());
    assert(request(core,next,"immich-1","/server/version")==s::failure("tls")&&core.close(next));
    std::cout<<"PASS scoped core real HTTPS metadata, files, account replacement, redirect, trust rejection and recovery after 17 rejected responses\n";
}
