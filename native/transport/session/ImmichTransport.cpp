// SPDX-License-Identifier: GPL-3.0-only
#include "ImmichTransport.h"
#include <openssl/evp.h>
#include <openssl/crypto.h>
#include <thread>
#include <utility>

namespace ImmichTransportTurboModule {
namespace http = immich::transport;
using com::amazon::kepler::turbomodule::Promise;
namespace {
std::string failure(const char* error) {
    return std::string("{\"error\":\"") + error + "\"}";
}
std::string envelope(const http::Response& response) {
    if (response.error != http::Error::none) return failure(http::errorName(response.error));
    std::string encoded;
    if (response.status < 400 && !response.body.empty()) {
        encoded.resize(4 * ((response.body.size() + 2) / 3) + 1);
        const auto size = EVP_EncodeBlock(reinterpret_cast<unsigned char*>(encoded.data()),
            reinterpret_cast<const unsigned char*>(response.body.data()), static_cast<int>(response.body.size()));
        if (size < 0) return failure("setup");
        encoded.resize(static_cast<std::size_t>(size));
    }
    return std::string("{\"error\":\"none\",\"status\":") + std::to_string(response.status) +
        ",\"mime\":\"" + response.mime + "\",\"body\":\"" + encoded + "\"}";
}
}
ImmichTransport::ImmichTransport() : session_(std::make_shared<http::Session>()) {}
ImmichTransport::~ImmichTransport() noexcept { session_->shutdown(); }
std::string ImmichTransport::openSession(std::string origin, std::string apiPrefix, std::string key) {
    try {
        auto result = session_->open(std::move(origin), std::move(apiPrefix), key);
        if (!key.empty()) OPENSSL_cleanse(key.data(), key.size());
        return result;
    } catch (...) {
        if (!key.empty()) OPENSSL_cleanse(key.data(), key.size());
        return {};
    }
}
bool ImmichTransport::cancel(std::string session, std::string id) { return session_->cancel(session, id); }
bool ImmichTransport::closeSession(std::string session) { return session_->close(session); }
Promise ImmichTransport::request(std::string token, std::string id, std::string relative,
    std::string method, std::string body, double maxBytes) {
    return Promise([session = session_, token = std::move(token), id = std::move(id),
                    relative = std::move(relative), method = std::move(method), body = std::move(body),
                    maxBytes](const std::shared_ptr<Promise>& promise) {
        try {
            auto admitted = session->begin(token, id, relative, method, body, maxBytes);
            if (!admitted.job) { promise->resolve(failure(admitted.error)); return; }
            auto job = admitted.job;
            try {
                std::thread([session, job, promise] {
                    std::string result;
                    try { result = envelope(http::perform(job->request, job->cancelled)); }
                    catch (...) { result = failure("setup"); }
                    if (!session->finish(job)) result = failure("cancelled");
                    promise->resolve(result);
                }).detach();
            } catch (...) {
                session->finish(job);
                promise->resolve(failure("setup"));
            }
        } catch (...) { promise->resolve(failure("setup")); }
    });
}
}
