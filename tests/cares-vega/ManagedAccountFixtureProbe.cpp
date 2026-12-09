// SPDX-License-Identifier: GPL-3.0-only
#include "ImmichTransportProbe.h"
#include "AccountReplacementFixture.h"
namespace ImmichTransportProbeTurboModule {
std::string ImmichTransportProbe::accountReplacementFixture(){
    try{return immich::candidate::fixture::accountReplacementFixture();}
    catch(...){return "FAIL fixture exception";}
}
}
