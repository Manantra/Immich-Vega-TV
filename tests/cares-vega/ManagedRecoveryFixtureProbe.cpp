// SPDX-License-Identifier: GPL-3.0-only
#include "ImmichTransportProbe.h"
#include "RecoveryFixture.h"
#include <curl/curl.h>
#include <openssl/evp.h>
#include <utility>
namespace ImmichTransportProbeTurboModule {
namespace http=immich::transport;
namespace {
constexpr auto origin="https://127.0.0.1:18786";
constexpr auto key="immich-vega-synthetic-network-test";
bool allowed(const std::string& path){
    if(path=="/albums"||path=="/server/version")return true;
    const std::string first="/assets/12345678-1234-4234-8234-123456789002/thumbnail?size=";
    const std::string second="/assets/12345678-1234-4234-8234-123456789003/thumbnail?size=";
    const std::string jpeg="/assets/12345678-1234-4234-8234-123456789004/thumbnail?size=";
    const std::string webp="/assets/12345678-1234-4234-8234-123456789005/thumbnail?size=";
    return path==first+"thumbnail"||path==first+"preview"||
        path==second+"thumbnail"||path==second+"preview"||
        path==jpeg+"preview"||path==webp+"preview";
}
std::string terminal(const http::Response& response){
    if(response.error!=http::Error::none)
        return std::string("done:{\"error\":\"")+http::errorName(response.error)+"\"}";
    std::string encoded;
    if(response.status<400&&!response.body.empty()){
        if(response.body.size()>6*1024*1024)return "done:{\"error\":\"limit\"}";
        encoded.resize(4*((response.body.size()+2)/3)+1);
        const auto n=EVP_EncodeBlock(reinterpret_cast<unsigned char*>(encoded.data()),
            reinterpret_cast<const unsigned char*>(response.body.data()),static_cast<int>(response.body.size()));
        if(n<0)return "done:{\"error\":\"setup\"}";
        encoded.resize(static_cast<std::size_t>(n));
    }
    if(response.mime!="application/json"&&response.mime!="image/png"&&response.mime!="image/jpeg"&&response.mime!="image/webp"&&response.status<400)
        return "done:{\"error\":\"setup\"}";
    return "done:{\"error\":\"none\",\"status\":"+std::to_string(response.status)+
        ",\"mime\":\""+(response.status<400?response.mime:"")+"\",\"body\":\""+encoded+"\"}";
}
}
ImmichTransportProbe::ImmichTransportProbe():session_([](const http::Request& request,const std::atomic_bool& stop){
    if(request.origin!=origin||request.apiKey!=key||request.post||
       (request.path.rfind("/api/",0)!=0||!allowed(request.path.substr(4))))
        return http::Response{http::Error::invalid_input,0,{}};
    http::Request local=request;
    local.caFile="/pkg/assets/transport-probe-ca.pem";
    return http::perform(local,stop);
},terminal){}
std::string ImmichTransportProbe::recoveryFixture(){
    try{return immich::candidate::fixture::recoveryFixture();}catch(...){return "FAIL exception";}
}
double ImmichTransportProbe::recoveredCount(){return session_.recoveredCount();}
std::string ImmichTransportProbe::resolverVersion(){
    const auto* info=curl_version_info(CURLVERSION_NOW);
    return info && info->ares && (info->features&CURL_VERSION_ASYNCHDNS) &&
        std::string(info->version)=="8.23.0" && std::string(info->ares)=="1.34.9"
        ? "curl 8.23.0 c-ares 1.34.9" : "resolver mismatch";
}
std::string ImmichTransportProbe::openSession(std::string suppliedOrigin,std::string prefix,std::string suppliedKey){
    if(suppliedOrigin!=origin||prefix!="/api"||suppliedKey!=key)return {};
    try{return session_.open(std::move(suppliedOrigin),std::move(prefix),std::move(suppliedKey));}
    catch(...){return {};}
}
std::string ImmichTransportProbe::startRequest(std::string token,std::string id,std::string path,std::string method,std::string body,double maxBytes){
    if(!allowed(path)||method!="GET"||!body.empty())return "invalid_input";
    try{return session_.start(token,id,path,method,body,maxBytes);}catch(...){return "setup";}
}
std::string ImmichTransportProbe::takeRequest(std::string token,std::string id){
    try{
        return session_.take(token,id);
    }catch(...){return "setup";}
}
bool ImmichTransportProbe::releaseImage(std::string token,std::string id){
    try{return session_.releaseImage(token,id);}catch(...){return false;}
}
bool ImmichTransportProbe::cancel(std::string token,std::string id){return session_.cancel(token,id);}
bool ImmichTransportProbe::closeSession(std::string token){return session_.close(token);}
}
