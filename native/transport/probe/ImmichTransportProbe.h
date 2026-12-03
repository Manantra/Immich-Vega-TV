// SPDX-License-Identifier: GPL-3.0-only
#pragma once
#include "generated/ImmichTransportProbeSpec.h"
#include <memory>

namespace ImmichTransportProbeTurboModule {
class ImmichTransportProbe : public ImmichTransportProbeSpec {
public:
    ImmichTransportProbe();
    ~ImmichTransportProbe() noexcept;
    com::amazon::kepler::turbomodule::Promise runProbe(std::string id, std::string scenario) override;
    bool cancelProbe(std::string id) override;
private:
    struct State;
    std::shared_ptr<State> state_;
};
}
