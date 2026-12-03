// SPDX-License-Identifier: GPL-3.0-only
#pragma once
#include "generated/ImmichTransportProbeSpec.h"
#include "ManagedWorker.h"
#include "ManagedDnsTransfer.h"
#include <memory>
#include <mutex>
#include <string>

namespace ImmichTransportProbeTurboModule {
class ImmichTransportProbe : public ImmichTransportProbeSpec {
public:
    ~ImmichTransportProbe() noexcept;
    std::string resolverVersion() override;
    bool startProbe(std::string id) override;
    std::string takeProbe(std::string id) override;
    std::string destroyProbe(std::string id) override;
private:
    std::mutex owner_;
    std::unique_ptr<curldnsprobe::Fixture> fixture_;
    curldnsprobe::ManagedObservation observation_;
    std::weak_ptr<int> capture_;
    std::string id_;
    // Destroy before fixture or observation even during member teardown.
    std::unique_ptr<immich::candidate::WorkerPrototype> worker_;
};
}
