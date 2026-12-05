// SPDX-License-Identifier: GPL-3.0-only
#include "Session.h"
#include <curl/curl.h>
#include <openssl/crypto.h>
#include <algorithm>
#include <limits>
#include <regex>
#include <utility>

namespace immich::transport {
namespace {
void wipe(std::string& value) noexcept {
    if (!value.empty()) OPENSSL_cleanse(value.data(), value.size());
    value.clear();
}
struct WipeOnExit {
    std::string& value;
    ~WipeOnExit() { wipe(value); }
};
bool validOrigin(const std::string& value) {
    if (value.size() > 2048) return false;
    static const std::regex syntax(R"(^https://([A-Za-z0-9.-]+|\[[0-9a-fA-F:]+\])(:[0-9]{1,5})?$)");
    if (!std::regex_match(value, syntax)) return false;
    std::unique_ptr<CURLU, decltype(&curl_url_cleanup)> url(curl_url(), curl_url_cleanup);
    if (!url || curl_url_set(url.get(), CURLUPART_URL, value.c_str(), CURLU_DISALLOW_USER) != CURLUE_OK)
        return false;
    char* host = nullptr;
    if (curl_url_get(url.get(), CURLUPART_HOST, &host, 0) != CURLUE_OK) return false;
    const bool present = host && *host;
    curl_free(host);
    return present;
}
bool validPrefix(const std::string& value) {
    if (value.size() > 1024) return false;
    static const std::regex syntax(R"(^(?:/[A-Za-z0-9_-][A-Za-z0-9._~-]*)*/api$)");
    return std::regex_match(value, syntax);
}
bool validKey(const std::string& key) {
    return !key.empty() && key.size() <= 512 &&
        std::all_of(key.begin(), key.end(), [](unsigned char ch){return ch >= 33 && ch <= 126;});
}
std::size_t endpointLimit(const std::string& path, const std::string& method) {
    constexpr std::size_t twoMiB = 2 * 1024 * 1024;
    if (method == "POST") return path == "/search/metadata" ? twoMiB : 0;
    if (method != "GET" || path.size() > 256) return 0;
    if (path == "/server/version") return 65536;
    if (path == "/albums") return twoMiB;
    static const std::string uuid = "[0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{12}";
    static const std::regex album("^/albums/" + uuid + "$");
    static const std::regex people(R"(^/people[?]withHidden=false&size=12&page=[1-9][0-9]{0,15}$)");
    static const std::regex portrait("^/people/" + uuid + "/thumbnail$");
    static const std::regex thumbnail("^/assets/" + uuid + "/thumbnail[?]size=thumbnail$");
    static const std::regex preview("^/assets/" + uuid + "/thumbnail[?]size=preview$");
    if (std::regex_match(path, album) || std::regex_match(path, people) ||
        std::regex_match(path, portrait) || std::regex_match(path, thumbnail)) return twoMiB;
    if (std::regex_match(path, preview)) return 6 * 1024 * 1024;
    return 0;
}
}
SessionJob::~SessionJob() noexcept { wipe(request.apiKey); }
Session::~Session() noexcept { shutdown(); }
std::string Session::open(std::string origin, std::string apiPrefix, std::string key) {
    WipeOnExit cleanup{key};
    if (!validOrigin(origin) || !validPrefix(apiPrefix) || !validKey(key)) return {};
    std::lock_guard<std::mutex> lock(mutex_);
    if (closed_ || !token_.empty() || active_ || generation_ == std::numeric_limits<std::uint64_t>::max()) return {};
    auto token = std::to_string(++generation_);
    origin_ = std::move(origin);
    prefix_ = std::move(apiPrefix);
    key_ = key;
    token_ = token;
    return token;
}
Admission Session::begin(const std::string& token, const std::string& id,
    const std::string& relative, const std::string& method, const std::string& body, double maxBytes) {
    if (id.empty() || id.size() > 64 || relative.size() > 256 ||
        (method == "POST" ? (body.empty() || body.size() > 16384) : !body.empty()))
        return {"invalid_input", {}};
    const auto limit = endpointLimit(relative, method);
    if (!(maxBytes >= 1 && maxBytes <= limit) || maxBytes != static_cast<std::size_t>(maxBytes))
        return {"invalid_input", {}};
    std::lock_guard<std::mutex> lock(mutex_);
    if (closed_ || token.empty() || token != token_) return {"invalid_session", {}};
    if (active_) return {"busy", {}};
    auto job = std::make_shared<SessionJob>();
    job->id = id;
    job->request = {origin_, prefix_ + relative, key_, "/pkg/assets/immich-public-ca.pem",
                    method == "POST", body, static_cast<std::size_t>(maxBytes), 12000};
    active_ = job;
    return {"none", job};
}
bool Session::cancel(const std::string& token, const std::string& id) {
    std::lock_guard<std::mutex> lock(mutex_);
    if (token.empty() || token != token_ || !active_ || active_->id != id) return false;
    active_->cancelled = true;
    return true;
}
void Session::clearLocked() noexcept {
    token_.clear(); origin_.clear(); prefix_.clear(); wipe(key_);
    if (active_) active_->cancelled = true;
}
bool Session::close(const std::string& token) {
    std::lock_guard<std::mutex> lock(mutex_);
    if (token.empty() || token != token_) return false;
    clearLocked();
    return true;
}
void Session::shutdown() noexcept {
    std::lock_guard<std::mutex> lock(mutex_);
    closed_ = true;
    clearLocked();
}
bool Session::finish(const std::shared_ptr<SessionJob>& job) {
    std::lock_guard<std::mutex> lock(mutex_);
    if (!job || active_ != job) return false;
    const bool deliver = !closed_ && !token_.empty() && !job->cancelled.load();
    active_.reset();
    return deliver;
}
}
