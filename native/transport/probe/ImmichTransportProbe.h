// SPDX-License-Identifier: GPL-3.0-only
#pragma once
#include "generated/ImmichTransportProbeSpec.h"
#include <memory>
#include "HttpsTransport.h"

namespace ImmichTransportProbeTurboModule {
class ImmichTransportProbe : public ImmichTransportProbeSpec {
public:
    ImmichTransportProbe();
    ~ImmichTransportProbe() noexcept;
    com::amazon::kepler::turbomodule::Promise runProbe(std::string id, std::string scenario) override;
    com::amazon::kepler::turbomodule::Promise requestFixture(std::string id, std::string origin,
        std::string path, std::string method, std::string key, std::string body, double maxBytes) override;
    bool cancelProbe(std::string id) override;
private:
    struct State;
    static void startRequest(const std::shared_ptr<State>& state, const std::string& id,
        immich::transport::Request request, bool envelope,
        const std::shared_ptr<com::amazon::kepler::turbomodule::Promise>& promise);
    std::shared_ptr<State> state_;
};
}
