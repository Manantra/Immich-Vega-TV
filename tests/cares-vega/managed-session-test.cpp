// SPDX-License-Identifier: GPL-3.0-only
#include "ManagedSession.h"
#include <cassert>
#include <chrono>
#include <future>
#include <iostream>

using immich::candidate::ManagedSession;
using namespace immich::transport;
using Clock=std::chrono::steady_clock;

bool is(const char* actual,const char* expected){return std::string(actual)==expected;}
const char* start(ManagedSession& s,const std::string& token,const char* id,const char* path="/albums"){
    return s.start(token,id,path,"GET","",65536);
}
ManagedSession::Poll wait(ManagedSession& s,const std::string& token,const char* id){
    auto deadline=Clock::now()+std::chrono::seconds(5);
    while(Clock::now()<deadline){
        auto result=s.take(token,id);
        if(!is(result.error,"pending")) return result;
        std::this_thread::sleep_for(std::chrono::milliseconds(2));
    }
    return {"timeout",{}};
}
void cancelled(const ManagedSession::Poll& result){
    assert(is(result.error,"none")&&result.response&&result.response->error==Error::cancelled&&
           result.response->status==0&&result.response->body.empty()&&result.response->mime.empty());
}
// Force task-copy failure after policy admission, before worker launch.
struct CopyBomb {
    std::shared_ptr<bool> fail;
    explicit CopyBomb(std::shared_ptr<bool> flag):fail(std::move(flag)){}
    CopyBomb(const CopyBomb& other):fail(other.fail){
        if(*fail)throw std::runtime_error("synthetic copy failure");
    }
    Response operator()(const Request&,const std::atomic_bool&) const {
        return {Error::none,200,"synthetic","application/json"};
    }
};
int main(int argc,char** argv){
    if(argc==4){
        const std::string mode=argv[1],origin=argv[2],ca=argv[3];
        if((mode!="cancel"&&mode!="shutdown")||origin.rfind("https://127.0.0.1:",0)!=0)return 2;
        // Host fixture trust only; do not make the production CA configurable.
        ManagedSession s([&](const Request& request,const std::atomic_bool& stop){
            Request local=request;
            local.caFile=ca;
            assert(local.origin==origin&&local.apiKey=="immich-vega-synthetic-network-test");
            return perform(local,stop);
        });
        auto token=s.open(origin,"/api","immich-vega-synthetic-network-test");
        assert(!token.empty()&&is(start(s,token,"immich-1"),"none"));
        std::string signal;
        if(!std::getline(std::cin,signal)||signal!="stop") return 3;
        assert(is(s.take(token,"immich-1").error,"pending"));
        auto started=Clock::now();
        if(mode=="shutdown"){
            s.shutdown();
            assert(is(s.take(token,"immich-1").error,"invalid_request"));
            assert(s.open(origin,"/api","immich-vega-synthetic-network-test").empty());
        }else{
            assert(s.close(token));
            assert(is(s.take(token,"immich-1").error,"invalid_request"));
            auto next=s.open(origin,"/api","immich-vega-synthetic-network-test");
            assert(!next.empty()&&next!=token);
            assert(is(start(s,next,"immich-2","/server/version"),"none"));
            auto result=wait(s,next,"immich-2");
            assert(result.response&&result.response->error==Error::none&&result.response->status==200&&result.response->body=="{}");
            assert(s.close(next));
        }
        assert(Clock::now()-started<std::chrono::seconds(5));
        std::cout<<"PASS session "<<(mode=="cancel"?"close and reopen":mode)<<" with real partial HTTPS\n";
        return 0;
    }
    if(argc!=1)return 2;
    {
        std::promise<void> entered,proceed;
        auto allow=proceed.get_future();
        unsigned calls=0;
        ManagedSession s([&](const Request& request,const std::atomic_bool& stop){
            assert(request.origin=="https://example.test"&&request.path=="/photos/api/albums"&&
                   request.apiKey=="synthetic"&&request.caFile=="/pkg/assets/immich-public-ca.pem");
            if(++calls==1){
                entered.set_value();
                allow.wait();
                assert(stop.load());
            }
            return Response{Error::none,200,"synthetic","application/json"};
        });
        auto token=s.open("https://example.test","/photos/api","synthetic");
        assert(!token.empty());
        for(const char* id:{"","immich-0","immich-01","immich--1","immich-1x","immich-18446744073709551616"})
            assert(is(start(s,token,id),"invalid_input"));
        assert(is(start(s,token,"immich-1","/users"),"invalid_input"));
        assert(is(start(s,"wrong","immich-1"),"invalid_session"));
        assert(is(start(s,token,"immich-1"),"none"));
        entered.get_future().wait();
        assert(is(s.take(token,"immich-1").error,"pending"));
        assert(is(start(s,token,"immich-2"),"busy"));
        assert(!s.cancel("wrong","immich-1")&&!s.cancel(token,"immich-2")&&!s.close("wrong"));
        assert(is(s.take("wrong","immich-1").error,"invalid_request"));
        assert(s.cancel(token,"immich-1"));
        assert(is(start(s,token,"immich-2"),"busy"));
        proceed.set_value();
        cancelled(wait(s,token,"immich-1"));
        assert(is(start(s,token,"immich-1"),"invalid_input"));
        assert(is(start(s,token,"immich-2"),"none"));
        auto result=wait(s,token,"immich-2");
        assert(result.response&&result.response->body=="synthetic");
        assert(is(s.take(token,"immich-2").error,"invalid_request"));
        assert(s.close(token));
        std::cout<<"PASS policy, single slot, cancel, stale IDs, reuse\n";
    }
    {
        std::promise<void> entered;
        std::atomic_bool finished{false};
        ManagedSession s([&](const Request&,const std::atomic_bool& stop){
            entered.set_value();
            while(!stop.load())std::this_thread::yield();
            finished=true;
            return Response{Error::none,200,"discard"};
        });
        auto token=s.open("https://example.test","/api","synthetic");
        assert(is(start(s,token,"immich-1"),"none"));
        entered.get_future().wait();
        assert(s.close(token)&&finished.load());
        assert(is(s.take(token,"immich-1").error,"invalid_request"));
        auto next=s.open("https://other.test","/api","other");
        assert(!next.empty()&&next!=token&&!s.close(token));
        assert(s.close(next));
        s.shutdown();s.shutdown();
        assert(s.open("https://example.test","/api","synthetic").empty());
        std::cout<<"PASS close joins before new session; shutdown permanent\n";
    }
    {
        std::promise<void> entered;
        std::atomic_bool finished{false};
        {
            ManagedSession s([&](const Request&,const std::atomic_bool& stop){
                entered.set_value();
                while(!stop.load())std::this_thread::yield();
                finished=true;
                return Response{Error::none,200,"discard"};
            });
            auto token=s.open("https://example.test","/api","synthetic");
            assert(is(start(s,token,"immich-1"),"none"));
            entered.get_future().wait();
        }
        assert(finished.load());
        std::cout<<"PASS owner destruction joins worker without result consumer\n";
    }
    {
        auto fail=std::make_shared<bool>(false);
        ManagedSession s{CopyBomb(fail)};
        auto token=s.open("https://example.test","/api","synthetic");
        *fail=true;
        assert(is(start(s,token,"immich-1"),"setup"));
        assert(is(s.take(token,"immich-1").error,"invalid_request"));
        *fail=false;
        assert(is(start(s,token,"immich-1"),"none"));
        auto result=wait(s,token,"immich-1");
        assert(result.response&&result.response->error==Error::none);
        assert(s.close(token));
        auto next=s.open("https://other.test","/api","other");
        assert(!next.empty()&&next!=token);
        assert(is(start(s,next,"immich-1"),"none"));
        assert(is(s.take(token,"immich-1").error,"invalid_request"));
        assert(!s.cancel(token,"immich-1"));
        assert(wait(s,next,"immich-1").response);
        assert(s.close(next));
        std::cout<<"PASS launch failure rolls back admission; stale token cannot consume reused ID\n";
    }
    {
        ManagedSession s([](const Request&,const std::atomic_bool&)->Response{throw std::runtime_error("synthetic");});
        auto token=s.open("https://example.test","/api","synthetic");
        assert(is(start(s,token,"immich-1"),"none"));
        auto result=wait(s,token,"immich-1");
        assert(result.response&&result.response->error==Error::setup&&result.response->body.empty());
        assert(s.close(token));
        std::cout<<"PASS exception sanitized\n";
    }
}
