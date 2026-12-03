// SPDX-License-Identifier: GPL-3.0-only
// Test-only, owner-thread controlled worker. No SDK or JS dependencies.
#pragma once
#include "HttpsTransport.h"
#include <condition_variable>
#include <functional>
#include <mutex>
#include <optional>
#include <thread>
#include <utility>

namespace immich::candidate {
using transport::Response;
using transport::Error;
class WorkerPrototype {
public:
    using Task = std::function<Response(const std::atomic_bool&)>;
    ~WorkerPrototype() { shutdown(); }
    WorkerPrototype() = default;
    WorkerPrototype(const WorkerPrototype&) = delete;
    WorkerPrototype& operator=(const WorkerPrototype&) = delete;

    bool start(Task task) {
        if (closed_ || worker_.joinable()) return false;
        cancelled_ = false;
        try {
            worker_ = std::thread([this, task=std::move(task)] {
                Response result;
                try { result = task(cancelled_); }
                catch (...) { result = {Error::setup, 0, {}}; }
                if (cancelled_.load()) result = {Error::cancelled, 0, {}};
                {
                    std::lock_guard<std::mutex> lock(mutex_);
                    result_ = std::move(result);
                }
                ready_.notify_one();
            });
            return true;
        } catch (...) { return false; }
    }

    void cancel() noexcept { cancelled_ = true; }

    // Polling is an architecture candidate only; the worker never calls JS.
    std::optional<Response> take() {
        std::optional<Response> result;
        {
            std::lock_guard<std::mutex> lock(mutex_);
            if (!result_) return {};
            result.swap(result_);
        }
        // Never join while holding a lock used by the worker.
        worker_.join();
        if (cancelled_.load()) return Response{Error::cancelled, 0, {}};
        return result;
    }

    // Host-test synchronization, not intended as a JS-facing API.
    void waitReady() {
        std::unique_lock<std::mutex> lock(mutex_);
        ready_.wait(lock, [this] { return result_.has_value(); });
    }

    void shutdown() {
        closed_ = true;
        cancel();
        if (worker_.joinable()) worker_.join();
        std::lock_guard<std::mutex> lock(mutex_);
        result_.reset();
    }
private:
    bool closed_ = false;
    std::atomic_bool cancelled_{false};
    std::mutex mutex_;
    std::condition_variable ready_;
    std::optional<Response> result_;
    std::thread worker_;
};

} // namespace immich::candidate
