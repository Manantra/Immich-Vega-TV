// SPDX-License-Identifier: GPL-3.0-only
// Synthetic diagnostic only. Never accepts a real Immich origin or key.
#include "ImmichTransportProbe.h"
#include <curl/curl.h>
#include <openssl/evp.h>
#include <utility>
namespace ImmichTransportProbeTurboModule {
namespace http=immich::transport;
using Scope=immich::candidate::ScopedImageSession::Scope;
namespace {
constexpr auto origin="https://127.0.0.1:18786";
constexpr auto key="immich-vega-synthetic-network-test";
constexpr auto root="/tmp/immich-scoped-probe-v1";
std::optional<Scope> scopeFor(const std::string& value){
    if(value=="gallery")return Scope::gallery;
    if(value=="viewer")return Scope::viewer;
    return {};
}
bool allowed(const std::string& path){
    if(path=="/server/version")return true;
    for(unsigned i=2;i<=13;++i){
        auto number=std::to_string(i);
        const auto base="/assets/12345678-1234-4234-8234-"+std::string(12-number.size(),'0')+number+"/thumbnail?size=";
        if(path==base+"thumbnail"||(i<=3&&path==base+"preview"))return true;
    }
    return false;
}
std::string error(const char* name){return std::string("done:{\"error\":\"")+name+"\"}";}
std::string terminal(const http::Response& response){
    if(response.error!=http::Error::none)return error(http::errorName(response.error));
    std::string encoded;
    if(response.status<400){
        if(response.mime!="application/json"||response.body.empty()||response.body.size()>65536)return error("response");
        encoded.resize(4*((response.body.size()+2)/3)+1);
        const auto n=EVP_EncodeBlock(reinterpret_cast<unsigned char*>(encoded.data()),
            reinterpret_cast<const unsigned char*>(response.body.data()),static_cast<int>(response.body.size()));
        if(n<0)return error("setup");
        encoded.resize(static_cast<std::size_t>(n));
    }
    return "done:{\"error\":\"none\",\"status\":"+std::to_string(response.status)+
        ",\"mime\":\""+(response.status<400?response.mime:"")+"\",\"body\":\""+encoded+"\"}";
}
}
ImmichTransportProbe::ImmichTransportProbe():session_(root,[](const http::Request& request,const std::atomic_bool& stop){
    if(request.origin!=origin||request.apiKey!=key||request.post||
       request.path.rfind("/api/",0)!=0||!allowed(request.path.substr(4)))
        return http::Response{http::Error::invalid_input,0,{}};
    http::Request local=request;
    local.caFile="/pkg/assets/transport-probe-ca.pem";
    return http::perform(local,stop);
}){}
std::string ImmichTransportProbe::resolverVersion(){
    const auto* info=curl_version_info(CURLVERSION_NOW);
    return info&&info->ares&&(info->features&CURL_VERSION_ASYNCHDNS)&&
        std::string(info->version)=="8.23.0"&&std::string(info->ares)=="1.34.9"
        ?"curl 8.23.0 c-ares 1.34.9":"resolver mismatch";
}
std::string ImmichTransportProbe::openSession(std::string suppliedOrigin,std::string prefix,std::string suppliedKey,std::string scope){
    const auto selected=scopeFor(scope);
    if(suppliedOrigin!=origin||prefix!="/api"||suppliedKey!=key||!selected)return {};
    try{
        if(::mkdir(root,0700)!=0&&errno!=EEXIST)return {};
        return session_.open(std::move(suppliedOrigin),std::move(prefix),std::move(suppliedKey),*selected);
    }catch(...){return {};}
}
bool ImmichTransportProbe::switchScope(std::string token,std::string scope){
    const auto selected=scopeFor(scope);
    try{return selected&&session_.switchScope(token,*selected);}catch(...){return false;}
}
std::string ImmichTransportProbe::startRequest(std::string token,std::string id,std::string path,std::string method,std::string body,double maxBytes){
    if(!allowed(path)||method!="GET"||!body.empty()||(path=="/server/version"&&maxBytes>65536))return "invalid_input";
    try{return session_.start(token,id,path,method,body,maxBytes);}catch(...){return "setup";}
}
std::string ImmichTransportProbe::takeRequest(std::string token,std::string id){
    try{
        auto result=session_.take(token,id);
        if(!result.response)return std::string_view(result.error)=="response"?error("response"):result.error;
        if(!result.file)return terminal(*result.response);
        const auto& file=*result.file;
        return "file:{\"status\":"+std::to_string(result.response->status)+
            ",\"mime\":\""+file.mime+"\",\"byteLength\":"+std::to_string(file.bytes)+
            ",\"path\":\""+file.path+"\",\"sha256\":\""+file.sha256+"\"}";
    }catch(...){session_.close(token);return "setup";}
}
bool ImmichTransportProbe::releaseImage(std::string token,std::string id){
    try{return session_.releaseImage(token,id);}catch(...){return false;}
}
bool ImmichTransportProbe::cancel(std::string token,std::string id){
    try{return session_.cancel(token,id);}catch(...){return false;}
}
bool ImmichTransportProbe::closeSession(std::string token){
    try{return session_.close(token);}catch(...){return false;}
}
}
