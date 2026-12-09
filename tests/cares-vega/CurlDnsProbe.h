// SPDX-License-Identifier: GPL-3.0-only
// Disposable diagnostic: exercise libcurl's real c-ares UDP lookup.
// No real hostname, credential, TLS connection or system DNS configuration.
#pragma once
#include <curl/curl.h>
#include <arpa/inet.h>
#include <sys/socket.h>
#include <unistd.h>
#include <poll.h>
#include <array>
#include <atomic>
#include <chrono>
#include <cstring>
#include <memory>
#include <string>
#include <thread>

namespace curldnsprobe {
using Clock = std::chrono::steady_clock;

struct Socket {
    int fd = -1;
    ~Socket() { if (fd >= 0) close(fd); }
    Socket() = default;
    Socket(const Socket&) = delete;
    Socket& operator=(const Socket&) = delete;
};

struct Fixture {
    Socket socket;
    std::atomic_bool stop{false};
    std::atomic_bool cancel{false};
    std::atomic_bool failed{false};
    std::atomic_uint queries{0}, replies{0};
    unsigned failureCode=0;
    unsigned packetLength=0, questionType=0;
    std::atomic<long long> observedMs{-1};
    const bool stalled;
    const Clock::time_point started = Clock::now();
    std::thread thread;
    unsigned port = 0;
    explicit Fixture(bool stall) : stalled(stall) {
        socket.fd = ::socket(AF_INET, SOCK_DGRAM, 0);
        if (socket.fd < 0) return;
        sockaddr_in local{};
        local.sin_family = AF_INET;
        local.sin_addr.s_addr = htonl(INADDR_LOOPBACK);
        socklen_t len = sizeof(local);
        if (bind(socket.fd, reinterpret_cast<sockaddr*>(&local), sizeof(local)) != 0 ||
            getsockname(socket.fd, reinterpret_cast<sockaddr*>(&local), &len) != 0) return;
        port = ntohs(local.sin_port);
        if (port == 0) return;
        thread = std::thread([this] { serve(); });
    }
    void join() {
        stop = true;
        if (thread.joinable()) thread.join();
    }
    ~Fixture() { join(); }
    void serve() noexcept {
        // Only accept one A question for the fixed, absolute fixture name.
        const unsigned char expectedStall[] = {5,'s','t','a','l','l',3,'l','a','b',7,'i','n','v','a','l','i','d',0,0,1,0,1};
        const unsigned char expectedRecovery[] = {6,'i','m','m','i','c','h',3,'l','a','b',7,'i','n','v','a','l','i','d',0,0,1,0,1};
        const auto* expected = stalled ? expectedStall : expectedRecovery;
        const auto size = stalled ? sizeof(expectedStall) : sizeof(expectedRecovery);
        while (!stop.load()) {
            pollfd ready{socket.fd, POLLIN, 0};
            int n = poll(&ready, 1, 25);
            if (n < 0) { failureCode=1; failed = true; break; }
            if (n == 0) continue;
            std::array<unsigned char, 4096> packet{};
            sockaddr_in peer{};
            socklen_t len = sizeof(peer);
            auto received = recvfrom(socket.fd, packet.data(), packet.size(), MSG_DONTWAIT,
                reinterpret_cast<sockaddr*>(&peer), &len);
            if (received < 0 || peer.sin_family != AF_INET ||
                ntohl(peer.sin_addr.s_addr) != INADDR_LOOPBACK ||
                static_cast<std::size_t>(received) < 12 + size ||
                (packet[2] & 0x80) || packet[4] != 0 || packet[5] != 1 ||
                std::memcmp(packet.data()+12, expected, size) != 0) {
                packetLength = received > 0 ? static_cast<unsigned>(received) : 0;
                if (packetLength >= 12+size) questionType=packet[12+size-4]*256+packet[12+size-3];
                failureCode=2;
                failed = true;
                break;
            }
            const auto count=++queries;
            if (count>8 || (!stalled && count!=1)) { failureCode=3; failed = true; break; }
            if(count==1) observedMs = std::chrono::duration_cast<std::chrono::milliseconds>(Clock::now()-started).count();
            if (stalled) {
                // The fixture received a real DNS question but sends no answer.
                cancel = true;
                continue;
            }
            // Standard positive A answer, no extra records.
            packet[2]=0x81; packet[3]=0x80;
            packet[6]=0; packet[7]=1;
            packet[8]=0; packet[9]=0; packet[10]=0; packet[11]=0;
            const unsigned char answer[] = {0xc0,0x0c,0,1,0,1,0,0,0,0,0,4,127,0,0,1};
            std::memcpy(packet.data()+12+size,answer,sizeof(answer));
            const auto responseSize=12+size+sizeof(answer);
            if(sendto(socket.fd,packet.data(),responseSize,0,reinterpret_cast<sockaddr*>(&peer),len)
               != static_cast<ssize_t>(responseSize)) { failureCode=4; failed=true; break; }
            ++replies;
        }
    }
};

struct Control {
    Fixture& fixture;
    const std::atomic_bool& externalCancel;
    unsigned progressAborts = 0;
    unsigned connectionAttempts = 0;
    bool addressValid = true;
    bool callbackCancellation = false;
};
inline int progress(void* arg, curl_off_t, curl_off_t, curl_off_t, curl_off_t) noexcept {
    auto& c = *static_cast<Control*>(arg);
    if (c.callbackCancellation && c.fixture.cancel.load()) { ++c.progressAborts; return 1; }
    return c.externalCancel.load() || c.fixture.failed.load() ? 1 : 0;
}
// Validate the resolved endpoint, then refuse all actual connections.
// A successful resolution is not an HTTPS success.
inline curl_socket_t denyConnect(void* arg, curlsocktype purpose, struct curl_sockaddr* address) noexcept {
    auto& c = *static_cast<Control*>(arg);
    ++c.connectionAttempts;
    if (!address || purpose != CURLSOCKTYPE_IPCXN || address->family != AF_INET ||
        address->addrlen < sizeof(sockaddr_in)) c.addressValid = false;
    else {
        const auto* ip = reinterpret_cast<const sockaddr_in*>(&address->addr);
        c.addressValid &= ntohl(ip->sin_addr.s_addr) == INADDR_LOOPBACK && ntohs(ip->sin_port) == 443;
    }
    return CURL_SOCKET_BAD;
}

inline std::string one(bool stalled, const std::atomic_bool& cancelled, bool baseline=false) {
    Fixture fixture(stalled);
    if (!fixture.thread.joinable()) return "fixture setup failed";
    Control control{fixture,cancelled};
    control.callbackCancellation=baseline;
    std::unique_ptr<CURL,decltype(&curl_easy_cleanup)> easy(curl_easy_init(),curl_easy_cleanup);
    if (!easy) return "curl setup failed";
    const std::string resolver="127.0.0.1:"+std::to_string(fixture.port);
#define SET(option,value) if (curl_easy_setopt(easy.get(),option,value)!=CURLE_OK) return "option failed"
    SET(CURLOPT_URL,stalled ? "https://stall.lab.invalid./" : "https://immich.lab.invalid./");
    SET(CURLOPT_DNS_SERVERS,resolver.c_str());
    SET(CURLOPT_IPRESOLVE,static_cast<long>(CURL_IPRESOLVE_V4));
    SET(CURLOPT_NOSIGNAL,1L);
    SET(CURLOPT_CONNECTTIMEOUT_MS,8000L);
    SET(CURLOPT_TIMEOUT_MS,10000L);
    SET(CURLOPT_PROTOCOLS_STR,"https");
    SET(CURLOPT_FOLLOWLOCATION,0L);
    SET(CURLOPT_SSL_VERIFYPEER,1L);
    SET(CURLOPT_SSL_VERIFYHOST,2L);
#ifndef IMMICH_TRANSPORT_NO_PROXY_NETRC
    SET(CURLOPT_PROXY,"");
    SET(CURLOPT_NETRC,static_cast<long>(CURL_NETRC_IGNORED));
#endif
    SET(CURLOPT_NOPROGRESS,0L);
    SET(CURLOPT_XFERINFOFUNCTION,progress);
    SET(CURLOPT_XFERINFODATA,&control);
    SET(CURLOPT_OPENSOCKETFUNCTION,denyConnect);
    SET(CURLOPT_OPENSOCKETDATA,&control);
#undef SET
    CURLcode code=CURLE_FAILED_INIT;
    bool removedActive=false;
    if (baseline) {
        code=curl_easy_perform(easy.get());
        easy.reset();
    } else {
        std::unique_ptr<CURLM,decltype(&curl_multi_cleanup)> multi(curl_multi_init(),curl_multi_cleanup);
        if (!multi || curl_multi_add_handle(multi.get(),easy.get())!=CURLM_OK) return "multi add failed";
        bool valid=true;
        int running=0;
        const auto watchdog=Clock::now()+std::chrono::seconds(11);
        do {
            if (curl_multi_perform(multi.get(),&running)!=CURLM_OK) {valid=false;break;}
            if (!running) {
                int queued=0;
                auto* msg=curl_multi_info_read(multi.get(),&queued);
                if (!msg || msg->msg!=CURLMSG_DONE || msg->easy_handle!=easy.get() || queued!=0) valid=false;
                else code=msg->data.result;
                break;
            }
            if (fixture.cancel.load() || cancelled.load() || fixture.failed.load()) {
                removedActive=true;
                break;
            }
            if (Clock::now()>=watchdog || curl_multi_poll(multi.get(),nullptr,0,25,nullptr)!=CURLM_OK) {valid=false;break;}
            if (fixture.cancel.load() || cancelled.load() || fixture.failed.load()) {
                removedActive=true;
                break;
            }
        } while (true);
        if (curl_multi_remove_handle(multi.get(),easy.get())!=CURLM_OK) {
            // On a remove failure, clean the multi first; do not free a handle
            // while it might still be owned. This remains a failed test.
            multi.reset();
            easy.reset();
            return "multi remove failed";
        }
        easy.reset();
        if (curl_multi_cleanup(multi.release())!=CURLM_OK || !valid) return "multi cleanup or drive failed";
    }
    fixture.join();
    const auto elapsed = std::chrono::duration_cast<std::chrono::milliseconds>(Clock::now()-fixture.started).count();
    if (baseline) {
        if (cancelled.load() || fixture.failed.load() || fixture.queries.load()==0 ||
            fixture.replies.load()!=0 || control.connectionAttempts!=0)
            return "easy baseline invalid";
        return "easy baseline curl="+std::to_string(code)+" progress_aborts="+
            std::to_string(control.progressAborts)+" queries="+std::to_string(fixture.queries.load())+
            " elapsed_ms="+std::to_string(elapsed);
    }
    if (cancelled.load() || fixture.failed.load() || fixture.queries.load()!=1 ||
        fixture.observedMs.load()<0 || elapsed-fixture.observedMs.load()>=5000)
        return "fixture or timing mismatch: mode="+std::string(stalled?"stall":"recovery")+
            " curl="+std::to_string(code)+" queries="+std::to_string(fixture.queries.load())+
            " failure="+std::to_string(fixture.failureCode)+" length="+std::to_string(fixture.packetLength)+
            " qtype="+std::to_string(fixture.questionType)+" attempts="+std::to_string(control.connectionAttempts)+
            " elapsed="+std::to_string(elapsed);
    if (stalled) {
        if (!removedActive || fixture.replies.load()!=0 ||
            control.connectionAttempts!=0)
            return "curl cancellation mismatch "+std::to_string(code);
        return "curl DNS aborted and cleaned "+std::to_string(elapsed-fixture.observedMs.load())+"ms";
    }
    if (code!=CURLE_COULDNT_CONNECT || fixture.replies.load()!=1 ||
        control.connectionAttempts!=1 || !control.addressValid || control.progressAborts!=0)
        return "curl recovery mismatch "+std::to_string(code);
    return "curl DNS resolved; connection deliberately refused";
}

inline std::string run(const std::atomic_bool& cancelled) {
    static const auto init = curl_global_init(CURL_GLOBAL_DEFAULT);
    if (init!=CURLE_OK) return "curl init failed";
    const auto* version=curl_version_info(CURLVERSION_NOW);
    if (!version || !version->ares || std::string(version->ares)!="1.34.9" ||
        std::string(version->version)!="8.23.0" || !(version->features&CURL_VERSION_ASYNCHDNS))
        return "version mismatch";
    auto first=one(true,cancelled);
    if (first.rfind("curl DNS aborted and cleaned ",0)!=0) return first;
    auto second=one(false,cancelled);
    if (second!="curl DNS resolved; connection deliberately refused") return second;
    return "curl DNS cancellation and recovery pass "+first.substr(std::string("curl DNS aborted and cleaned ").size());
}
}
