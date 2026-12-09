// SPDX-License-Identifier: GPL-3.0-only
#pragma once
#include "generated/ImmichTransportProbeSpec.h"
#include "ManagedSession.h"
namespace ImmichTransportProbeTurboModule {
class ImmichTransportProbe : public ImmichTransportProbeSpec {
public:
    ImmichTransportProbe();
    ~ImmichTransportProbe() noexcept = default;
    std::string resolverVersion() override;
    std::string openProbe() override;
    std::string startProbe(std::string token,std::string id,std::string path) override;
    std::string takeProbe(std::string token,std::string id) override;
    bool cancelProbe(std::string token,std::string id) override;
    std::string closeProbe(std::string token) override;
private:
    immich::candidate::ManagedSession session_;
};
}
