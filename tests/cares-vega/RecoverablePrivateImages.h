// SPDX-License-Identifier: GPL-3.0-only
// Evaluation only. Keep the owner lock for the entire file-store lifetime.
#pragma once
#include "ImageRecoveryRoot.h"
#include "PrivateImages.h"
namespace immich::candidate {
class RecoverablePrivateImages{
public:
    using Lease=PrivateImages::Lease;
    explicit RecoverablePrivateImages(std::string path="/tmp/immich-probe-store-v1")
        :root_(std::move(path)),files_(root_.path()){}
    ~RecoverablePrivateImages(){clear();}
    bool open(){
        if(failed_||opened_||!root_.open())return false;
        try{
            if(files_.open()){opened_=true;return true;}
        }catch(...){}
        failed_=true; // refuse new sessions until process restart
        return false;
    }
    bool available()const noexcept{return opened_&&!failed_&&files_.available();}
    std::size_t recovered()const noexcept{return root_.recovered();}
    std::optional<Lease> put(const std::string& id,const std::string& mime,std::string_view bytes,std::size_t limit){
        if(!available())return {};
        return files_.put(id,mime,bytes,limit);
    }
    bool release(const std::string& id)noexcept{return opened_&&files_.release(id);}
    bool clear()noexcept{
        if(!opened_)return !failed_;
        if(!files_.clear()){failed_=true;return false;}
        opened_=false;
        root_.close();
        return !failed_;
    }
private:
    ImageRecoveryRoot root_;
    PrivateImages files_; // destroyed before the owner lock
    bool opened_=false,failed_=false;
};
}
