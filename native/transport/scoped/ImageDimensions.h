// SPDX-License-Identifier: GPL-3.0-only
// Bounded static-image container/header inspection, NOT a codec validator.
#pragma once
#include <cstddef>
#include <cstdint>
#include <string_view>

namespace immich::scoped {
struct Dimensions {std::uint32_t width=0,height=0;};
enum class ImageAdmission {valid,invalid,limit};
namespace image_header {
using Bytes=std::string_view;
inline std::uint32_t u8(Bytes b,std::size_t p){return static_cast<unsigned char>(b[p]);}
inline std::uint32_t be16(Bytes b,std::size_t p){return (u8(b,p)<<8)|u8(b,p+1);}
inline std::uint32_t be32(Bytes b,std::size_t p){return (be16(b,p)<<16)|be16(b,p+2);}
inline std::uint32_t le24(Bytes b,std::size_t p){return u8(b,p)|(u8(b,p+1)<<8)|(u8(b,p+2)<<16);}
inline std::uint32_t le32(Bytes b,std::size_t p){return le24(b,p)|(u8(b,p+3)<<24);}
inline bool nonzero(Dimensions d){return d.width&&d.height;}

inline Dimensions png(Bytes b){
    if(b.size()<33||b.substr(0,8)!="\x89PNG\r\n\x1a\n")return {};
    Dimensions d;bool first=true,data=false,seenData=false,endedData=false,palette=false,indexed=false;
    for(std::size_t p=8;b.size()-p>=12;){
        const auto n=be32(b,p);
        if(n>b.size()-p-12)return {};
        const auto type=b.substr(p+4,4);
        const auto chunk=b.substr(p+8,n);
        p+=12+static_cast<std::size_t>(n);
        if(first){
            if(type!="IHDR"||n!=13)return {};
            first=false;d={be32(chunk,0),be32(chunk,4)};
            const auto depth=u8(chunk,8),color=u8(chunk,9);
            indexed=color==3;
            const bool format=(color==0&&(depth==1||depth==2||depth==4||depth==8))||
                (color==3&&(depth==1||depth==2||depth==4||depth==8))||
                ((color==2||color==4||color==6)&&depth==8);
            if(!nonzero(d)||!format||u8(chunk,10)||u8(chunk,11)||u8(chunk,12)>1)return {};
        }else if(type=="IHDR"||type=="acTL"||type=="fcTL"||type=="fdAT")return {};
        else if(type=="IDAT"){
            if(endedData||(indexed&&!palette))return {};
            seenData=true;if(n)data=true;
        }else{
            if(type=="IEND")return n==0&&data&&p==b.size()?d:Dimensions{};
            if(seenData)endedData=true;
            if(type=="PLTE"){
                if(palette||seenData||n==0||n>768||n%3)return {};
                palette=true;
            }else if(!(u8(type,0)&32))return {}; // unknown critical chunk
        }
    }
    return {};
}

// Walk through all JPEG scans, including escaped FF and restart markers.
// Reject deferred height (DNL), multiple frames and unsupported SOF modes.
inline Dimensions jpeg(Bytes b){
    if(b.size()<4||u8(b,0)!=0xff||u8(b,1)!=0xd8)return {};
    Dimensions d;bool scan=false,seenScan=false;
    std::uint32_t components=0;
    std::size_t p=2;
    while(p<b.size()){
        if(scan&&u8(b,p)!=0xff){++p;continue;}
        if(u8(b,p++)!=0xff)return {};
        while(p<b.size()&&u8(b,p)==0xff)++p;
        if(p==b.size())return {};
        const auto marker=u8(b,p++);
        if(scan&&(marker==0||(marker>=0xd0&&marker<=0xd7)))continue;
        scan=false;
        if(marker==0xd9)return seenScan&&p==b.size()?d:Dimensions{};
        if(b.size()-p<2)return {};
        const auto n=be16(b,p);
        if(n<2||n>b.size()-p)return {};
        const auto seg=b.substr(p+2,n-2);p+=n;
        if(marker==0xc0||marker==0xc1||marker==0xc2){
            if(nonzero(d)||seenScan||seg.size()<6||u8(seg,0)!=8)return {};
            d={be16(seg,3),be16(seg,1)};components=u8(seg,5);
            if(!nonzero(d)||(components!=1&&components!=3&&components!=4)||seg.size()!=6+3*components)return {};
        }else if(marker==0xda){
            if(!nonzero(d)||seg.empty())return {};
            const auto count=u8(seg,0);
            if(count==0||count>components||seg.size()!=4+2*count)return {};
            scan=seenScan=true;
        }else if(marker!=0xc4&&marker!=0xdb&&marker!=0xdd&&marker!=0xfe&&
                 !(marker>=0xe0&&marker<=0xef))return {};
    }
    return {};
}

inline Dimensions vp8(Bytes b){
    if(b.size()<10||(u8(b,0)&1)||((u8(b,0)>>1)&7)>3||
       b.substr(3,3)!="\x9d\x01\x2a")return {};
    const auto w=u8(b,6)|(u8(b,7)<<8),h=u8(b,8)|(u8(b,9)<<8);
    if((w|h)&0xc000)return {}; // no scaled frame dimensions
    return {w,h};
}
inline Dimensions vp8l(Bytes b){
    if(b.size()<5||u8(b,0)!=0x2f)return {};
    const auto bits=le32(b,1);
    if(bits>>29)return {};
    return {1+(bits&0x3fff),1+((bits>>14)&0x3fff)};
}
inline Dimensions webp(Bytes b){
    if(b.size()<20||b.substr(0,4)!="RIFF"||b.substr(8,4)!="WEBP"||le32(b,4)!=b.size()-8)return {};
    Dimensions canvas,d;bool ext=false,alpha=false,lossless=false,icc=false,exif=false,xmp=false;
    std::uint32_t flags=0;
    std::size_t p=12;
    while(p<b.size()){
        if(b.size()-p<8)return {};
        const auto type=b.substr(p,4);const auto n=le32(b,p+4);
        const bool first=p==12;
        p+=8;
        if(n>b.size()-p)return {};
        const auto chunk=b.substr(p,n);p+=n;
        if(n&1){if(p==b.size()||u8(b,p)!=0)return {};++p;}
        if(type=="VP8X"){
            if(!first||n!=10)return {};
            ext=true;flags=u8(chunk,0);
            if((flags&0xc3)||le24(chunk,1))return {}; // reserved bits and animation
            canvas={1+le24(chunk,4),1+le24(chunk,7)};
        }else if(type=="VP8 "||type=="VP8L"){
            if(nonzero(d)||(!first&&!ext))return {};
            lossless=type=="VP8L";d=lossless?vp8l(chunk):vp8(chunk);
            if(!nonzero(d)||(lossless&&alpha))return {};
        }else if(type=="ALPH"){
            if(!ext||alpha||nonzero(d)||!(flags&0x10)||n<1)return {};
            alpha=true;
        }else if(type=="ICCP"){
            if(!ext||icc||nonzero(d)||!(flags&0x20)||!n)return {};
            icc=true;
        }else if(type=="EXIF"||type=="XMP "){
            if(!ext||!nonzero(d)||!n)return {};
            auto& seen=type=="EXIF"?exif:xmp;
            const auto mask=type=="EXIF"?8:4;
            if(seen||!(flags&mask))return {};
            seen=true;
        }else return {}; // reject animation and unknown chunks
    }
    if(!nonzero(d))return {};
    if(ext&&(canvas.width!=d.width||canvas.height!=d.height||
       icc!=bool(flags&0x20)||exif!=bool(flags&8)||xmp!=bool(flags&4)||
       (!lossless&&alpha!=bool(flags&0x10))))return {};
    return d;
}
} // namespace image_header

inline ImageAdmission admitImage(std::string_view mime,std::string_view bytes,bool preview){
    using namespace image_header;
    const auto d=mime=="image/png"?png(bytes):mime=="image/jpeg"?jpeg(bytes):
        mime=="image/webp"?webp(bytes):Dimensions{};
    if(!nonzero(d))return ImageAdmission::invalid;
    const std::uint32_t edge=preview?4096:1024;
    const std::uint64_t pixels=preview?8ull*1024*1024:1024ull*1024;
    if(d.width>edge||d.height>edge||std::uint64_t(d.width)*d.height>pixels)
        return ImageAdmission::limit;
    return ImageAdmission::valid;
}
}
