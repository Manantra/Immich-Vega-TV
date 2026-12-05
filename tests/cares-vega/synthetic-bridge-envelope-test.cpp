// SPDX-License-Identifier: GPL-3.0-only
#include "SyntheticBridgeEnvelope.h"
#include <cassert>
#include <iostream>
int main(){
    using namespace immich::candidate;
    auto first=syntheticEnvelope(), second=syntheticEnvelope();
    const std::string prefix="{\"error\":\"none\",\"status\":200,\"mime\":\"image/png\",\"body\":\"";
    assert(first==second&&first.size()==prefix.size()+bridgeBodyLength+2);
    assert(first.compare(0,prefix.size(),prefix)==0&&first.substr(first.size()-2)=="\"}");
    for(std::size_t i=0;i<bridgeBodyLength;++i)assert(first[prefix.size()+i]=="QUJD"[i%4]);
    first[prefix.size()]='X';
    assert(second[prefix.size()]=='Q');
    std::cout<<"PASS bounded independent synthetic envelopes\n";
}
