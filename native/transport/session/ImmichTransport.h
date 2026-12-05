// SPDX-License-Identifier: GPL-3.0-only
#pragma once
#include "generated/ImmichTransportSpec.h"
#include "Session.h"
namespace ImmichTransportTurboModule {
class ImmichTransport : public ImmichTransportSpec {
public:
    ImmichTransport();
    ~ImmichTransport() noexcept;
    std::string openSession(std::string origin, std::string apiPrefix, std::string key) override;
    com::amazon::kepler::turbomodule::Promise request(std::string session, std::string id,
        std::string relative, std::string method, std::string body, double maxBytes) override;
    bool cancel(std::string session, std::string id) override;
    bool closeSession(std::string session) override;
private:
    std::shared_ptr<immich::transport::Session> session_;
};
}
