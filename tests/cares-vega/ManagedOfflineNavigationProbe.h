// SPDX-License-Identifier: GPL-3.0-only
#pragma once
#include "generated/ImmichTransportProbeSpec.h"
#include "ScopedImageSession.h"
#include "IssuedImageAudit.h"
namespace ImmichTransportProbeTurboModule {
class ImmichTransportProbe : public ImmichTransportProbeSpec {
public:
    ImmichTransportProbe();
    ~ImmichTransportProbe() noexcept = default;
    std::string resolverVersion() override;
    std::string openSession(std::string origin,std::string apiPrefix,std::string key,std::string scope) override;
    bool switchScope(std::string token,std::string scope) override;
    std::string startRequest(std::string token,std::string id,std::string path,std::string method,std::string body,double maxBytes) override;
    std::string takeRequest(std::string token,std::string id) override;
    bool releaseImage(std::string token,std::string id) override;
    bool cancel(std::string token,std::string id) override;
    bool closeSession(std::string token) override;
private:
    bool created_=false;
    std::string auditToken_;
    std::optional<immich::candidate::ScopedImageSession::Scope> auditScope_;
    immich::candidate::offline::IssuedImageAudit audit_;
    immich::candidate::ScopedImageSession session_;
};
}
