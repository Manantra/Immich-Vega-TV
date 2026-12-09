// SPDX-License-Identifier: GPL-3.0-only
// Evaluation only. Network and file writes run on the owned worker.
#pragma once
#include "ManagedSession.h"
#include "PrivateImages.h"
#include <cstring>

namespace immich::candidate {
template<class Store=PrivateImages>
class BasicFileImageSession {
public:
    using Terminal=std::function<std::string(const Response&)>;
    BasicFileImageSession(ManagedSession::Perform perform,Terminal terminal)
        :perform_(std::move(perform)),terminal_(std::move(terminal)),
         session_([this](const transport::Request& request,const std::atomic_bool& stop){return this->perform(request,stop);}){}
    ~BasicFileImageSession(){session_.shutdown();files_.clear();}
    std::string open(std::string origin,std::string prefix,std::string key){
        std::lock_guard<std::mutex> lock(owner_);
        if(!token_.empty()||active_||!files_.open())return {};
        try{
            token_=session_.open(std::move(origin),std::move(prefix),std::move(key));
            if(token_.empty())files_.clear();
            return token_;
        }catch(...){files_.clear();return {};}
    }
    double recoveredCount(){
        std::lock_guard<std::mutex> lock(owner_);
        return active_?-1.0:static_cast<double>(files_.recovered());
    }
    const char* start(const std::string& token,const std::string& id,const std::string& relative,
                      const std::string& method,const std::string& body,double maxBytes){
        std::lock_guard<std::mutex> lock(owner_);
        if(token.empty()||token!=token_)return "invalid_input";
        if(active_)return "busy";
        try{
            auto next=std::make_unique<Active>();
            next->id=id;
            next->image=method=="GET"&&relative.find("/thumbnail")!=std::string::npos;
            if(next->image&&!files_.available())return "busy";
            // Publish immutable job context before starting the worker.
            active_=std::move(next);
            const auto* result=session_.start(token,id,relative,method,body,maxBytes);
            if(std::strcmp(result,"none")!=0)active_.reset();
            return result;
        }catch(...){active_.reset();return "setup";}
    }
    std::string take(const std::string& token,const std::string& id){
        std::lock_guard<std::mutex> lock(owner_);
        if(!matches(token,id))return "invalid_request";
        auto result=session_.take(token,id);
        if(!result.response)return result.error;
        // Worker is joined. Only now may owner access the file store.
        auto& response=*result.response;
        const bool image=active_->image;
        active_.reset();
        if(image&&response.error==Error::none&&response.status>=200&&response.status<300){
            if(response.body.rfind("file:",0)==0)return std::move(response.body);
            files_.release(id);
            return "done:{\"error\":\"response\"}";
        }
        if(image)files_.release(id);
        return terminal_(response);
    }
    bool cancel(const std::string& token,const std::string& id){
        std::lock_guard<std::mutex> lock(owner_);
        return matches(token,id)&&session_.cancel(token,id);
    }
    bool releaseImage(const std::string& token,const std::string& id){
        std::lock_guard<std::mutex> lock(owner_);
        return !active_&&!token.empty()&&token==token_&&files_.release(id);
    }
    bool close(const std::string& token){
        std::lock_guard<std::mutex> lock(owner_);
        if(token.empty()||token!=token_||!session_.close(token))return false;
        active_.reset();token_.clear();
        return files_.clear();
    }
private:
    struct Active{std::string id;bool image=false;};
    bool matches(const std::string& token,const std::string& id)const{
        return active_&&!token.empty()&&token==token_&&id==active_->id;
    }
    Response perform(const transport::Request& request,const std::atomic_bool& stop){
        auto r=perform_(request,stop);
        if(!active_->image||r.error!=Error::none||r.status>=400)return r;
        if(stop.load())return {Error::cancelled,0,{}};
        if(r.status<200||r.status>=300||r.status==204||r.status==205||r.body.empty()||
           (r.mime!="image/png"&&r.mime!="image/jpeg"&&r.mime!="image/webp"))
            return {Error::none,200,{}};
        if(r.body.size()>request.maxBytes||r.body.size()>PrivateImages::maxBytes)return {Error::limit,0,{}};
        auto file=files_.put(active_->id,r.mime,r.body,request.maxBytes);
        if(!file)return {Error::setup,0,{}};
        if(stop.load()){files_.release(active_->id);return {Error::cancelled,0,{}};}
        // No binary data or base64 crosses the module interface.
        return {Error::none,r.status,"file:{\"status\":"+std::to_string(r.status)+
            ",\"mime\":\""+r.mime+"\",\"byteLength\":"+std::to_string(file->bytes)+
            ",\"path\":\""+file->path+"\",\"sha256\":\""+file->sha256+"\"}",r.mime};
    }
    std::mutex owner_;
    Store files_;
    std::unique_ptr<Active> active_;
    std::string token_;
    ManagedSession::Perform perform_;
    Terminal terminal_;
    ManagedSession session_; // destroyed before the store and job context
};
using FileImageSession=BasicFileImageSession<>;
}
