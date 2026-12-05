// SPDX-License-Identifier: GPL-3.0-only
// Host-only c-ares evaluation. Never queries the user's configured DNS.
#include <ares.h>
#include <arpa/inet.h>
#include <poll.h>
#include <cassert>
#include <chrono>
#include <iostream>
#include <map>
#include <string>
#include <vector>

struct Result {
    unsigned calls = 0;
    int status = ARES_SUCCESS;
    unsigned ipv4 = 0;
    unsigned ipv6 = 0;
    bool loopback = true;
};

using Sockets = std::map<ares_socket_t, short>;

static void changed(void* arg, ares_socket_t fd, int read, int write) {
    auto& sockets = *static_cast<Sockets*>(arg);
    if (!read && !write) sockets.erase(fd);
    else sockets[fd] = static_cast<short>((read ? POLLIN : 0) | (write ? POLLOUT : 0));
}

static void resolved(void* arg, int status, int, ares_addrinfo* info) {
    auto& result = *static_cast<Result*>(arg);
    ++result.calls;
    result.status = status;
    if (info) {
        for (auto* node = info->nodes; node; node = node->ai_next) {
            if (!node->ai_addr) {
                result.loopback = false;
            } else if (node->ai_family == AF_INET && node->ai_addrlen >= sizeof(sockaddr_in)) {
                ++result.ipv4;
                const auto* address = reinterpret_cast<const sockaddr_in*>(node->ai_addr);
                result.loopback &= ntohl(address->sin_addr.s_addr) == 0x7f000001;
            } else if (node->ai_family == AF_INET6 && node->ai_addrlen >= sizeof(sockaddr_in6)) {
                ++result.ipv6;
                const auto* address = reinterpret_cast<const sockaddr_in6*>(node->ai_addr);
                result.loopback &= IN6_IS_ADDR_LOOPBACK(&address->sin6_addr);
            } else {
                result.loopback = false;
            }
        }
        ares_freeaddrinfo(info);
    }
}

static void pump(ares_channel_t* channel, const Sockets& sockets, Result& result) {
    const auto deadline = std::chrono::steady_clock::now() + std::chrono::seconds(4);
    while (!result.calls && std::chrono::steady_clock::now() < deadline) {
        std::vector<pollfd> fds;
        for (const auto& entry : sockets) fds.push_back({entry.first, entry.second, 0});
        const int n = poll(fds.data(), static_cast<nfds_t>(fds.size()), 25);
        assert(n >= 0);
        std::vector<ares_fd_events_t> events;
        for (const auto& fd : fds) {
            unsigned mask = 0;
            if (fd.revents & (POLLIN | POLLERR | POLLHUP | POLLNVAL)) mask |= ARES_FD_EVENT_READ;
            if (fd.revents & POLLOUT) mask |= ARES_FD_EVENT_WRITE;
            if (mask) events.push_back({fd.fd, mask});
        }
        assert(ares_process_fds(channel, events.data(), events.size(), ARES_PROCESS_FLAG_NONE) == ARES_SUCCESS);
    }
    assert(result.calls == 1);
}

int main(int argc, char** argv) {
    if (argc != 4) return 2;
    const std::string mode = argv[1], port = argv[2];
    if (port.empty() || port.size() > 5 || port.find_first_not_of("0123456789") != std::string::npos ||
        std::stoi(port) < 1024 || std::stoi(port) > 65535) return 2;
    if (mode != "direct" && mode != "search" && mode != "hosts" &&
        mode != "missing" && mode != "cancel" && mode != "destroy" &&
        mode != "ipv6" && mode != "dual") return 2;
    assert(ares_library_init(ARES_LIB_INIT_ALL) == ARES_SUCCESS);
    assert(std::string(ares_version(nullptr)) == "1.34.9");
    Sockets sockets;
    Result result;
    ares_options options{};
    char dns[] = "b", files[] = "fb", domain[] = "lab.invalid";
    char* domains[] = {domain};
    options.lookups = mode == "hosts" ? files : dns;
    options.hosts_path = argv[3];
    options.domains = domains;
    options.ndomains = 1;
    options.ndots = 1;
    options.timeout = 12000;
    options.tries = 1;
    options.qcache_max_ttl = 0;
    options.sock_state_cb = changed;
    options.sock_state_cb_data = &sockets;
    ares_channel_t* channel = nullptr;
    const int mask = ARES_OPT_LOOKUPS | ARES_OPT_HOSTS_FILE | ARES_OPT_DOMAINS |
        ARES_OPT_NDOTS | ARES_OPT_TIMEOUTMS | ARES_OPT_TRIES | ARES_OPT_QUERY_CACHE | ARES_OPT_SOCK_STATE_CB;
    assert(ares_init_options(&channel, &options, mask) == ARES_SUCCESS);
    // Test-only override before any lookup; no system/public DNS access.
    assert(ares_set_servers_csv(channel, ("127.0.0.1:" + port).c_str()) == ARES_SUCCESS);
    ares_addrinfo_hints hints{};
    hints.ai_family = mode == "ipv6" ? AF_INET6 : mode == "dual" ? AF_UNSPEC : AF_INET;
    const char* name = mode == "search" ? "immich" :
        mode == "hosts" ? "host-only.lab.invalid" :
        mode == "missing" ? "missing.lab.invalid." :
        (mode == "cancel" || mode == "destroy") ? "stall.lab.invalid." : "immich.lab.invalid.";
    ares_getaddrinfo(channel, name, nullptr, &hints, resolved, &result);
    if (mode == "cancel" || mode == "destroy") {
        std::string signal;
        // The independent fixture must first observe the unanswered query.
        assert(std::getline(std::cin, signal) && signal == "stop");
        assert(result.calls == 0);
        if (mode == "cancel") {
            ares_cancel(channel);
            assert(result.calls == 1 && result.status == ARES_ECANCELLED);
            assert(ares_queue_active_queries(channel) == 0);
        } else {
            ares_destroy(channel);
            channel = nullptr;
            assert(result.calls == 1 && result.status == ARES_EDESTRUCTION);
        }
        assert(result.ipv4 == 0 && result.ipv6 == 0);
    } else {
        pump(channel, sockets, result);
        if (mode == "missing") {
            assert(result.status == ARES_ENOTFOUND && result.ipv4 == 0 && result.ipv6 == 0);
        } else {
            assert(result.status == ARES_SUCCESS && result.loopback);
            if (mode == "ipv6") assert(result.ipv4 == 0 && result.ipv6 > 0);
            else if (mode == "dual") assert(result.ipv4 > 0 && result.ipv6 > 0);
            else assert(result.ipv4 > 0 && result.ipv6 == 0);
        }
    }
    if (channel) ares_destroy(channel);
    assert(result.calls == 1 && sockets.empty());
    ares_library_cleanup();
    std::cout << "PASS " << mode << ": one callback, empty socket registry\n";
}
