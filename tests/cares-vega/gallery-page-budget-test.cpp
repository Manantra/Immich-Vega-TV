// SPDX-License-Identifier: GPL-3.0-only
#include "GalleryPageBudget.h"
#include "PrivateImages.h"
#include <cassert>
#include <iostream>
#include <limits>
#include <type_traits>
using immich::candidate::GalleryPageBudget;
using immich::candidate::PrivateImages;
using B=GalleryPageBudget;
static_assert(B::maxFiles==12&&B::maxFileBytes==512*1024&&B::maxPageBytes==4*1024*1024);
static_assert(!std::is_copy_constructible_v<B>);
static_assert(PrivateImages::maxBytes==6*1024*1024);
void invariant(const B& b){
    assert(b.count()<=B::maxFiles&&b.committedBytes()<=b.chargedBytes()&&b.chargedBytes()<=B::maxPageBytes);
}
int main(){
    {
        B b;
        // A hypothetical 250-square RGB PNG-sized workload. The byte count
        // is synthetic, not a claim about a real server's compression.
        constexpr std::size_t size=188000;
        for(std::uint64_t id=1;id<=12;++id){
            assert(b.reserve(id)==B::maxFileBytes);
            assert(b.chargedBytes()==(id-1)*size+B::maxFileBytes);
            assert(!b.reserve(id+1)&&!b.canRelease(1));
            assert(b.commit(id,size));invariant(b);
        }
        assert(b.count()==12&&b.committedBytes()==12*size&&!b.reserve(13));
        assert(!b.releaseConfirmed(999)&&b.canRelease(5)&&b.releaseConfirmed(5));
        assert(!b.releaseConfirmed(5)&&!b.reserve(5));
        assert(b.reserve(13)==B::maxFileBytes&&b.commit(13,size));
        for(std::uint64_t id=1;id<=13;++id)if(id!=5)assert(b.releaseConfirmed(id));
        assert(b.count()==0&&b.chargedBytes()==0&&!b.reserve(13));invariant(b);
    }
    {
        B b;
        for(std::uint64_t id=1;id<=7;++id){
            assert(b.reserve(id)==B::maxFileBytes&&b.commit(id,B::maxFileBytes));
        }
        assert(b.reserve(8)==B::maxFileBytes&&b.commit(8,B::maxFileBytes-1));
        assert(b.reserve(9)==1&&b.chargedBytes()==B::maxPageBytes);
        assert(b.commit(9,1)&&!b.reserve(10)&&b.count()==9);
        assert(b.releaseConfirmed(9)&&b.reserve(10)==1);
        assert(b.discardConfirmed(10)&&b.committedBytes()==B::maxPageBytes-1);
        assert(!b.reserve(10)&&b.reserve(11)==1&&b.commit(11,1));invariant(b);
    }
    {
        B b;
        assert(!b.reserve(0)&&b.reserve(1)==B::maxFileBytes);
        assert(!b.releaseConfirmed(1)&&b.discardConfirmed(1));
        assert(!b.reserve(1)&&b.reserve(2)==B::maxFileBytes);
        assert(b.commit(2,1)&&b.committedBytes()==1&&b.chargedBytes()==1);
        assert(b.reserve(std::numeric_limits<std::uint64_t>::max())==B::maxFileBytes);
        assert(b.discardConfirmed(std::numeric_limits<std::uint64_t>::max())&&!b.reserve(3));
        assert(b.releaseConfirmed(2)&&b.committedBytes()==0);invariant(b);
    }
    for(int scenario=0;scenario<5;++scenario){
        B b;
        assert(b.reserve(1)&&b.commit(1,100));
        assert(b.reserve(2));
        if(scenario==0)assert(!b.commit(2,0));
        if(scenario==1)assert(!b.commit(2,B::maxFileBytes+1));
        if(scenario==2)assert(!b.commit(3,10));
        if(scenario==3)assert(!b.discardConfirmed(3));
        if(scenario==4)b.invalidate(); // e.g. uncertain native cleanup
        assert(b.failed()&&!b.reserve(3)&&!b.canRelease(1)&&!b.releaseConfirmed(1));
        assert(!b.discardConfirmed(2)&&!b.commit(2,100));
        assert(b.count()==1&&b.committedBytes()==100&&b.chargedBytes()==100+B::maxFileBytes);
        invariant(b);
    }
    {
        B b;
        // Deterministic stress: many page replacements and cancellations.
        for(std::uint64_t id=1;id<=1200;++id){
            const auto limit=b.reserve(id);
            assert(limit&&*limit<=B::maxFileBytes);
            if(id%3==0)assert(b.discardConfirmed(id));
            else{
                assert(b.commit(id,1+id%1000));
                assert(b.canRelease(id)&&b.releaseConfirmed(id));
            }
            invariant(b);assert(b.chargedBytes()==0);
        }
    }
    {
        using R=immich::candidate::GalleryRecoveryBudget;
        R empty;assert(empty.valid()&&empty.count()==0&&empty.bytes()==0);
        R twelve;
        for(int i=0;i<11;++i)assert(twelve.observe(188000));
        assert(twelve.observe(0)&&twelve.count()==12&&twelve.bytes()==11*188000);
        assert(!twelve.observe(0)&&!twelve.valid()&&!twelve.observe(1));
        R total;
        for(int i=0;i<8;++i)assert(total.observe(B::maxFileBytes));
        assert(total.observe(0)&&total.bytes()==B::maxPageBytes);
        assert(!total.observe(1)&&!total.valid());
        R oversized;
        assert(!oversized.observe(B::maxFileBytes+1)&&!oversized.valid());
        R overflow;
        assert(!overflow.observe(std::numeric_limits<std::size_t>::max())&&!overflow.valid());
        // Every possible remaining byte is accounted for, even on a
        // small final partial response.
        R partial;
        for(int i=0;i<7;++i)assert(partial.observe(B::maxFileBytes));
        assert(partial.observe(B::maxFileBytes-1)&&partial.observe(1));
        assert(partial.valid()&&partial.bytes()==B::maxPageBytes);
    }
    std::cout<<"PASS 12-slot thumbnail budget, per-file and total-byte caps, reservations, confirmed cleanup and fail-closed accounting; recovery size validation\n";
}
