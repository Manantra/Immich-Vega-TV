// SPDX-License-Identifier: GPL-3.0-only
// Exercise the exact resolver helper before cross-compiling the diagnostic.
#include "DnsProbe.h"
#include <iostream>
#include <thread>
int main() {
    std::atomic_bool cancelled{false};
    std::string result;
    std::thread worker([&] { result=dnsprobe::run(true,cancelled); });
    std::string line;
    const bool stop = std::getline(std::cin,line) && line == "stop";
    cancelled=true;
    worker.join();
    if(!stop || result!="dns cancelled and destroyed")return 1;
    cancelled=false;
    if(dnsprobe::run(false,cancelled)!="dns resolved and destroyed")return 2;
    std::cout<<"PASS native DNS worker\n";
}
