// SPDX-License-Identifier: GPL-3.0-only
#pragma once
#include "generated/ImmichScopedTransportSpec.h"
#include "ScopedTransportCore.h"
namespace ImmichScopedTransportTurboModule {
class ImmichScopedTransport : public ImmichScopedTransportSpec {
public:
    ImmichScopedTransport();
    std::string openSession(std::string origin,std::string prefix,std::string key,std::string scope) override;
    bool switchScope(std::string token,std::string scope) override;
    std::string startRequest(std::string token,std::string id,std::string path,std::string method,std::string body,double bytes) override;
    std::string takeRequest(std::string token,std::string id) override;
    bool releaseImage(std::string token,std::string id) override;
    bool cancel(std::string token,std::string id) override;
    bool closeSession(std::string token) override;
private:
    immich::scoped::ScopedTransportCore core_;
};
}
