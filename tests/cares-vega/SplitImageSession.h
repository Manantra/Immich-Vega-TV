// SPDX-License-Identifier: GPL-3.0-only
// Evaluation only. Own one worker or one completed image, never both.
#pragma once
#include "ManagedSession.h"
#include <openssl/evp.h>
#include <cstring>

namespace immich::candidate {
class SplitImageSession {
public:
    using Terminal=std::function<std::string(const Response&)>;
    SplitImageSession(ManagedSession::Perform perform,Terminal terminal)
        :session_(std::move(perform)),terminal_(std::move(terminal)){}
    std::string open(std::string origin,std::string prefix,std::string key){
        std::lock_guard<std::mutex> lock(owner_);
        if(slot_)return {};
        return session_.open(std::move(origin),std::move(prefix),std::move(key));
    }
    const char* start(const std::string& token,const std::string& id,const std::string& relative,
                      const std::string& method,const std::string& body,double maxBytes){
        std::lock_guard<std::mutex> lock(owner_);
        if(slot_)return "busy";
        try{
            auto next=std::make_unique<Slot>();
            next->token=token;next->id=id;
            // Underlying Session performs the full endpoint/size policy.
            next->image=method=="GET"&&relative.find("/thumbnail")!=std::string::npos;
            const auto* result=session_.start(token,id,relative,method,body,maxBytes);
            if(std::strcmp(result,"none")==0){
                next->limit=static_cast<std::size_t>(maxBytes);
                slot_=std::move(next);
            }
            return result;
        }catch(...){return "setup";}
    }
    std::string take(const std::string& token,const std::string& id){
        std::lock_guard<std::mutex> lock(owner_);
        if(!matches(token,id)||slot_->ready)return "invalid_request";
        auto result=session_.take(token,id);
        if(!result.response)return result.error;
        try{
            auto& response=*result.response;
            if(!slot_->image||response.error!=Error::none||response.status>=400){
                slot_.reset();
                return terminal_(response);
            }
            if(response.status<200||response.status>=300||response.status==204||response.status==205||
                (response.mime!="image/png"&&response.mime!="image/jpeg"&&response.mime!="image/webp")||
                response.body.empty()){
                slot_.reset();
                return "done:{\"error\":\"response\"}";
            }
            if(response.body.size()>slot_->limit||response.body.size()>6*1024*1024){
                slot_.reset();
                return "done:{\"error\":\"limit\"}";
            }
            const auto size=response.body.size();
            std::string payload(4*((size+2)/3)+1,'\0');
            const int n=EVP_EncodeBlock(reinterpret_cast<unsigned char*>(payload.data()),
                reinterpret_cast<const unsigned char*>(response.body.data()),static_cast<int>(size));
            if(n<0||static_cast<std::size_t>(n)!=4*((size+2)/3)){
                slot_.reset();return "setup";
            }
            payload.resize(static_cast<std::size_t>(n));
            const auto metadata="image:{\"status\":"+std::to_string(response.status)+
                ",\"mime\":\""+response.mime+"\",\"byteLength\":"+std::to_string(size)+"}";
            slot_->payload=std::move(payload);
            slot_->ready=true;
            return metadata;
        }catch(...){slot_.reset();return "setup";}
    }
    std::string takeImageBody(const std::string& token,const std::string& id){
        std::lock_guard<std::mutex> lock(owner_);
        if(!matches(token,id)||!slot_->ready)return {};
        auto body=std::move(slot_->payload);
        slot_.reset();
        return body;
    }
    bool cancel(const std::string& token,const std::string& id){
        std::lock_guard<std::mutex> lock(owner_);
        if(!matches(token,id))return false;
        if(slot_->ready){slot_.reset();return true;}
        return session_.cancel(token,id);
    }
    bool close(const std::string& token){
        std::lock_guard<std::mutex> lock(owner_);
        if(!session_.close(token))return false;
        slot_.reset();
        return true;
    }
private:
    struct Slot{
        std::string token,id,payload;
        std::size_t limit=0;
        bool image=false,ready=false;
    };
    bool matches(const std::string& token,const std::string& id)const{
        return slot_&&slot_->token==token&&slot_->id==id;
    }
    std::mutex owner_;
    ManagedSession session_;
    Terminal terminal_;
    std::unique_ptr<Slot> slot_;
};
}
