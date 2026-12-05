// SPDX-License-Identifier: GPL-3.0-only
#pragma once
#include "generated/ImmichTransportProbeSpec.h"
#include "SplitImageSession.h"
namespace ImmichTransportProbeTurboModule {
class ImmichTransportProbe : public ImmichTransportProbeSpec {
public:
    ImmichTransportProbe();
    ~ImmichTransportProbe() noexcept = default;
    std::string resolverVersion() override;
    std::string syntheticEnvelope() override;
    std::string openSession(std::string origin,std::string apiPrefix,std::string key) override;
    std::string startRequest(std::string token,std::string id,std::string path,std::string method,std::string body,double maxBytes) override;
    std::string takeRequest(std::string token,std::string id) override;
    std::string takeImageBody(std::string token,std::string id) override;
    bool cancel(std::string token,std::string id) override;
    bool closeSession(std::string token) override;
private:
    immich::candidate::SplitImageSession session_;
};
}
