// SPDX-License-Identifier: GPL-3.0-only
// Evaluation only: pure admission/accounting for one thumbnail page.
// The existing two-file viewer store and its recovery policy are unchanged.
// No filesystem operations, network calls, endpoint policy or renderer access.
#pragma once
#include <array>
#include <algorithm>
#include <cstddef>
#include <cstdint>
#include <optional>

namespace immich::candidate {
class GalleryPageBudget final {
public:
    static constexpr std::size_t maxFiles=12;
    static constexpr std::size_t maxFileBytes=512*1024;
    static constexpr std::size_t maxPageBytes=4*1024*1024;
    GalleryPageBudget()=default;
    GalleryPageBudget(const GalleryPageBudget&)=delete;
    GalleryPageBudget& operator=(const GalleryPageBudget&)=delete;

    // IDs are the positive monotonic serials validated by the native session.
    // The returned byte cap MUST be enforced by the transport and store.
    // Reserve before admitting a worker, not after buffering its response.
    std::optional<std::size_t> reserve(std::uint64_t id) noexcept {
        if(failed_||pending_||id==0||id<=last_||count()==maxFiles||bytes_>=maxPageBytes)return {};
        const auto limit=std::min(maxFileBytes,maxPageBytes-bytes_);
        pending_=Slot{id,limit};
        last_=id;
        return limit;
    }
    // A worker has joined, and a complete privately owned file is confirmed.
    // On an inconsistent result, retain the charge and fail closed.
    bool commit(std::uint64_t id,std::size_t actualBytes) noexcept {
        if(failed_)return false;
        if(!matches(id)||actualBytes==0||actualBytes>pending_->bytes)return uncertain();
        auto it=std::find_if(files_.begin(),files_.end(),[](const Slot& s){return s.id==0;});
        if(it==files_.end()||actualBytes>maxPageBytes-bytes_)return uncertain();
        *it=Slot{id,actualBytes};
        bytes_+=actualBytes;
        pending_.reset();
        return true;
    }
    // Only after the worker joined and no unpublished file remains.
    bool discardConfirmed(std::uint64_t id) noexcept {
        if(failed_)return false;
        if(!matches(id))return uncertain();
        pending_.reset();
        return true;
    }
    // The owner must check admission before invoking its private-store removal.
    bool canRelease(std::uint64_t id) const noexcept {
        return !failed_&&!pending_&&id!=0&&find(id)!=files_.end();
    }
    // Only after successful native removal. No budget is credited on failure.
    bool releaseConfirmed(std::uint64_t id) noexcept {
        if(!canRelease(id))return false;
        auto it=std::find_if(files_.begin(),files_.end(),[id](const Slot& s){return s.id==id;});
        bytes_-=it->bytes;
        *it=Slot{};
        return true;
    }
    // Native admission/write/remove/recovery state is uncertain. No more
    // credits or work. Destroy this owner only as part of checked cleanup;
    // a new owner requires independently confirmed store recovery.
    void invalidate() noexcept {failed_=true;}
    bool failed()const noexcept{return failed_;}
    std::size_t count()const noexcept {
        return static_cast<std::size_t>(std::count_if(files_.begin(),files_.end(),
            [](const Slot& s){return s.id!=0;}));
    }
    std::size_t committedBytes()const noexcept{return bytes_;}
    std::size_t chargedBytes()const noexcept{return bytes_+(pending_?pending_->bytes:0);}
private:
    struct Slot {std::uint64_t id=0;std::size_t bytes=0;};
    using Slots=std::array<Slot,maxFiles>;
    Slots::const_iterator find(std::uint64_t id)const noexcept {
        return std::find_if(files_.begin(),files_.end(),[id](const Slot& s){return s.id==id;});
    }
    bool matches(std::uint64_t id)const noexcept{return pending_&&pending_->id==id;}
    bool uncertain()noexcept{invalidate();return false;}
    Slots files_{};
    std::optional<Slot> pending_;
    std::size_t bytes_=0;
    std::uint64_t last_=0;
    bool failed_=false;
};

// Pure recovery-size validation, for use by a future dedicated gallery
// recovery owner. It must still validate names, permissions, ownership,
// file type, locking and all entries before performing any cleanup.
// Zero-byte partial files consume a slot but no byte budget.
class GalleryRecoveryBudget final {
public:
    bool observe(std::size_t bytes) noexcept {
        if(failed_)return false;
        if(count_>=GalleryPageBudget::maxFiles||bytes>GalleryPageBudget::maxFileBytes||
           bytes>GalleryPageBudget::maxPageBytes-total_){
            failed_=true;
            return false;
        }
        ++count_;
        total_+=bytes;
        return true;
    }
    bool valid()const noexcept{return !failed_;}
    std::size_t count()const noexcept{return count_;}
    std::size_t bytes()const noexcept{return total_;}
private:
    std::size_t count_=0,total_=0;
    bool failed_=false;
};
}
