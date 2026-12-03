// SPDX-License-Identifier: GPL-3.0-only
#include "ImmichTransportProbe.h"
#include "HttpsTransport.h"
#include <atomic>
#include <mutex>
#include <thread>
#include <utility>

namespace ImmichTransportProbeTurboModule {
using com::amazon::kepler::turbomodule::Promise;
namespace http = immich::transport;

struct ImmichTransportProbe::State {
    struct Job {
        explicit Job(std::string value) : id(std::move(value)) {}
        const std::string id;
        std::atomic_bool cancelled{false};
    };
    std::mutex mutex;
    std::shared_ptr<Job> active;
    bool closed = false;
};

ImmichTransportProbe::ImmichTransportProbe() : state_(std::make_shared<State>()) {}
ImmichTransportProbe::~ImmichTransportProbe() noexcept {
    std::lock_guard<std::mutex> lock(state_->mutex);
    state_->closed = true;
    if (state_->active) state_->active->cancelled = true;
}

bool ImmichTransportProbe::cancelProbe(std::string id) {
    std::lock_guard<std::mutex> lock(state_->mutex);
    if (!state_->active || state_->active->id != id) return false;
    state_->active->cancelled = true;
    return true;
}

Promise ImmichTransportProbe::runProbe(std::string id, std::string scenario) {
    // The documented SDK Promise operation creates a thread-safe settlement
    // object. No raw module pointer or JS objects escape the JS thread.
    return Promise([state = state_, id = std::move(id), scenario = std::move(scenario)]
                   (const std::shared_ptr<Promise>& promise) {
        http::Request request{"https://127.0.0.1:18783", "/direct",
            "immich-vega-synthetic-network-test", "/pkg/assets/transport-probe-ca.pem",
            false, "", 4096, 5000};
        if (scenario == "slow") request.path = "/slow";
        else if (scenario == "redirect") request.path = "/redirect";
        else if (scenario == "large") request.path = "/large";
        else if (scenario == "untrusted") request.caFile = "/pkg/assets/transport-probe-wrong-ca.pem";
        else if (scenario != "direct") { promise->resolve(std::string("invalid_input 0 0")); return; }
        if (id.empty() || id.size() > 64) { promise->resolve(std::string("invalid_input 0 0")); return; }
        auto job = std::make_shared<State::Job>(id);
        {
            std::lock_guard<std::mutex> lock(state->mutex);
            if (state->closed || state->active) { promise->resolve(std::string("busy 0 0")); return; }
            state->active = job;
        }
        try {
            std::thread([state, job, request = std::move(request), promise] {
                http::Response response;
                try { response = http::perform(request, job->cancelled); }
                catch (...) { response = {}; }
                {
                    std::lock_guard<std::mutex> lock(state->mutex);
                    if (job->cancelled) response = {http::Error::cancelled, 0, {}};
                    state->active.reset();
                }
                // The diagnostic deliberately returns only status and length.
                promise->resolve(std::string(http::errorName(response.error)) + " " +
                    std::to_string(response.status) + " " + std::to_string(response.body.size()));
            }).detach();
        } catch (...) {
            {
                std::lock_guard<std::mutex> lock(state->mutex);
                state->active.reset();
            }
            promise->resolve(std::string("setup 0 0"));
        }
    });
}
}
