// SPDX-License-Identifier: GPL-3.0-only
// Test-only, fixed-size synthetic envelope; not an actual image.
#pragma once
#include <string>
#include <cstddef>
namespace immich::candidate {
inline constexpr std::size_t bridgeBodyLength=4196080;
inline std::string syntheticEnvelope(){
    std::string result="{\"error\":\"none\",\"status\":200,\"mime\":\"image/png\",\"body\":\"";
    const auto offset=result.size();
    result.resize(offset+bridgeBodyLength);
    constexpr char pattern[]="QUJD";
    for(std::size_t i=0;i<bridgeBodyLength;++i)result[offset+i]=pattern[i%4];
    result+="\"}";
    return result;
}
}
