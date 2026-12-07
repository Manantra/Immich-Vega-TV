// SPDX-License-Identifier: GPL-3.0-only
// Offline navigation fixture only. No network operation.
#include "ImmichTransportProbe.h"
#include "OfflineNavigationFixture.h"
#include <openssl/evp.h>
#include <utility>
namespace ImmichTransportProbeTurboModule {
namespace http=immich::transport;
using Scope=immich::candidate::ScopedImageSession::Scope;
namespace {
namespace fixture=immich::candidate::offline;
constexpr auto root="/tmp/immich-scoped-probe-v1";
std::optional<Scope> scopeFor(const std::string& value){
    if(value=="gallery")return Scope::gallery;
    if(value=="viewer")return Scope::viewer;
    return {};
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
ImmichTransportProbe::ImmichTransportProbe():session_(root,fixture::perform){}
std::string ImmichTransportProbe::resolverVersion(){return "offline-navigation-v1";}
std::string ImmichTransportProbe::openSession(std::string suppliedOrigin,std::string prefix,std::string suppliedKey,std::string scope){
    const auto selected=scopeFor(scope);
    if(suppliedOrigin!=fixture::origin||prefix!="/api"||(suppliedKey!=fixture::firstKey&&suppliedKey!=fixture::secondKey)||!selected)return {};
    try{
        if(!created_){if(::mkdir(root,0700)!=0)return {};created_=true;}
        return session_.open(std::move(suppliedOrigin),std::move(prefix),std::move(suppliedKey),*selected);
    }catch(...){return {};}
}
bool ImmichTransportProbe::switchScope(std::string token,std::string scope){
    const auto selected=scopeFor(scope);
    try{return selected&&session_.switchScope(token,*selected);}catch(...){return false;}
}
std::string ImmichTransportProbe::startRequest(std::string token,std::string id,std::string path,std::string method,std::string body,double maxBytes){
    if(!fixture::allowed(path)||method!="GET"||!body.empty()||(path=="/server/version"&&maxBytes>65536))return "invalid_input";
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
