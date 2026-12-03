// SPDX-License-Identifier: GPL-3.0-only
#include "ImmichTransportProbe.h"
#include <chrono>
#include <utility>
namespace ImmichTransportProbeTurboModule {
using namespace curldnsprobe;
using immich::candidate::WorkerPrototype;
using immich::transport::Response;
using immich::transport::Error;

ImmichTransportProbe::~ImmichTransportProbe() noexcept {
    worker_.reset();
    fixture_.reset();
}
std::string ImmichTransportProbe::resolverVersion() {
    static const auto init=curl_global_init(CURL_GLOBAL_DEFAULT);
    if(init!=CURLE_OK) return "init failed";
    const auto* info=curl_version_info(CURLVERSION_NOW);
    return info && info->ares && (info->features&CURL_VERSION_ASYNCHDNS) &&
        std::string(info->version)=="8.23.0" && std::string(info->ares)=="1.34.9"
        ? "curl 8.23.0 c-ares 1.34.9" : "resolver mismatch";
}
bool ImmichTransportProbe::startProbe(std::string id) {
    std::lock_guard<std::mutex> lock(owner_);
    if(worker_ || fixture_ || (id!="stall" && id!="recovery") ||
       resolverVersion()!="curl 8.23.0 c-ares 1.34.9") return false;
    try {
        auto fixture=std::make_unique<Fixture>(id=="stall");
        if(!fixture->thread.joinable()) return false;
        auto worker=std::make_unique<WorkerPrototype>();
        auto marker=std::make_shared<int>(1);
        observation_={};
        if(!worker->start([this,p=fixture.get(),marker](const std::atomic_bool& stop) {
            (void)marker;
            managedTransfer(*p,stop,observation_);
            return Response{Error::network,0,{}};
        })) return false;
        // These moves and weak assignment are nonthrowing.
        fixture_=std::move(fixture);
        id_=std::move(id);
        capture_=marker;
        worker_=std::move(worker);
        return true;
    } catch(...) {return false;}
}
std::string ImmichTransportProbe::takeProbe(std::string id) {
    std::lock_guard<std::mutex> lock(owner_);
    if(!worker_ || id_!=id) return "invalid";
    auto result=worker_->take();
    if(!result) {
        if(fixture_->failed.load()) return "fixture failed";
        if(id=="stall" && fixture_->queries.load()==1 && fixture_->replies.load()==0)
            return "DNS pending";
        return "pending";
    }
    worker_.reset();
    fixture_->join();
    const bool valid=id=="recovery" && capture_.expired() &&
        result->error==Error::network && result->status==0 && result->body.empty() &&
        observation_.configured && !observation_.transfer.setupFailed &&
        !observation_.transfer.cancelled && observation_.transfer.code==CURLE_COULDNT_CONNECT &&
        observation_.connectionAttempts==1 && observation_.addressValid &&
        fixture_->queries.load()==1 && fixture_->replies.load()==1 && !fixture_->failed.load();
    fixture_.reset();
    id_.clear();
    return valid?"DNS resolved; connection refused":"unexpected result";
}
std::string ImmichTransportProbe::destroyProbe(std::string id) {
    std::lock_guard<std::mutex> lock(owner_);
    if(!worker_ || id_!=id) return "invalid";
    const auto started=Clock::now();
    worker_.reset();
    const auto ms=std::chrono::duration_cast<std::chrono::milliseconds>(Clock::now()-started).count();
    fixture_->join();
    const bool valid=id=="stall" && capture_.expired() &&
        observation_.configured && !observation_.transfer.setupFailed &&
        observation_.transfer.cancelled && observation_.transfer.code==CURLE_ABORTED_BY_CALLBACK &&
        observation_.connectionAttempts==0 && fixture_->queries.load()==1 &&
        fixture_->replies.load()==0 && !fixture_->failed.load();
    fixture_.reset();
    id_.clear();
    return valid?"destroyed "+std::to_string(ms)+"ms":"invalid destruction";
}
}
