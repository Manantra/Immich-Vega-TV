// SPDX-License-Identifier: GPL-3.0-only
#include "ManagedDnsTransfer.h"
#include "ManagedWorker.h"
#include <cassert>
#include <iostream>

using namespace curldnsprobe;
using immich::candidate::WorkerPrototype;
using immich::transport::Response;
using immich::transport::Error;

int main() {
    assert(curl_global_init(CURL_GLOBAL_DEFAULT)==CURLE_OK);
    const auto* version=curl_version_info(CURLVERSION_NOW);
    assert(version && version->ares && std::string(version->ares)=="1.34.9"
           && std::string(version->version)=="8.23.0" && (version->features&CURL_VERSION_ASYNCHDNS));
    for (int i=0;i<3;i++) {
        Fixture stalled(true);
        assert(stalled.thread.joinable());
        ManagedObservation observed;
        auto worker=std::make_unique<WorkerPrototype>();
        auto capture=std::make_shared<int>(1);
        std::weak_ptr<int> weak=capture;
        assert(worker->start([&,capture](const std::atomic_bool& stop) {
            (void)capture;
            managedTransfer(stalled,stop,observed);
            return Response{Error::cancelled,0,{}};
        }));
        capture.reset();
        const auto deadline=Clock::now()+std::chrono::seconds(5);
        while (!stalled.queries.load() && !stalled.failed.load() && Clock::now()<deadline)
            std::this_thread::sleep_for(std::chrono::milliseconds(5));
        assert(stalled.queries.load()==1 && !stalled.failed.load() && !weak.expired());
        assert(!worker->take()); // DNS request is still in flight, not a completed result.
        const auto started=Clock::now();
        worker.reset();
        const auto elapsed=std::chrono::duration_cast<std::chrono::milliseconds>(Clock::now()-started).count();
        stalled.join();
        assert(elapsed<1000 && weak.expired());
        assert(observed.configured && !observed.transfer.setupFailed && observed.transfer.cancelled
               && observed.transfer.code==CURLE_ABORTED_BY_CALLBACK);
        assert(stalled.queries.load()==1 && stalled.replies.load()==0 && !stalled.failed.load()
               && observed.connectionAttempts==0);
        std::cout<<"PASS pending DNS worker destroyed, capture released "<<elapsed<<"ms\n";
        // A fresh worker must resolve a different fixture name using the same
        // actual multi driver; the socket hook deliberately denies HTTPS.
        Fixture recovery(false);
        assert(recovery.thread.joinable());
        ManagedObservation next;
        WorkerPrototype fresh;
        assert(fresh.start([&](const std::atomic_bool& stop) {
            managedTransfer(recovery,stop,next);
            return Response{Error::network,0,{}}; // No HTTPS connection is allowed.
        }));
        fresh.waitReady();
        const auto result=fresh.take();
        assert(result && result->error==Error::network && result->status==0 && result->body.empty());
        assert(!fresh.take());
        recovery.join();
        assert(next.configured && !next.transfer.setupFailed && !next.transfer.cancelled
               && next.transfer.code==CURLE_COULDNT_CONNECT && next.connectionAttempts==1 && next.addressValid);
        assert(recovery.queries.load()==1 && recovery.replies.load()==1 && !recovery.failed.load());
        std::cout<<"PASS fresh worker resolved DNS; HTTPS deliberately refused\n";
    }
    curl_global_cleanup();
}
