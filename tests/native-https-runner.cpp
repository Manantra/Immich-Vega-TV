// SPDX-License-Identifier: GPL-3.0-only
#include "../native/transport/HttpsTransport.h"
#include <chrono>
#include <iostream>
#include <thread>

int main(int argc, char** argv) {
    if (argc != 8) return 2;
    using namespace immich::transport;
    Request r{argv[1], argv[2], "immich-vega-synthetic-network-test", argv[3],
              std::string(argv[4]) == "POST", "", std::stoul(argv[5]), std::stol(argv[6])};
    if (r.post) r.json = "{}";
    const std::string mode = argv[4];
    if (mode == "ANONYMOUS" || mode == "MISSING_KEY") r.apiKey.clear();
    if (mode == "ANONYMOUS" || mode == "ANONYMOUS_WITH_KEY") r.anonymous = true;
    std::atomic_bool cancelled{false};
    const int cancelMs = std::stoi(argv[7]);
    std::thread canceller;
    if (cancelMs == 0) cancelled = true;
    if (cancelMs > 0) canceller = std::thread([&]{
        std::this_thread::sleep_for(std::chrono::milliseconds(cancelMs));
        cancelled = true;
    });
    if (r.path == "/cookie/pair") {
        r.path = "/cookie/set";
        const auto first = perform(r, cancelled);
        if (first.error != Error::none || first.status != 200) return 3;
        r.path = "/cookie/check";
    }
    const auto response = perform(r, cancelled);
    if (canceller.joinable()) canceller.join();
    // Never print headers, URLs or response contents.
    std::cout << errorName(response.error) << ' ' << response.status << ' ' << response.body.size() << '\n';
}
