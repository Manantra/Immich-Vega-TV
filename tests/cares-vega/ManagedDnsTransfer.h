// SPDX-License-Identifier: GPL-3.0-only
// Test-only adapter: actual multi driver with an isolated c-ares DNS fixture.
#pragma once
#include "CurlDnsProbe.h"
#include "MultiTransfer.h"

namespace curldnsprobe {
struct ManagedObservation {
    immich::candidate::Transfer transfer;
    unsigned connectionAttempts=0;
    bool addressValid=false;
    bool configured=false;
};

// The fixture belongs to the owner, outliving the worker and its curl handles.
inline void managedTransfer(Fixture& fixture, const std::atomic_bool& stop,
                            ManagedObservation& observed) {
    Control control{fixture,stop};
    immich::candidate::Easy easy(curl_easy_init(),curl_easy_cleanup);
    if (!easy) return;
    const auto resolver="127.0.0.1:"+std::to_string(fixture.port);
#define SET(option,value) if (curl_easy_setopt(easy.get(),option,value)!=CURLE_OK) return
    SET(CURLOPT_URL,fixture.stalled ? "https://stall.lab.invalid./" : "https://immich.lab.invalid./");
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
    observed.configured=true;
    // The fixture's own cancel flag is deliberately ignored. Only the
    // external owner can cancel this pending lookup via the worker flag.
    observed.transfer=immich::candidate::transfer(easy,stop);
    easy.reset();
    observed.connectionAttempts=control.connectionAttempts;
    observed.addressValid=control.addressValid;
}
}
