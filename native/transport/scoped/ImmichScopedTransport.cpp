// SPDX-License-Identifier: GPL-3.0-only
#include "ImmichScopedTransport.h"
#include <openssl/crypto.h>
#include <utility>
namespace ImmichScopedTransportTurboModule {
ImmichScopedTransport::ImmichScopedTransport()
    :core_(immich::scoped::imageRoot,immich::transport::perform){}
std::string ImmichScopedTransport::openSession(std::string origin,std::string prefix,std::string key,std::string scope){
    struct Wipe {std::string& value;~Wipe(){if(!value.empty())OPENSSL_cleanse(value.data(),value.size());}} wipe{key};
    try{return core_.open(std::move(origin),std::move(prefix),key,scope);}catch(...){return {};}
}
bool ImmichScopedTransport::switchScope(std::string token,std::string scope){return core_.switchScope(token,scope);}
std::string ImmichScopedTransport::startRequest(std::string token,std::string id,std::string path,std::string method,std::string body,double bytes){
    return core_.start(token,id,path,method,body,bytes);
}
std::string ImmichScopedTransport::takeRequest(std::string token,std::string id){return core_.take(token,id);}
bool ImmichScopedTransport::releaseImage(std::string token,std::string id){return core_.release(token,id);}
bool ImmichScopedTransport::cancel(std::string token,std::string id){return core_.cancel(token,id);}
bool ImmichScopedTransport::closeSession(std::string token){return core_.close(token);}
}
