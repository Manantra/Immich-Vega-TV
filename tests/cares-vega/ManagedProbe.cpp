// SPDX-License-Identifier: GPL-3.0-only
#include "ImmichTransportProbe.h"
#include <curl/curl.h>
#include <chrono>
#include <utility>

namespace ImmichTransportProbeTurboModule {
namespace http=immich::transport;
using immich::candidate::WorkerPrototype;

ImmichTransportProbe::~ImmichTransportProbe() noexcept {
    // The test exercises worker destruction explicitly; SDK module unload
    // ordering is a separate, unverified contract.
    worker_.reset();
}
std::string ImmichTransportProbe::resolverVersion() {
    const auto* info=curl_version_info(CURLVERSION_NOW);
    return info && info->ares && (info->features&CURL_VERSION_ASYNCHDNS) &&
        std::string(info->version)=="8.23.0" && std::string(info->ares)=="1.34.9"
        ? "curl 8.23.0 c-ares 1.34.9" : "resolver mismatch";
}
bool ImmichTransportProbe::startProbe(std::string id) {
    std::lock_guard<std::mutex> lock(owner_);
    if (worker_ || (id!="partial" && id!="recovery")) return false;
    try {
        http::Request request{"https://127.0.0.1:18786",
            id=="partial"?"/api/albums":"/api/server/version",
            "immich-vega-synthetic-network-test","/pkg/assets/transport-probe-ca.pem",
            false,"",65536,12000};
        auto worker=std::make_unique<WorkerPrototype>();
        auto marker=std::make_shared<int>(1);
        if (!worker->start([request=std::move(request),marker](const std::atomic_bool& stop) {
            (void)marker;
            return http::perform(request,stop);
        })) return false;
        id_=std::move(id);
        capture_=marker;
        worker_=std::move(worker);
        return true;
    } catch (...) { return false; }
}
std::string ImmichTransportProbe::takeProbe(std::string id) {
    std::lock_guard<std::mutex> lock(owner_);
    if (!worker_ || id_!=id) return "invalid";
    auto response=worker_->take();
    if (!response) return "pending";
    worker_.reset();
    id_.clear();
    if (!capture_.expired()) return "capture retained";
    if (response->error==http::Error::none && response->status==200 &&
        response->mime=="application/json" && response->body=="{\"major\":2}")
        return "version 2";
    return std::string(http::errorName(response->error))+" "+
        std::to_string(response->status)+" "+std::to_string(response->body.size());
}
std::string ImmichTransportProbe::destroyProbe(std::string id) {
    std::lock_guard<std::mutex> lock(owner_);
    if (!worker_ || id_!=id) return "invalid";
    auto started=std::chrono::steady_clock::now();
    // Deliberate diagnostic shutdown: no JS or Promise dependency in worker.
    // Destructor cancels, joins, and destroys any unconsumed result.
    worker_.reset();
    id_.clear();
    if (!capture_.expired()) return "capture retained";
    const auto elapsed=std::chrono::duration_cast<std::chrono::milliseconds>(
        std::chrono::steady_clock::now()-started).count();
    return "destroyed "+std::to_string(elapsed)+"ms";
}
}
