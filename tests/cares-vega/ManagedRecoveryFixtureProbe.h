// SPDX-License-Identifier: GPL-3.0-only
#pragma once
#include "generated/ImmichTransportProbeSpec.h"
#include "FileImageSession.h"
#include "RecoverablePrivateImages.h"
namespace ImmichTransportProbeTurboModule {
class ImmichTransportProbe : public ImmichTransportProbeSpec {
public:
    ImmichTransportProbe();
    ~ImmichTransportProbe() noexcept = default;
    std::string resolverVersion() override;
    double recoveredCount() override;
    std::string recoveryFixture() override;
    std::string openSession(std::string origin,std::string apiPrefix,std::string key) override;
    std::string startRequest(std::string token,std::string id,std::string path,std::string method,std::string body,double maxBytes) override;
    std::string takeRequest(std::string token,std::string id) override;
    bool releaseImage(std::string token,std::string id) override;
    bool cancel(std::string token,std::string id) override;
    bool closeSession(std::string token) override;
private:
    immich::candidate::BasicFileImageSession<immich::candidate::RecoverablePrivateImages> session_;
};
}
