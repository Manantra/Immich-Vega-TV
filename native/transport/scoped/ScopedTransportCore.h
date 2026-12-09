// SPDX-License-Identifier: GPL-3.0-only
// Production candidate: no diagnostic identities, fixture routes or CA overrides.
#pragma once
#include "ScopedImageSession.h"
#include "ImageDimensions.h"
#include <openssl/evp.h>
#include <regex>
#include <stdexcept>

namespace immich::scoped {
inline constexpr char imageRoot[]="/tmp/immich-image-store-v1";
using Scope=candidate::ScopedImageSession::Scope;

inline std::optional<Scope> scopeFor(std::string_view value){
    if(value=="gallery")return Scope::gallery;
    if(value=="viewer")return Scope::viewer;
    return {};
}

// Defense in depth: the existing Session::begin independently validates
// origin, prefix, key, exact routes, methods and endpoint limits.
inline bool admitted(const std::string& path,const std::string& method,
                     const std::string& body,double bytes){
    constexpr std::size_t metadataCap=2*1024*1024;
    if(path.size()>256||!std::isfinite(bytes)||bytes<1||std::floor(bytes)!=bytes)return false;
    if(method=="POST")return path=="/search/metadata"&&!body.empty()&&body.size()<=16384&&bytes<=metadataCap;
    if(method!="GET"||!body.empty())return false;
    if(path=="/server/version")return bytes<=65536;
    if(path=="/albums")return bytes<=metadataCap;
    static const std::string uuid="[0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{12}";
    static const std::regex album("^/albums/"+uuid+"$");
    static const std::regex people(R"(^/people[?]withHidden=false&size=12&page=[1-9][0-9]{0,15}$)");
    static const std::regex thumb("^/assets/"+uuid+"/thumbnail[?]size=thumbnail$");
    static const std::regex preview("^/assets/"+uuid+"/thumbnail[?]size=preview$");
    if(std::regex_match(path,album)||std::regex_match(path,people)||std::regex_match(path,thumb))
        return bytes<=metadataCap;
    return std::regex_match(path,preview)&&bytes<=6*1024*1024;
}

inline std::string failure(const char* name){
    return std::string("done:{\"error\":\"")+name+"\"}";
}
inline std::string metadata(const transport::Response& response){
    if(response.error!=transport::Error::none)return failure(transport::errorName(response.error));
    if(response.status>=400&&response.status<=599)
        return "done:{\"error\":\"none\",\"status\":"+std::to_string(response.status)+",\"mime\":\"\",\"body\":\"\"}";
    if(response.status<200||response.status>=300||response.status==204||response.status==205||
       response.mime!="application/json"||response.body.empty()||response.body.size()>2*1024*1024)
        return failure("response");
    std::string encoded(4*((response.body.size()+2)/3)+1,'\0');
    const auto n=EVP_EncodeBlock(reinterpret_cast<unsigned char*>(encoded.data()),
        reinterpret_cast<const unsigned char*>(response.body.data()),static_cast<int>(response.body.size()));
    if(n<0)throw std::runtime_error("metadata encoding failed");
    encoded.resize(static_cast<std::size_t>(n));
    return "done:{\"error\":\"none\",\"status\":"+std::to_string(response.status)+
        ",\"mime\":\"application/json\",\"body\":\""+encoded+"\"}";
}

class ScopedTransportCore final {
public:
    // Root and performer are compile-time adapter choices, never bridge inputs.
    // Host tests supply a disposable root and synthetic performer.
    ScopedTransportCore(std::string root,candidate::ManagedSession::Perform perform)
        :root_(std::move(root)),session_(root_,[perform=std::move(perform)](
            const transport::Request& r,const std::atomic_bool& stop){
            auto response=perform(r,stop);
            if(stop.load())return transport::Response{transport::Error::cancelled,0,{}};
            constexpr std::string_view thumb="/thumbnail?size=thumbnail",preview="/thumbnail?size=preview";
            const std::string_view path=r.path;
            const auto ends=[&](std::string_view suffix){
                return path.size()>=suffix.size()&&path.substr(path.size()-suffix.size())==suffix;
            };
            // Only successful photo routes; HTTP failures and metadata keep
            // their existing suppression/admission behavior in the owner.
            if(response.error==transport::Error::none&&response.status>=200&&response.status<300&&
               response.status!=204&&response.status!=205&&(ends(thumb)||ends(preview))){
                if(response.body.size()>r.maxBytes)return transport::Response{transport::Error::limit,0,{}};
                const auto admission=admitImage(response.mime,response.body,ends(preview));
                if(admission==ImageAdmission::limit)return transport::Response{transport::Error::limit,0,{}};
                // Owner maps this to its existing invalid-response envelope;
                // do not hand any rejected bytes to a private file owner.
                if(admission==ImageAdmission::invalid)return transport::Response{transport::Error::none,response.status,{}};
            }
            return response;
        }){}
    std::string open(std::string origin,std::string prefix,std::string key,std::string_view scope){
        struct Wipe {std::string& value;~Wipe(){if(!value.empty())OPENSSL_cleanse(value.data(),value.size());}} wipe{key};
        const auto selected=scopeFor(scope);
        if(!selected)return {};
        try{
            if(::mkdir(root_.c_str(),0700)!=0&&errno!=EEXIST)return {};
            // ScopedImageSession validates directory owner, mode and no-follow
            // lock, then recovers both stores before admitting a new token.
            return session_.open(std::move(origin),std::move(prefix),key,*selected);
        }catch(...){return {};}
    }
    bool switchScope(const std::string& token,std::string_view scope){
        const auto selected=scopeFor(scope);
        try{return selected&&session_.switchScope(token,*selected);}catch(...){return false;}
    }
    std::string start(const std::string& token,const std::string& id,const std::string& path,
                      const std::string& method,const std::string& body,double bytes){
        try{
            if(!admitted(path,method,body,bytes))return "invalid_input";
            return session_.start(token,id,path,method,body,bytes);
        }catch(...){return "setup";}
    }
    std::string take(const std::string& token,const std::string& id){
        try{
            auto result=session_.take(token,id);
            if(!result.response)return std::string_view(result.error)=="response"?failure("response"):result.error;
            if(!result.file)return metadata(*result.response);
            const auto& file=*result.file;
            // Do not allow arbitrary JSON text from a path or media type.
            // File owners generate restricted names below the fixed root.
            if(file.path.rfind(root_+"/",0)!=0||
               file.path.find_first_not_of("/abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789-_.")!=std::string::npos||
               (file.mime!="image/png"&&file.mime!="image/jpeg"&&file.mime!="image/webp")||
               file.sha256.size()!=64||file.sha256.find_first_not_of("0123456789abcdef")!=std::string::npos)
                throw std::runtime_error("invalid file envelope");
            return "file:{\"status\":"+std::to_string(result.response->status)+
                ",\"mime\":\""+file.mime+"\",\"byteLength\":"+std::to_string(file.bytes)+
                ",\"path\":\""+file.path+"\",\"sha256\":\""+file.sha256+"\"}";
        }catch(...){session_.close(token);return "setup";}
    }
    bool release(const std::string& token,const std::string& id){
        try{return session_.releaseImage(token,id);}catch(...){return false;}
    }
    bool cancel(const std::string& token,const std::string& id){
        try{return session_.cancel(token,id);}catch(...){return false;}
    }
    bool close(const std::string& token){
        try{return session_.close(token);}catch(...){return false;}
    }
private:
    const std::string root_;
    candidate::ScopedImageSession session_;
};
}
