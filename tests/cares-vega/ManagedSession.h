// SPDX-License-Identifier: GPL-3.0-only
// Evaluation only: owner-controlled session + Promise-free worker.
#pragma once
#include "Session.h"
#include "ManagedWorker.h"
#include <charconv>
#include <string_view>

namespace immich::candidate {
class ManagedSession {
public:
    using Perform=std::function<transport::Response(const transport::Request&,const std::atomic_bool&)>;
    struct Poll {
        const char* error;
        std::optional<Response> response;
    };
    explicit ManagedSession(Perform perform):perform_(std::move(perform)) {}
    ~ManagedSession() noexcept {shutdown();}
    ManagedSession(const ManagedSession&)=delete;
    ManagedSession& operator=(const ManagedSession&)=delete;

    std::string open(std::string origin,std::string prefix,std::string key) {
        std::lock_guard<std::mutex> lock(owner_);
        auto token=session_.open(std::move(origin),std::move(prefix),std::move(key));
        if(!token.empty()) lastId_=0;
        return token;
    }

    // Existing JS adapter produces immich-N, monotonically increasing.
    // Reject reused or older IDs in each session without an unbounded set.
    const char* start(const std::string& token,const std::string& id,
                      const std::string& relative,const std::string& method,
                      const std::string& body,double maxBytes) {
        std::lock_guard<std::mutex> lock(owner_);
        const auto number=requestNumber(id);
        if(!number || number<=lastId_) return "invalid_input";
        if(active_) return "busy";
        try {
            auto next=std::make_unique<Active>(token,id);
            auto admitted=session_.begin(token,id,relative,method,body,maxBytes);
            if(!admitted.job) return admitted.error;
            next->job=std::move(admitted.job);
            try {
                if(next->worker.start([job=next->job,perform=perform_](const std::atomic_bool&) {
                    return perform(job->request,job->cancelled);
                })) {
                    lastId_=number;
                    active_=std::move(next);
                    return "none";
                }
            } catch(...) {}
            session_.finish(next->job);
            return "setup";
        } catch(...) {return "setup";}
    }
    Poll take(const std::string& token,const std::string& id) {
        std::lock_guard<std::mutex> lock(owner_);
        if(!matches(token,id)) return {"invalid_request",{}};
        auto result=active_->worker.take();
        if(!result) return {"pending",{}};
        if(!session_.finish(active_->job)) result=Response{Error::cancelled,0,{}};
        active_.reset();
        return {"none",std::move(result)};
    }
    bool cancel(const std::string& token,const std::string& id) {
        std::lock_guard<std::mutex> lock(owner_);
        if(!matches(token,id)||!session_.cancel(token,id)) return false;
        active_->worker.cancel();
        return true;
    }
    // Diagnostic synchronous join: timing and platform suitability must be
    // validated separately. No worker calls JS or needs the owner mutex.
    bool close(const std::string& token) {
        std::lock_guard<std::mutex> lock(owner_);
        if(!session_.close(token)) return false;
        discardLocked();
        return true;
    }
    void shutdown() noexcept {
        std::lock_guard<std::mutex> lock(owner_);
        session_.shutdown();
        discardLocked();
    }
private:
    struct Active {
        Active(const std::string& token,const std::string& id):token(token),id(id){}
        std::string token,id;
        std::shared_ptr<transport::SessionJob> job;
        WorkerPrototype worker;
    };
    static std::uint64_t requestNumber(const std::string& id) {
        constexpr std::string_view prefix="immich-";
        if(id.size()<=prefix.size()||id.size()>prefix.size()+20||
           id.compare(0,prefix.size(),prefix)!=0||id[prefix.size()]=='0') return 0;
        std::uint64_t value=0;
        const auto* end=id.data()+id.size();
        const auto parsed=std::from_chars(id.data()+prefix.size(),end,value);
        return parsed.ec==std::errc{}&&parsed.ptr==end?value:0;
    }
    bool matches(const std::string& token,const std::string& id) const {
        return active_&&active_->token==token&&active_->id==id;
    }
    void discardLocked() {
        if(!active_) return;
        // Session close/shutdown already invalidated the token and set the
        // actual transport cancellation flag before joining.
        active_->worker.shutdown();
        session_.finish(active_->job);
        active_.reset();
    }
    std::mutex owner_;
    transport::Session session_;
    Perform perform_;
    std::uint64_t lastId_=0;
    std::unique_ptr<Active> active_;
};
}
