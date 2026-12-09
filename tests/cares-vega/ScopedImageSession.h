// SPDX-License-Identifier: GPL-3.0-only
// Host-only candidate: one origin-bound session, one worker and one image
// ownership scope. A trusted host fixture supplies the private parent path.
#pragma once
#include "GalleryPrivatePage.h"
#include "RecoverablePrivateImages.h"
#include "ManagedSession.h"
#include <openssl/crypto.h>
#include <cmath>

namespace immich::candidate {
class ScopedImageSession final {
public:
    enum class Scope {gallery,viewer};
    struct File {std::string path,sha256,mime;std::size_t bytes;};
    struct Poll {const char* error;std::optional<Response> response;std::optional<File> file;};
    ScopedImageSession(std::string root,ManagedSession::Perform perform)
        :rootPath_(std::move(root)),perform_(std::move(perform)),
         session_([this](const transport::Request& r,const std::atomic_bool& stop){return work(r,stop);}){}
    ScopedImageSession(const ScopedImageSession&)=delete;
    ScopedImageSession& operator=(const ScopedImageSession&)=delete;
    ~ScopedImageSession(){session_.shutdown();active_.reset();clearScope();unlock();}
    std::string open(std::string origin,std::string prefix,std::string key,Scope scope){
        struct Wipe {std::string& key;~Wipe(){if(!key.empty())OPENSSL_cleanse(key.data(),key.size());}} wipe{key};
        std::lock_guard<std::mutex> guard(mutex_);
        if(failed_||!token_.empty()||active_||!validScope(scope))return {};
        try{
            if(!lockParent()){failed_=true;return {};}
            // Recover BOTH namespaces before permitting new image ownership.
            // These are sequential temporary owners under the shared lock.
            if(!openScope(Scope::gallery)||!clearScope()||
               !openScope(Scope::viewer)||!clearScope()||!openScope(scope)){
                poison();return {};
            }
            token_=session_.open(std::move(origin),std::move(prefix),std::move(key));
            if(token_.empty()){if(!clearScope())poison();return {};}
            last_=0;return token_;
        }catch(...){poison();return {};}
    }
    // A caller must cancel/poll any old worker first. No new store can
    // be admitted until the former store has confirmed successful teardown.
    bool switchScope(const std::string& token,Scope scope){
        std::lock_guard<std::mutex> guard(mutex_);
        if(!matches(token)||active_||!validScope(scope))return false;
        if(scope==scope_)return true;
        try{
            if(!clearScope()||!openScope(scope)){poison();return false;}
            return true;
        }catch(...){poison();return false;}
    }
    const char* start(const std::string& token,const std::string& id,const std::string& relative,
                      const std::string& method,const std::string& body,double maxBytes){
        std::lock_guard<std::mutex> guard(mutex_);
        if(!matches(token))return "invalid_session";
        if(active_)return "busy";
        const auto n=serial(id);
        if(!n||n<=last_||relative.size()>256||!std::isfinite(maxBytes)||maxBytes<1||
           maxBytes>6*1024*1024||std::floor(maxBytes)!=maxBytes)return "invalid_input";
        const auto kind=imageKind(relative);
        if(kind==Kind::otherImage||(kind!=Kind::metadata&&(method!="GET"||!body.empty()))||
           (scope_==Scope::gallery&&kind==Kind::preview))return "invalid_input";
        if(kind==Kind::thumbnail&&maxBytes>(scope_==Scope::gallery?GalleryPageBudget::maxFileBytes:2*1024*1024))
            return "invalid_input";
        try{
            auto next=std::make_unique<Active>();
            next->id=id;next->serial=n;next->image=kind!=Kind::metadata;
            if(next->image&&scope_==Scope::viewer&&!viewer_->available())return "busy";
            if(next->image&&scope_==Scope::gallery){
                const auto cap=gallery_->reserve(n);
                if(!cap)return "limit";
                next->galleryReservation=true;
                maxBytes=std::min(maxBytes,static_cast<double>(*cap));
            }
            // No allocations between reservation and publishing the context.
            last_=n;active_=std::move(next);
            const auto result=session_.start(token,id,relative,method,body,maxBytes);
            if(std::string_view(result)!="none"){
                // ManagedSession's rejected admission guarantees no worker.
                if(active_->galleryReservation&&!gallery_->discard(n)){poison();return "setup";}
                active_.reset();
            }
            return result;
        }catch(...){poison();return "setup";}
    }
    Poll take(const std::string& token,const std::string& id){
        std::lock_guard<std::mutex> guard(mutex_);
        if(!matches(token)||!active_||active_->id!=id)return {"invalid_request",{},{}};
        try{
            auto result=session_.take(token,id);
            if(!result.response)return {result.error,{},{}};
            // Worker joined. Its private job fields and store are now safe
            // to inspect, even if ManagedSession suppressed the response.
            auto job=std::move(active_);
            auto& response=*result.response;
            if(job->uncertain){poison();return {"setup",{},{}};}
            if(job->galleryReservation&&!job->reservationConsumed&&!gallery_->discard(job->serial)){
                poison();return {"setup",{},{}};
            }
            if(job->invalidResponse&&response.error!=Error::cancelled)return {"response",{},{}};
            if(job->file){
                if(response.error==Error::none&&response.status>=200&&response.status<300)
                    return {"none",std::move(result.response),std::move(job->file)};
                if(!removeFile(job->serial,job->id)){poison();return {"setup",{},{}};}
            }
            return {"none",std::move(result.response),{}};
        }catch(...){poison();return {"setup",{},{}};}
    }
    bool cancel(const std::string& token,const std::string& id){
        std::lock_guard<std::mutex> guard(mutex_);
        return matches(token)&&active_&&active_->id==id&&session_.cancel(token,id);
    }
    bool releaseImage(const std::string& token,const std::string& id){
        std::lock_guard<std::mutex> guard(mutex_);
        const auto n=serial(id);
        if(!matches(token)||active_||!n||!knownFile(n))return false;
        if(!removeFile(n,id)){poison();return false;}
        return true;
    }
    bool close(const std::string& token){
        std::lock_guard<std::mutex> guard(mutex_);
        if(!matches(token))return false;
        try{
            if(!session_.close(token)){poison();return false;}
            const bool uncertain=active_&&active_->uncertain;
            token_.clear();active_.reset();
            if(!clearScope()||uncertain){poison();return false;}
            return true;
        }catch(...){poison();return false;}
    }
private:
    enum class Kind{metadata,thumbnail,preview,otherImage};
    struct Active {
        std::string id;
        std::uint64_t serial=0;
        bool image=false,galleryReservation=false,reservationConsumed=false,uncertain=false,invalidResponse=false;
        std::optional<File> file;
    };
    static bool validScope(Scope s){return s==Scope::gallery||s==Scope::viewer;}
    bool matches(const std::string& token)const{return !failed_&&!token.empty()&&token==token_;}
    static std::uint64_t serial(std::string_view id){
        constexpr std::string_view p="immich-";
        if(id.size()<=p.size()||id.size()>p.size()+20||id.substr(0,p.size())!=p||id[p.size()]=='0')return 0;
        std::uint64_t n=0;
        const auto end=id.data()+id.size();
        const auto r=std::from_chars(id.data()+p.size(),end,n);
        return r.ec==std::errc{}&&r.ptr==end?n:0;
    }
    static Kind imageKind(std::string_view path){
        if(path.find("/thumbnail")==std::string_view::npos)return Kind::metadata;
        constexpr std::string_view p="/assets/";
        if(path.size()<p.size()+36||path.substr(0,p.size())!=p)return Kind::otherImage;
        const auto id=path.substr(p.size(),36);
        for(std::size_t i=0;i<id.size();++i){
            const auto c=id[i];
            if(i==8||i==13||i==18||i==23){if(c!='-')return Kind::otherImage;}
            else if(!((c>='0'&&c<='9')||(c>='a'&&c<='f')||(c>='A'&&c<='F')))return Kind::otherImage;
        }
        const auto suffix=path.substr(p.size()+36);
        if(suffix=="/thumbnail?size=thumbnail")return Kind::thumbnail;
        if(suffix=="/thumbnail?size=preview")return Kind::preview;
        return Kind::otherImage;
    }
    bool lockParent(){
        if(lock_>=0)return true;
        parent_=::open(rootPath_.c_str(),O_RDONLY|O_DIRECTORY|O_NOFOLLOW|O_CLOEXEC);
        struct stat st{},entry{};
        if(parent_<0||::fstat(parent_,&st)!=0||!S_ISDIR(st.st_mode)||
           st.st_uid!=::geteuid()||(st.st_mode&07777)!=0700){unlock();return false;}
        lock_=::openat(parent_,"scope.lock",O_RDWR|O_CREAT|O_NOFOLLOW|O_NONBLOCK|O_CLOEXEC,0600);
        if(lock_<0||::fstat(lock_,&st)!=0||!S_ISREG(st.st_mode)||st.st_uid!=::geteuid()||
           (st.st_mode&07777)!=0600||st.st_nlink!=1||st.st_size!=0||::flock(lock_,LOCK_EX|LOCK_NB)!=0||
           ::fstatat(parent_,"scope.lock",&entry,AT_SYMLINK_NOFOLLOW)!=0||st.st_dev!=entry.st_dev||st.st_ino!=entry.st_ino){
            unlock();return false;
        }
        return true;
    }
    void unlock()noexcept{
        if(lock_>=0){::close(lock_);lock_=-1;}
        if(parent_>=0){::close(parent_);parent_=-1;}
    }
    bool openScope(Scope scope){
        if(gallery_||viewer_)return false;
        scope_=scope;
        if(scope==Scope::gallery){
            gallery_=std::make_unique<GalleryPrivatePage>(rootPath_+"/gallery");
            return gallery_->open();
        }
        viewer_=std::make_unique<RecoverablePrivateImages>(rootPath_+"/viewer");
        return viewer_->open();
    }
    bool clearScope()noexcept{
        bool ok=true;
        if(gallery_){ok=gallery_->close();gallery_.reset();}
        if(viewer_){if(!viewer_->clear())ok=false;viewer_.reset();}
        ids_.fill(0);
        return ok;
    }
    void poison()noexcept{
        failed_=true;session_.shutdown();token_.clear();active_.reset();clearScope();
        // Keep shared lock until the failed owner is destroyed.
    }
    bool knownFile(std::uint64_t id)const{
        return std::find(ids_.begin(),ids_.end(),id)!=ids_.end();
    }
    bool removeFile(std::uint64_t n,const std::string& id){
        auto it=std::find(ids_.begin(),ids_.end(),n);
        if(it==ids_.end())return false;
        const bool ok=scope_==Scope::gallery?gallery_->release(n):viewer_->release(id);
        if(ok)*it=0;
        return ok;
    }
    Response work(const transport::Request& request,const std::atomic_bool& stop){
        auto& job=*active_;
        try{
            auto response=perform_(request,stop);
            if(stop.load())return {Error::cancelled,0,{}};
            if(response.error!=Error::none)return {response.error,0,{}};
            if(response.status>=400&&response.status<=599)return {Error::none,response.status,{}};
            const bool mimeOk=job.image?(response.mime=="image/png"||response.mime=="image/jpeg"||response.mime=="image/webp"):
                response.mime=="application/json";
            if(response.status<200||response.status>=300||response.status==204||response.status==205||
               response.body.empty()||!mimeOk){
                job.invalidResponse=true;return {Error::setup,0,{}};
            }
            if(response.body.size()>request.maxBytes)return {Error::limit,0,{}};
            if(!job.image)return response;
            auto slot=std::find(ids_.begin(),ids_.end(),0);
            if(slot==ids_.end()){job.uncertain=true;return {Error::setup,0,{}};}
            if(job.galleryReservation){
                job.reservationConsumed=true;
                auto file=gallery_->writeReserved(job.serial,response.mime,response.body);
                if(!file){job.uncertain=gallery_->failed();return {Error::setup,0,{}};}
                *slot=job.serial;
                job.file=File{std::move(file->path),std::move(file->sha256),response.mime,file->bytes};
            }else{
                auto file=viewer_->put(job.id,response.mime,response.body,request.maxBytes);
                if(!file){job.uncertain=true;return {Error::setup,0,{}};}
                *slot=job.serial;
                job.file=File{std::move(file->path),std::move(file->sha256),response.mime,file->bytes};
            }
            if(stop.load())return {Error::cancelled,0,{}};
            return {Error::none,response.status,{},response.mime};
        }catch(...){job.uncertain=true;return {Error::setup,0,{}};}
    }
    const std::string rootPath_;
    int parent_=-1,lock_=-1;
    std::mutex mutex_;
    std::string token_;
    bool failed_=false;
    Scope scope_=Scope::gallery;
    std::uint64_t last_=0;
    std::unique_ptr<GalleryPrivatePage> gallery_;
    std::unique_ptr<RecoverablePrivateImages> viewer_;
    std::array<std::uint64_t,GalleryPageBudget::maxFiles> ids_{};
    std::unique_ptr<Active> active_;
    ManagedSession::Perform perform_;
    ManagedSession session_;
};
}
