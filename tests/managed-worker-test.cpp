// SPDX-License-Identifier: GPL-3.0-only
// Host-only architecture experiment. No SDK Promise, JavaScript handle or
// production API changes. All control methods belong to one owner thread.
#include "../native/transport/HttpsTransport.h"
#include <cassert>
#include <condition_variable>
#include <functional>
#include <future>
#include <iostream>
#include <memory>
#include <mutex>
#include <optional>
#include <thread>
#include <stdexcept>
#include <utility>

using namespace immich::transport;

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

Response success(const std::atomic_bool&) {
    return {Error::none, 200, "synthetic", "application/json"};
}

int main(int argc, char** argv) {
    if (argc == 4) {
        const std::string mode = argv[1], origin = argv[2];
        if ((mode != "cancel" && mode != "shutdown") ||
            origin.rfind("https://127.0.0.1:", 0) != 0) return 2;
        const Request request{origin, "/partial", "immich-vega-synthetic-network-test",
                              argv[3], false, "", 65536, 12000};
        WorkerPrototype worker;
        assert(worker.start([request](const std::atomic_bool& flag) {
            return perform(request, flag);
        }));
        // The independent local fixture controls when the owner stops work.
        std::string signal;
        if (!std::getline(std::cin, signal) || signal != "stop") return 3;
        if (mode == "shutdown") {
            worker.shutdown();
            assert(!worker.take() && !worker.start(success));
            std::cout << "PASS TLS shutdown joined without result consumer\n";
        } else {
            worker.cancel();
            worker.waitReady();
            auto result = worker.take();
            assert(result && result->error == Error::cancelled && result->status == 0
                   && result->body.empty() && result->mime.empty());
            Request next = request;
            next.path = "/recovery";
            assert(worker.start([next](const std::atomic_bool& flag) {
                return perform(next, flag);
            }));
            worker.waitReady();
            auto recovered = worker.take();
            assert(recovered && recovered->error == Error::none && recovered->status == 200
                   && recovered->body == "{}");
            std::cout << "PASS TLS partial response discarded and worker reused\n";
        }
        return 0;
    }
    if (argc != 1) return 2;
    {
        WorkerPrototype worker;
        assert(!worker.take());
        std::promise<void> entered, proceed;
        auto allow = proceed.get_future();
        assert(worker.start([&](const std::atomic_bool& flag) {
            entered.set_value();
            allow.wait();
            return success(flag);
        }));
        entered.get_future().wait();
        assert(!worker.take());
        assert(!worker.start(success));
        proceed.set_value();
        worker.waitReady();
        assert(!worker.start(success)); // one unread result owns the slot
        auto result = worker.take();
        assert(result && result->error == Error::none && result->body == "synthetic");
        assert(!worker.take());
        assert(worker.start(success));
        worker.waitReady();
        assert(worker.take()->status == 200);
        std::cout << "PASS single slot, nonblocking poll, reuse\n";
    }
    {
        WorkerPrototype worker;
        assert(worker.start(success));
        worker.waitReady();
        worker.cancel(); // cancellation also discards a completed, unread body
        auto result = worker.take();
        assert(result && result->error == Error::cancelled && result->status == 0
               && result->body.empty() && result->mime.empty());
        std::cout << "PASS cancel unread result\n";
    }
    {
        WorkerPrototype worker;
        std::promise<void> entered;
        assert(worker.start([&](const std::atomic_bool& flag) {
            entered.set_value();
            while (!flag.load()) std::this_thread::yield();
            return success(flag); // deliberately return data despite cancellation
        }));
        entered.get_future().wait();
        worker.cancel();
        worker.waitReady();
        auto result = worker.take();
        assert(result && result->error == Error::cancelled && result->body.empty());
        assert(worker.start(success));
        worker.waitReady();
        assert(worker.take()->error == Error::none);
        std::cout << "PASS cancel running task and recover\n";
    }
    {
        WorkerPrototype worker;
        assert(worker.start([](const std::atomic_bool&) -> Response {
            throw std::runtime_error("synthetic failure");
        }));
        worker.waitReady();
        auto result = worker.take();
        assert(result && result->error == Error::setup && result->body.empty());
        std::cout << "PASS exception becomes sanitized setup error\n";
    }
    {
        WorkerPrototype worker;
        std::promise<void> entered;
        auto owned = std::make_shared<int>(7);
        std::weak_ptr<int> weak = owned;
        assert(worker.start([&, owned](const std::atomic_bool& flag) {
            entered.set_value();
            while (!flag.load()) std::this_thread::yield();
            return success(flag);
        }));
        owned.reset();
        entered.get_future().wait();
        assert(!weak.expired());
        worker.shutdown(); // no result consumer or callback needed
        assert(weak.expired());
        assert(!worker.take());
        assert(!worker.start(success));
        worker.shutdown();
        std::cout << "PASS shutdown joins worker, discards result, releases capture\n";
    }
    {
        std::promise<void> entered;
        std::atomic_bool finished{false};
        {
            WorkerPrototype worker;
            assert(worker.start([&](const std::atomic_bool& flag) {
                entered.set_value();
                while (!flag.load()) std::this_thread::yield();
                finished = true;
                return success(flag);
            }));
            entered.get_future().wait();
        }
        assert(finished.load());
        std::cout << "PASS scope destruction waits for task completion\n";
    }
}
