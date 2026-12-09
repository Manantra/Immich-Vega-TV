// SPDX-License-Identifier: GPL-3.0-only
#include "ImageDimensions.h"
#include "StaticImageFixtures.h"
#include <cassert>
#include <iostream>
#include <array>
namespace s=immich::scoped;
namespace f=image_fixture;
using A=s::ImageAdmission;
static void be32(std::string& b,std::size_t p,std::uint32_t n){
    for(int i=0;i<4;++i)b[p+i]=static_cast<char>(n>>(24-8*i));
}
static std::string pngSize(std::uint32_t w,std::uint32_t h){
    auto b=f::pngA;be32(b,16,w);be32(b,20,h);return b;
}
static void le32(std::string& b,std::size_t p,std::uint32_t n){
    for(int i=0;i<4;++i)b[p+i]=static_cast<char>(n>>(8*i));
}
static std::string chunk(std::string tag,std::string bytes){
    tag.resize(8);le32(tag,4,static_cast<std::uint32_t>(bytes.size()));
    tag+=bytes;if(bytes.size()%2)tag+=char(0);return tag;
}
static std::string riff(std::string chunks){
    std::string b="RIFF0000WEBP"+chunks;le32(b,4,static_cast<std::uint32_t>(b.size()-8));return b;
}
int main(){
    const std::array<std::pair<std::string_view,std::string_view>,6> fixtures={{{"image/png",f::pngA},{"image/png",f::pngB},
        {"image/jpeg",f::jpeg},{"image/jpeg",f::jpegProgressive},{"image/webp",f::webp},{"image/webp",f::webpl}}};
    for(auto [mime,bytes]:fixtures){
        assert(s::admitImage(mime,bytes,false)==A::valid);
        assert(s::admitImage(mime,bytes,true)==A::valid);
        for(std::size_t i=0;i<bytes.size();++i)
            assert(s::admitImage(mime,bytes.substr(0,i),true)==A::invalid);
        assert(s::admitImage(mime,std::string(bytes)+"trailing",true)==A::invalid);
        for(auto wrong:{"image/gif","text/html","application/json"})
            assert(s::admitImage(wrong,bytes,true)==A::invalid);
        for(auto other:{"image/png","image/jpeg","image/webp"})
            if(mime!=other)assert(s::admitImage(other,bytes,true)==A::invalid);
    }
    assert(s::admitImage("image/png",pngSize(1024,1024),false)==A::valid);
    assert(s::admitImage("image/png",pngSize(1025,1),false)==A::limit);
    assert(s::admitImage("image/png",pngSize(4096,2048),true)==A::valid);
    assert(s::admitImage("image/png",pngSize(4096,2049),true)==A::limit);
    assert(s::admitImage("image/png",pngSize(4097,1),true)==A::limit);
    assert(s::admitImage("image/png",pngSize(0xffffffff,0xffffffff),true)==A::limit);
    assert(s::admitImage("image/png",pngSize(0,1),true)==A::invalid);
    auto b=f::pngA;b.insert(33,b.substr(8,25));assert(s::admitImage("image/png",b,true)==A::invalid);
    b=f::pngA;b.insert(33,f::hex("000000086163544c")+std::string(12,char(0)));
    assert(s::admitImage("image/png",b,true)==A::invalid);
    b=f::pngA;b[24]=16;assert(s::admitImage("image/png",b,true)==A::invalid);
    b=f::pngA;b[25]=3;assert(s::admitImage("image/png",b,true)==A::invalid);
    b=f::pngA;be32(b,33,0xffffffff);assert(s::admitImage("image/png",b,true)==A::invalid);
    b=f::jpeg;
    auto sof=b.find(f::hex("ffc0"));assert(sof!=std::string::npos);
    b[sof+5]=0x20;b[sof+6]=0;b[sof+7]=0x20;b[sof+8]=0;
    assert(s::admitImage("image/jpeg",b,true)==A::limit);
    b=f::jpeg;b[sof+5]=b[sof+6]=0;assert(s::admitImage("image/jpeg",b,true)==A::invalid);
    b=f::jpeg;b.insert(sof,b.substr(sof,2+static_cast<unsigned char>(b[sof+3])));
    assert(s::admitImage("image/jpeg",b,true)==A::invalid);
    b=f::jpeg;b.insert(b.size()-2,f::hex("ffdc00040002"));
    assert(s::admitImage("image/jpeg",b,true)==A::invalid);
    std::string x(10,char(0));x[4]=x[7]=1;
    assert(s::admitImage("image/webp",riff(chunk("VP8X",x)+f::webp.substr(12)),true)==A::valid);
    x[4]=2;assert(s::admitImage("image/webp",riff(chunk("VP8X",x)+f::webp.substr(12)),true)==A::invalid);
    x[4]=1;x[0]=2;assert(s::admitImage("image/webp",riff(chunk("VP8X",x)+f::webp.substr(12)),true)==A::invalid);
    b=f::webpl;auto data=b.substr(20);assert(static_cast<unsigned char>(data[0])==0x2f);
    le32(data,1,4095u|(2048u<<14));assert(s::admitImage("image/webp",riff(chunk("VP8L",data)),true)==A::limit);
    b=f::webp;b[26]=0;b[27]=0;assert(s::admitImage("image/webp",b,true)==A::invalid);
    assert(s::admitImage("image/webp",riff(f::webp.substr(12)+f::webpl.substr(12)),true)==A::invalid);
    // Mutate every byte with deterministic masks. Sanitizer runs check bounds,
    // not whether arbitrary damaged compressed streams are decodable.
    for(auto [mime,bytes]:fixtures)for(std::size_t i=0;i<bytes.size();++i)
        for(unsigned mask:{1u,128u,255u}){
            b=bytes;b[i]=static_cast<char>(static_cast<unsigned char>(b[i])^mask);
            (void)s::admitImage(mime,b,true);
        }
    std::cout<<"PASS static image dimensions, format admission, bounds, animation, duplicate frames and malformed container checks\n";
}
