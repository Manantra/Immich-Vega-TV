// SPDX-License-Identifier: GPL-3.0-only
#include "ImmichTransportProbe.h"
#include "HttpsTransport.h"
#include <atomic>
#include <mutex>
#include <thread>
#include <utility>
#include <openssl/evp.h>
#include <regex>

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
        bool recognized = true;
        if (scenario == "public-trusted" || scenario == "public-untrusted") {
            request.origin = "https://curl.se";
            request.path = "/robots.txt";
            request.apiKey.clear();
            request.anonymous = true;
            request.caFile = scenario == "public-trusted"
                ? "/pkg/assets/immich-public-ca.pem"
                : "/pkg/assets/transport-probe-wrong-ca.pem";
            request.timeoutMs = 12000;
        }
        else if (scenario == "slow") request.path = "/slow";
        else if (scenario == "timeout") { request.path = "/slow"; request.timeoutMs = 500; }
        else if (scenario == "large") request.path = "/large";
        else if (scenario == "large-exact") { request.path = "/large"; request.maxBytes = 8192; }
        else if (scenario == "untrusted") request.caFile = "/pkg/assets/transport-probe-wrong-ca.pem";
        else if (scenario == "hostname") request.origin = "https://127.0.0.1:18784";
        else if (scenario == "direct-cross") request.origin = "https://localhost:18784";
        else if (scenario == "http-rejected") request.origin = "http://127.0.0.1:18785";
        else if (scenario == "cookie-set") request.path = "/cookie/set";
        else if (scenario == "cookie-check") request.path = "/cookie/check";
        else if (scenario == "direct-post") { request.post = true; request.json = "{}"; }
        else if (scenario != "direct") {
            recognized = false;
            for (const char* scope : {"same", "cross", "downgrade"}) {
                for (int code : {301, 302, 303, 307, 308}) {
                    for (const char* method : {"GET", "POST"}) {
                        const std::string label = std::string("redirect/") + scope + "/" +
                            std::to_string(code) + "/" + method;
                        if (scenario == label) {
                            recognized = true;
                            request.path = "/" + label;
                            request.post = std::string(method) == "POST";
                            if (request.post) request.json = "{}";
                        }
                    }
                }
            }
        }
        if (!recognized) { promise->resolve(std::string("invalid_input 0 0")); return; }
        startRequest(state, id, std::move(request), false, promise);
    });
}

Promise ImmichTransportProbe::requestFixture(std::string id, std::string origin,
    std::string path, std::string method, std::string key, std::string body, double maxBytes) {
    // This is NOT a production bridge. Reject everything outside one disposable
    // loopback fixture, including all real credentials and caller-supplied CA paths.
    return Promise([state = state_, id = std::move(id), origin = std::move(origin),
                    path = std::move(path), method = std::move(method), key = std::move(key),
                    body = std::move(body), maxBytes](const std::shared_ptr<Promise>& promise) {
        static const std::regex image("^/api/assets/12345678-1234-4234-8234-123456789002/thumbnail[?]size=(thumbnail|preview)$");
        const bool post = method == "POST" && path == "/api/search/metadata" && body.size() <= 16384;
        const bool get = method == "GET" && body.empty() &&
            (path == "/api/server/version" || path == "/api/albums" || std::regex_match(path, image));
        if (origin != "https://127.0.0.1:18786" ||
            key != "immich-vega-synthetic-network-test" || (!get && !post) ||
            !(maxBytes >= 1 && maxBytes <= 6 * 1024 * 1024) ||
            maxBytes != static_cast<std::size_t>(maxBytes)) {
            promise->resolve(std::string("{\"error\":\"invalid_input\"}"));
            return;
        }
        http::Request request{origin, path, key, "/pkg/assets/transport-probe-ca.pem",
            post, body, static_cast<std::size_t>(maxBytes), 5000};
        startRequest(state, id, std::move(request), true, promise);
    });
}

namespace {
std::string resultString(const http::Response& response, bool envelope) {
    if (!envelope) return std::string(http::errorName(response.error)) + " " +
        std::to_string(response.status) + " " + std::to_string(response.body.size());
    std::string encoded;
    if (response.error == http::Error::none && response.status < 400 && !response.body.empty()) {
        encoded.resize(4 * ((response.body.size() + 2) / 3) + 1);
        const auto size = EVP_EncodeBlock(reinterpret_cast<unsigned char*>(encoded.data()),
            reinterpret_cast<const unsigned char*>(response.body.data()), static_cast<int>(response.body.size()));
        if (size < 0) return "{\"error\":\"setup\"}";
        encoded.resize(static_cast<std::size_t>(size));
    }
    // error, mime and base64 use controlled alphabets; no raw server strings.
    return std::string("{\"error\":\"") + http::errorName(response.error) +
        "\",\"status\":" + std::to_string(response.status) + ",\"mime\":\"" +
        response.mime + "\",\"body\":\"" + encoded + "\"}";
}
}

void ImmichTransportProbe::startRequest(const std::shared_ptr<State>& state,
    const std::string& id, http::Request request, bool envelope,
    const std::shared_ptr<Promise>& promise) {
    const auto fail = [&](const char* error) {
        promise->resolve(envelope ? std::string("{\"error\":\"") + error + "\"}" :
            std::string(error) + " 0 0");
    };
    if (id.empty() || id.size() > 64) { fail("invalid_input"); return; }
    auto job = std::make_shared<State::Job>(id);
    {
        std::lock_guard<std::mutex> lock(state->mutex);
        if (state->closed || state->active) { fail("busy"); return; }
        state->active = job;
    }
    try {
        std::thread([state, job, request = std::move(request), envelope, promise] {
            http::Response response;
            std::string result;
            try {
                response = http::perform(request, job->cancelled);
                result = resultString(response, envelope);
            } catch (...) { result = resultString({}, envelope); }
            {
                std::lock_guard<std::mutex> lock(state->mutex);
                if (job->cancelled) result = resultString({http::Error::cancelled, 0, {}}, envelope);
                state->active.reset();
            }
            promise->resolve(result);
        }).detach();
    } catch (...) {
        {
            std::lock_guard<std::mutex> lock(state->mutex);
            state->active.reset();
        }
        fail("setup");
    }
}
}
