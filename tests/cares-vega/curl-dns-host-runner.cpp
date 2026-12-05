// SPDX-License-Identifier: GPL-3.0-only
#include "CurlDnsProbe.h"
#include <iostream>
int main(int argc, char**) {
    std::atomic_bool cancelled{false};
    if (argc==2) {
        if (curl_global_init(CURL_GLOBAL_DEFAULT)!=CURLE_OK) return 2;
        const auto result=curldnsprobe::one(true,cancelled,true);
        std::cout<<result<<"\n";
        return result.rfind("easy baseline curl=",0)==0?0:1;
    }
    for (int i=0;i<3;i++) {
        const auto result=curldnsprobe::run(cancelled);
        std::cout<<result<<"\n";
        if (result.rfind("curl DNS cancellation and recovery pass ",0)!=0) return 1;
    }
}
