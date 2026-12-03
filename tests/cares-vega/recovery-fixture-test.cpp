// SPDX-License-Identifier: GPL-3.0-only
#include "RecoveryFixture.h"
#include <iostream>
int main(){
    const auto result=immich::candidate::fixture::recoveryFixture();
    std::cout<<result<<"\n";
    return result.rfind("PASS ",0)==0?0:1;
}
