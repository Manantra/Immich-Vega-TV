// SPDX-License-Identifier: GPL-3.0-only
#include "ImmichTransportProbe.h"
#include <curl/curl.h>
#include <chrono>
namespace ImmichTransportProbeTurboModule {
namespace http=immich::transport;
namespace {
constexpr auto origin="https://127.0.0.1:18786";
constexpr auto key="immich-vega-synthetic-network-test";
}
ImmichTransportProbe::ImmichTransportProbe():session_([](const http::Request& request,const std::atomic_bool& stop){
    // No arbitrary destination, credentials or trust settings from JS.
    if(request.origin!=origin||request.apiKey!=key||
       (request.path!="/api/albums"&&request.path!="/api/server/version"))
        return http::Response{http::Error::invalid_input,0,{}};
    http::Request local=request;
    local.caFile="/pkg/assets/transport-probe-ca.pem";
    return http::perform(local,stop);
}){}
std::string ImmichTransportProbe::resolverVersion(){
    const auto* info=curl_version_info(CURLVERSION_NOW);
    return info && info->ares && (info->features&CURL_VERSION_ASYNCHDNS) &&
        std::string(info->version)=="8.23.0" && std::string(info->ares)=="1.34.9"
        ? "curl 8.23.0 c-ares 1.34.9" : "resolver mismatch";
}
std::string ImmichTransportProbe::openProbe(){
    try{return session_.open(origin,"/api",key);}catch(...){return {};}
}
std::string ImmichTransportProbe::startProbe(std::string token,std::string id,std::string path){
    return session_.start(token,id,path,"GET","",65536);
}
std::string ImmichTransportProbe::takeProbe(std::string token,std::string id){
    auto result=session_.take(token,id);
    if(!result.response)return result.error;
    const auto& r=*result.response;
    if(r.error==http::Error::none&&r.status==200&&r.mime=="application/json"&&r.body=="{\"major\":2}")
        return "version 2";
    return std::string(http::errorName(r.error))+" "+std::to_string(r.status)+" "+std::to_string(r.body.size());
}
bool ImmichTransportProbe::cancelProbe(std::string token,std::string id){return session_.cancel(token,id);}
std::string ImmichTransportProbe::closeProbe(std::string token){
    auto started=std::chrono::steady_clock::now();
    if(!session_.close(token))return "invalid_session";
    const auto ms=std::chrono::duration_cast<std::chrono::milliseconds>(std::chrono::steady_clock::now()-started).count();
    return "closed "+std::to_string(ms)+"ms";
}
}
