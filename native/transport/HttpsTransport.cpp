// SPDX-License-Identifier: GPL-3.0-only
#include "HttpsTransport.h"
#include <curl/curl.h>
#include <algorithm>
#include <memory>

namespace immich::transport {
namespace {
constexpr std::size_t maxBody = 6 * 1024 * 1024;
bool printableAscii(const std::string& value) {
    return std::all_of(value.begin(), value.end(), [](unsigned char ch) {
        return ch >= 33 && ch <= 126;
    });
}
bool valid(const Request& r) {
    if (r.origin.size() > 2048 || r.origin.rfind("https://", 0) != 0 ||
        r.origin.size() <= 8 || !printableAscii(r.origin) ||
        r.origin.find_first_of("/?#@\\", 8) != std::string::npos ||
        r.path.empty() || r.path.size() > 4096 || r.path[0] != '/' ||
        r.path.rfind("//", 0) == 0 || !printableAscii(r.path) ||
        r.path.find_first_of("#\\") != std::string::npos ||
        (r.anonymous ? !r.apiKey.empty() : r.apiKey.empty()) ||
        r.apiKey.size() > 512 || !printableAscii(r.apiKey) ||
        r.caFile.empty() || r.caFile.find('\0') != std::string::npos ||
        r.maxBytes == 0 || r.maxBytes > maxBody ||
        r.timeoutMs < 100 || r.timeoutMs > 30000 ||
        r.json.size() > 65536 || (!r.post && !r.json.empty())) return false;
    return true;
}
struct Buffer {
    std::string data;
    std::size_t limit;
    bool exceeded = false;
    bool failed = false;
};
std::size_t writeBody(char* p, std::size_t size, std::size_t count, void* context) noexcept {
    auto& b = *static_cast<Buffer*>(context);
    if (size && count > (b.limit - b.data.size()) / size) {
        b.exceeded = true;
        return 0;
    }
    const auto n = size * count;
    try { b.data.append(p, n); }
    catch (...) { b.failed = true; return 0; }
    return n;
}
int progress(void* context, curl_off_t, curl_off_t, curl_off_t, curl_off_t) noexcept {
    return static_cast<const std::atomic_bool*>(context)->load() ? 1 : 0;
}
struct Headers {
    curl_slist* list = nullptr;
    ~Headers() { curl_slist_free_all(list); }
    bool append(const char* line) {
        auto* next = curl_slist_append(list, line);
        if (!next) return false;
        list = next;
        return true;
    }
};
}
const char* errorName(Error error) noexcept {
    switch (error) {
        case Error::none: return "none";
        case Error::invalid_input: return "invalid_input";
        case Error::setup: return "setup";
        case Error::redirect: return "redirect";
        case Error::limit: return "limit";
        case Error::cancelled: return "cancelled";
        case Error::timeout: return "timeout";
        case Error::tls: return "tls";
        case Error::network: return "network";
    }
    return "setup";
}
Response perform(const Request& r, const std::atomic_bool& cancelled) {
    if (!valid(r)) return {Error::invalid_input, 0, {}};
    if (cancelled.load()) return {Error::cancelled, 0, {}};
    // C++ static initialization is thread-safe. Do not global_cleanup while
    // other threads may be using libcurl.
    static const CURLcode initialized = curl_global_init(CURL_GLOBAL_DEFAULT);
    if (initialized != CURLE_OK) return {};
    std::unique_ptr<CURLU, decltype(&curl_url_cleanup)> url(curl_url(), curl_url_cleanup);
    if (!url) return {};
    const std::string target = r.origin + r.path;
    if (curl_url_set(url.get(), CURLUPART_URL, target.c_str(), CURLU_DISALLOW_USER) != CURLUE_OK)
        return {Error::invalid_input, 0, {}};
    Headers headers;
    const auto key = "x-api-key: " + r.apiKey;
    if ((!r.anonymous && !headers.append(key.c_str())) || !headers.append("Accept: application/json") ||
        (r.post && !headers.append("Content-Type: application/json"))) return {};
    Buffer buffer{{}, r.maxBytes};
    std::unique_ptr<CURL, decltype(&curl_easy_cleanup)> easy(curl_easy_init(), curl_easy_cleanup);
    if (!easy) return {};
    // Every option must succeed; the pinned Vega build compiles proxy/netrc
    // support out, so those two options are unnecessary there.
#define SET(option, value) if (curl_easy_setopt(easy.get(), option, value) != CURLE_OK) return {}
    SET(CURLOPT_CURLU, url.get());
    SET(CURLOPT_PROTOCOLS_STR, "https");
    SET(CURLOPT_REDIR_PROTOCOLS_STR, "https");
    SET(CURLOPT_FOLLOWLOCATION, 0L);
    SET(CURLOPT_DISALLOW_USERNAME_IN_URL, 1L);
    SET(CURLOPT_UNRESTRICTED_AUTH, 0L);
    SET(CURLOPT_SSL_VERIFYPEER, 1L);
    SET(CURLOPT_SSL_VERIFYHOST, 2L);
    SET(CURLOPT_SSLVERSION, static_cast<long>(CURL_SSLVERSION_TLSv1_2));
    SET(CURLOPT_CAINFO, r.caFile.c_str());
    SET(CURLOPT_CAPATH, static_cast<const char*>(nullptr));
#ifndef IMMICH_TRANSPORT_NO_PROXY_NETRC
    SET(CURLOPT_PROXY, "");
    SET(CURLOPT_NETRC, static_cast<long>(CURL_NETRC_IGNORED));
#endif
    SET(CURLOPT_VERBOSE, 0L);
    SET(CURLOPT_NOSIGNAL, 1L);
    SET(CURLOPT_TIMEOUT_MS, r.timeoutMs);
    SET(CURLOPT_CONNECTTIMEOUT_MS, std::min(r.timeoutMs, 3000L));
    SET(CURLOPT_HTTPHEADER, headers.list);
    SET(CURLOPT_WRITEFUNCTION, writeBody);
    SET(CURLOPT_WRITEDATA, &buffer);
    SET(CURLOPT_NOPROGRESS, 0L);
    SET(CURLOPT_XFERINFOFUNCTION, progress);
    SET(CURLOPT_XFERINFODATA, &cancelled);
    // No cookie engine, share handle, debug callback, proxy or redirect.
    if (r.post) {
        SET(CURLOPT_POST, 1L);
        SET(CURLOPT_POSTFIELDS, r.json.c_str());
        SET(CURLOPT_POSTFIELDSIZE_LARGE, static_cast<curl_off_t>(r.json.size()));
    }
#undef SET
    const auto result = curl_easy_perform(easy.get());
    if (cancelled.load()) return {Error::cancelled, 0, {}};
    if (buffer.exceeded) return {Error::limit, 0, {}};
    if (buffer.failed) return {};
    if (result == CURLE_OPERATION_TIMEDOUT) return {Error::timeout, 0, {}};
    if (result == CURLE_PEER_FAILED_VERIFICATION || result == CURLE_SSL_CONNECT_ERROR ||
        result == CURLE_SSL_CACERT_BADFILE) return {Error::tls, 0, {}};
    if (result != CURLE_OK) return {Error::network, 0, {}};
    long status = 0;
    if (curl_easy_getinfo(easy.get(), CURLINFO_RESPONSE_CODE, &status) != CURLE_OK ||
        status < 100 || status > 599) return {};
    if (status >= 300 && status < 400) return {Error::redirect, status, {}};
    char* contentType = nullptr;
    std::string mime;
    if (curl_easy_getinfo(easy.get(), CURLINFO_CONTENT_TYPE, &contentType) == CURLE_OK && contentType) {
        const std::string raw(contentType);
        const auto token = raw.substr(0, raw.find(';'));
        if (token == "application/json" || token == "image/jpeg" ||
            token == "image/png" || token == "image/webp") mime = token;
    }
    return {Error::none, status, std::move(buffer.data), std::move(mime)};
}
}
