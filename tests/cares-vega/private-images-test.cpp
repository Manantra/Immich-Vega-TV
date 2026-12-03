// SPDX-License-Identifier: GPL-3.0-only
#include "PrivateImages.h"
#include <cassert>
#include <fstream>
#include <iostream>
#include <iterator>
using immich::candidate::PrivateImages;
bool exists(const std::string& path){struct stat st{};return ::lstat(path.c_str(),&st)==0;}
int main(){
    std::string last,dir;
    {
        PrivateImages files;
        assert(files.open()&&!files.open()&&files.available());
        assert(!files.put("../escape","image/png","ABC",3));
        assert(!files.put("immich-01","image/png","ABC",3));
        assert(!files.put("immich-1","image/svg+xml","ABC",3));
        assert(!files.put("immich-1","image/png","ABC",2));
        assert(!files.put("immich-1","image/png","",3));
        auto a=files.put("immich-1","image/png","ABC",3);
        assert(a&&a->bytes==3&&a->sha256=="b5d4045c3f466fa91fe2cc6abe79232a1a57cdf104f7a26e716e0a1e2789df78");
        dir=a->path.substr(0,a->path.find_last_of('/'));
        struct stat st{};
        assert(::lstat(dir.c_str(),&st)==0&&(st.st_mode&0777)==0700);
        assert(::lstat(a->path.c_str(),&st)==0&&(st.st_mode&0777)==0600&&S_ISREG(st.st_mode));
        std::ifstream in(a->path,std::ios::binary);
        assert(std::string(std::istreambuf_iterator<char>(in),{})=="ABC");
        assert(!files.put("immich-1","image/png","ABC",3));
        auto b=files.put("immich-2","image/jpeg","XYZ",3);
        assert(b&&files.count()==2&&!files.available());
        assert(!files.put("immich-3","image/webp","123",3));
        assert(!files.release("wrong")&&files.release("immich-1")&&!exists(a->path));
        auto c=files.put("immich-3","image/webp","123",3);
        assert(c&&files.count()==2&&files.clear()&&!exists(b->path)&&!exists(c->path)&&!exists(dir));
        assert(files.open());
        auto d=files.put("immich-1","image/png","ABC",3);
        assert(d&&d->path!=a->path);last=d->path;dir=last.substr(0,last.find_last_of('/'));
    }
    assert(!exists(last)&&!exists(dir));
    {
        PrivateImages files;assert(files.open());
        std::string tooLarge(PrivateImages::maxBytes+1,'x');
        assert(!files.put("immich-1","image/png",tooLarge,tooLarge.size()));
        assert(files.clear());
    }
    std::cout<<"PASS bounded private files, permissions, bytes, release, fresh directory and destruction\n";
}
