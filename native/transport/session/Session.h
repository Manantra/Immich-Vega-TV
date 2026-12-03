// SPDX-License-Identifier: GPL-3.0-only
#pragma once
#include "HttpsTransport.h"
#include <cstdint>
#include <memory>
#include <mutex>

namespace immich::transport {
struct SessionJob {
    std::string id;
    Request request;
    std::atomic_bool cancelled{false};
    ~SessionJob() noexcept;
};
struct Admission {
    const char* error;
    std::shared_ptr<SessionJob> job;
};
// One in-memory origin-bound session and at most one admitted request.
// Workers own their job; close invalidates the session immediately, but
// replacement is blocked until the previous worker finishes.
class Session {
public:
    ~Session() noexcept;
    std::string open(std::string origin, std::string apiPrefix, std::string key);
    Admission begin(const std::string& token, const std::string& id,
                    const std::string& relative, const std::string& method,
                    const std::string& body, double maxBytes);
    bool cancel(const std::string& token, const std::string& id);
    bool close(const std::string& token);
    void shutdown() noexcept;
    // True only when the current request is still valid for delivery.
    bool finish(const std::shared_ptr<SessionJob>& job);
private:
    void clearLocked() noexcept;
    std::mutex mutex_;
    std::uint64_t generation_ = 0;
    bool closed_ = false;
    std::string token_, origin_, prefix_, key_;
    std::shared_ptr<SessionJob> active_;
};
}
