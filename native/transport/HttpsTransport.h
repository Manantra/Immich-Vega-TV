// SPDX-License-Identifier: GPL-3.0-only
#pragma once
#include <atomic>
#include <cstddef>
#include <string>

namespace immich::transport {
enum class Error { none, invalid_input, setup, redirect, limit, cancelled, timeout, tls, network };
struct Request {
    std::string origin; // HTTPS origin, no path, credentials or trailing slash
    std::string path;   // absolute path on this origin
    std::string apiKey;
    std::string caFile; // trusted configuration, never supplied by a remote server
    bool post = false;
    std::string json;
    std::size_t maxBytes = 65536;
    long timeoutMs = 5000;
    bool anonymous = false; // explicit opt-in; must not carry a key
};
struct Response {
    Error error = Error::setup;
    long status = 0;
    std::string body;
    std::string mime{};
};
// Blocking primitive: call on a dedicated worker only, not the JS/UI thread.
Response perform(const Request& request, const std::atomic_bool& cancelled);
const char* errorName(Error error) noexcept;
}
