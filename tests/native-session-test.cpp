// SPDX-License-Identifier: GPL-3.0-only
#include "../native/transport/session/Session.h"
#include <cassert>
#include <cstring>
#include <iostream>
#include <future>
#include <memory>
#include <limits>
#include <thread>
using immich::transport::Session;

int main() {
    Session s;
    for (const char* origin : {"http://example.test", "https://user@example.test",
        "https://example.test/", "https://example.test?x=1", "https://example.test#x",
        "https://example.test:99999", "https://example.test\\@other.test"})
        assert(s.open(origin, "/api", "dummy").empty());
    for (const char* prefix : {"/../api", "/sub/../api", "/%2e%2e/api", "/api/",
        "//api", "/sub?x/api"})
        assert(s.open("https://example.test", prefix, "dummy").empty());
    assert(s.open("https://example.test", "/api", "bad\r\nkey").empty());
    auto token = s.open("https://example.test:8443", "/photos/api", "dummy");
    assert(!token.empty());
    assert(s.open("https://other.test", "/api", "other").empty());
    auto begin = [&](const std::string& path, const std::string& method = "GET",
                     const std::string& body = "", double limit = 65536) {
        return s.begin(token, "one", path, method, body, limit);
    };
    for (const char* path : {"https://other.test/api/albums", "//other.test", "/../albums",
        "/albums?x=1", "/users", "/assets/12345678-1234-4234-8234-123456789002/video/playback"})
        assert(!begin(path).job);
    assert(!begin("/albums","DELETE").job);
    assert(!begin("/albums","GET","{}").job);
    assert(!begin("/search/metadata","POST","").job);
    assert(!begin("/search/metadata","POST",std::string(16385,'a')).job);
    assert(!begin("/server/version","GET","",65537).job);
    assert(!begin("/albums","GET","",std::numeric_limits<double>::quiet_NaN()).job);
    assert(!begin("/albums","GET","",1.5).job);
    assert(!s.begin("wrong","one","/albums","GET","",65536).job);
    auto active=begin("/albums");
    assert(active.job && active.job->request.origin=="https://example.test:8443");
    assert(active.job->request.path=="/photos/api/albums");
    assert(active.job->request.apiKey=="dummy");
    assert(active.job->request.caFile=="/pkg/assets/immich-public-ca.pem");
    assert(!begin("/albums").job);
    assert(!s.cancel("wrong","one") && !s.cancel(token,"wrong"));
    assert(s.cancel(token,"one") && active.job->cancelled);
    assert(!s.finish(active.job));
    auto metadata=begin("/search/metadata","POST","{}",2*1024*1024);
    assert(metadata.job && metadata.job->request.post);
    assert(s.close(token));
    assert(metadata.job->cancelled);
    assert(!s.cancel(token,"one"));
    assert(!begin("/albums").job);
    assert(s.open("https://other.test","/api","other").empty());
    assert(!s.finish(metadata.job));
    auto second=s.open("https://other.test","/api","other");
    assert(!second.empty() && second!=token);
    assert(!s.close(token));
    assert(!begin("/albums").job);
    auto next=s.begin(second,"new","/albums","GET","",65536);
    assert(next.job && next.job->request.apiKey=="other" && next.job->request.origin=="https://other.test");
    assert(s.finish(next.job));
    assert(!s.finish(next.job));
    auto last=s.begin(second,"last","/assets/12345678-1234-4234-8234-123456789002/thumbnail?size=preview","GET","",6*1024*1024);
    assert(last.job);
    s.shutdown();
    assert(last.job->cancelled && !s.finish(last.job));
    assert(s.open("https://example.test","/api","dummy").empty());
    // Model module-owner destruction while a worker still owns the
    // session/job. Barriers avoid using sleeps to assert ordering.
    auto owner=std::make_shared<Session>();
    auto shutdownToken=owner->open("https://example.test","/api","synthetic");
    auto admitted=owner->begin(shutdownToken,"worker","/albums","GET","",65536);
    assert(admitted.job);
    std::weak_ptr<Session> weak=owner;
    std::promise<void> workerStarted, allowFinish;
    auto ready=workerStarted.get_future();
    auto proceed=allowFinish.get_future();
    std::thread worker([session=owner,job=admitted.job,&workerStarted,proceed=std::move(proceed)]() mutable {
        workerStarted.set_value();
        proceed.get();
        assert(job->cancelled.load());
        assert(!session->finish(job));
        assert(!session->finish(job));
        assert(session->open("https://example.test","/api","synthetic").empty());
    });
    ready.get();
    owner->shutdown();
    owner->shutdown(); // idempotent and permanently closed
    assert(admitted.job->cancelled.load());
    assert(!owner->begin(shutdownToken,"queued","/albums","GET","",65536).job);
    assert(!owner->close(shutdownToken));
    owner.reset();
    admitted.job.reset();
    assert(!weak.expired());
    allowFinish.set_value();
    worker.join();
    assert(weak.expired());
    std::cout << "PASS concurrent shutdown: worker ownership retained until completion, stale delivery blocked\n";
    std::cout << "PASS native session policy, origin binding, stale tokens, cancellation and shutdown\n";
}
