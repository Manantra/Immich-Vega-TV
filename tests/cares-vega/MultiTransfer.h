// SPDX-License-Identifier: GPL-3.0-only
// Evaluation only. All easy/multi operations belong to the same worker.
#pragma once
#include <curl/curl.h>
#include <atomic>
#include <memory>

namespace immich::candidate {
struct Transfer {
    CURLcode code = CURLE_FAILED_INIT;
    bool setupFailed = true;
    bool cancelled = false;
};
using Easy = std::unique_ptr<CURL,decltype(&curl_easy_cleanup)>;
inline Transfer transfer(Easy& easy, const std::atomic_bool& stop) {
    if (stop.load()) return {CURLE_ABORTED_BY_CALLBACK,false,true};
    std::unique_ptr<CURLM,decltype(&curl_multi_cleanup)> multi(curl_multi_init(),curl_multi_cleanup);
    if (!multi || curl_multi_add_handle(multi.get(),easy.get())!=CURLM_OK) return {};
    Transfer result;
    for (;;) {
        if (stop.load()) {result={CURLE_ABORTED_BY_CALLBACK,false,true};break;}
        int running=0;
        if (curl_multi_perform(multi.get(),&running)!=CURLM_OK) break;
        if (stop.load()) {result={CURLE_ABORTED_BY_CALLBACK,false,true};break;}
        if (!running) {
            int queued=0;
            const auto* msg=curl_multi_info_read(multi.get(),&queued);
            if (msg && msg->msg==CURLMSG_DONE && msg->easy_handle==easy.get() && queued==0)
                result={msg->data.result,false,false};
            break;
        }
        if (curl_multi_poll(multi.get(),nullptr,0,25,nullptr)!=CURLM_OK) break;
    }
    if (curl_multi_remove_handle(multi.get(),easy.get())!=CURLM_OK) {
        // Fail closed; do not read response metadata after a cleanup failure.
        multi.reset();
        easy.reset();
        return {};
    }
    if (curl_multi_cleanup(multi.release())!=CURLM_OK) return {};
    return result;
}
}
