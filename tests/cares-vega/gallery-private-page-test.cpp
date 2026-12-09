// SPDX-License-Identifier: GPL-3.0-only
#include "GalleryPrivatePage.h"
#include <cassert>
#include <fstream>
#include <iostream>
#include <iterator>
#include <sys/wait.h>

using immich::candidate::GalleryPrivatePage;
using B=GalleryPrivatePage::Budget;
static bool exists(const std::string& path){struct stat st{};return ::lstat(path.c_str(),&st)==0;}
static void seed(const std::string& path,std::size_t bytes){
    const int fd=::open(path.c_str(),O_WRONLY|O_CREAT|O_EXCL|O_NOFOLLOW,0600);
    assert(fd>=0&&::ftruncate(fd,static_cast<off_t>(bytes))==0&&::close(fd)==0);
}
int main(){
    char path[]="/tmp/immich-gallery-host-XXXXXX";
    assert(::mkdtemp(path));
    const std::string base=path,root=base+"/gallery-store",foreign=base+"/sentinel";
    seed(foreign,3);
    const auto stale=root+"/gallery-page-Ab12Cd";
    auto file=[&](unsigned i){return stale+"/thumb-"+std::to_string(i)+".png";};
    auto removed=[&](const std::string& p){assert(::unlink(p.c_str())==0);};
    {
        GalleryPrivatePage page(root);
        assert(page.open()&&!page.open()&&page.recovered()==0);
        GalleryPrivatePage contender(root);
        assert(!contender.open()&&!contender.close());
        std::string bytes(188000,'A');
        std::array<std::string,12> paths{};
        for(unsigned i=1;i<=12;++i){
            assert(page.reserve(i)==B::maxFileBytes);
            assert(!page.reserve(i+1));
            auto lease=page.writeReserved(i,"image/png",bytes);
            assert(lease&&lease->id==i&&lease->bytes==bytes.size()&&lease->sha256.size()==64);
            paths[i-1]=lease->path;
            struct stat st{};
            assert(::lstat(lease->path.c_str(),&st)==0&&S_ISREG(st.st_mode)&&
                (st.st_mode&07777)==0600&&st.st_nlink==1&&st.st_size==static_cast<off_t>(bytes.size()));
        }
        assert(page.count()==12&&page.chargedBytes()==12*bytes.size()&&!page.reserve(13));
        assert(!page.release(999)&&page.release(5)&&!exists(paths[4]));
        assert(page.reserve(13)&&!page.release(1));
        assert(page.discard(13)&&!page.reserve(13));
        assert(page.reserve(14)&&!page.writeReserved(14,"image/svg+xml","ABC"));
        assert(page.reserve(15)&&!page.writeReserved(15,"image/png",""));
        assert(page.reserve(16));
        const auto lease=page.writeReserved(16,"image/jpeg","ABC");
        assert(lease&&lease->sha256=="b5d4045c3f466fa91fe2cc6abe79232a1a57cdf104f7a26e716e0a1e2789df78");
        std::ifstream in(lease->path,std::ios::binary);
        assert(std::string(std::istreambuf_iterator<char>(in),{})=="ABC");
        assert(page.close()&&page.close()&&!page.open()&&!page.reserve(17));
        assert(page.count()==0&&page.chargedBytes()==0);
        for(const auto& p:paths)assert(!exists(p));
        assert(!exists(lease->path)&&exists(foreign));
    }
    {
        GalleryPrivatePage page(root);assert(page.open());
        const std::string max(B::maxFileBytes,'x');
        for(unsigned i=1;i<=7;++i)assert(page.reserve(i)==max.size()&&page.writeReserved(i,"image/webp",max));
        assert(page.reserve(8)==max.size()&&page.writeReserved(8,"image/webp",std::string_view(max).substr(1)));
        assert(page.reserve(9)==1&&!page.writeReserved(9,"image/png","AB"));
        assert(page.reserve(10)==1&&page.writeReserved(10,"image/png","A"));
        assert(page.chargedBytes()==B::maxPageBytes&&!page.reserve(11));
        assert(page.close()&&page.count()==0&&page.chargedBytes()==0);
    }
    {
        GalleryPrivatePage page(root);assert(page.close()&&!page.open());
    }
    {
        GalleryPrivatePage page(root);assert(page.open()&&page.reserve(1));
        assert(!page.writeReserved(2,"image/png","ABC")&&page.failed()&&!page.reserve(3));
        assert(!page.close());
    }
    {
        // Cleanup failure is observable and never grants another reservation.
        GalleryPrivatePage page(root);assert(page.open()&&page.reserve(1));
        const auto lease=page.writeReserved(1,"image/png","ABC");assert(lease);
        const auto dir=lease->path.substr(0,lease->path.find_last_of('/'));
        const auto sentinel=dir+"/unexpected.txt";
        seed(sentinel,1);
        assert(!page.close()&&!page.close()&&page.failed()&&!page.reserve(2));
        assert(!exists(lease->path)&&exists(sentinel));
        {GalleryPrivatePage other(root);assert(!other.open()&&exists(sentinel));}
        removed(sentinel);assert(::rmdir(dir.c_str())==0);
    }
    {
        // A pending reservation with no write can be closed cleanly.
        GalleryPrivatePage page(root);assert(page.open()&&page.reserve(1));
        assert(page.close()&&page.chargedBytes()==0&&page.count()==0);
    }
    // Real process exit without destructors, exclusively inside this random
    // synthetic host fixture. No personal files or emulator state involved.
    const pid_t child=::fork();assert(child>=0);
    if(child==0){
        GalleryPrivatePage page(root);assert(page.open());
        for(unsigned i=1;i<=12;++i)assert(page.reserve(i)&&page.writeReserved(i,"image/png","ABC"));
        ::_exit(0);
    }
    int status=0;
    assert(::waitpid(child,&status,0)==child&&WIFEXITED(status)&&WEXITSTATUS(status)==0);
    {
        GalleryPrivatePage page(root);assert(page.open()&&page.recovered()==12&&page.close());
    }
    // Seed only exact known synthetic residue names; refusal must preserve
    // all entries when any one violates the recovery policy.
    assert(::mkdir(stale.c_str(),0700)==0);
    seed(file(1),3);seed(file(2),0);
    const auto unknown=stale+"/unrelated.txt";
    seed(unknown,2);
    {GalleryPrivatePage page(root);assert(!page.open()&&exists(file(1))&&exists(file(2))&&exists(unknown));}
    removed(unknown);
    const auto link=file(3);
    assert(::symlink(foreign.c_str(),link.c_str())==0);
    {GalleryPrivatePage page(root);assert(!page.open()&&exists(link)&&exists(file(1))&&exists(foreign));}
    removed(link);
    assert(::link(foreign.c_str(),link.c_str())==0);
    {GalleryPrivatePage page(root);assert(!page.open()&&exists(link)&&exists(file(1))&&exists(foreign));}
    removed(link);
    const auto duplicate=stale+"/thumb-1.jpg";
    seed(duplicate,0);
    {GalleryPrivatePage page(root);assert(!page.open()&&exists(duplicate)&&exists(file(1)));}
    removed(duplicate);
    seed(file(3),B::maxFileBytes+1);
    {GalleryPrivatePage page(root);assert(!page.open()&&exists(file(3))&&exists(file(1)));}
    removed(file(3));
    for(unsigned i=3;i<=13;++i)seed(file(i),0);
    {GalleryPrivatePage page(root);assert(!page.open()&&exists(file(13))&&exists(file(1)));}
    for(unsigned i=3;i<=13;++i)removed(file(i));
    for(unsigned i=3;i<=10;++i)seed(file(i),B::maxFileBytes);
    {GalleryPrivatePage page(root);assert(!page.open()&&exists(file(10))&&exists(file(1)));}
    for(unsigned i=3;i<=10;++i)removed(file(i));
    assert(::chmod(file(1).c_str(),0644)==0);
    {GalleryPrivatePage page(root);assert(!page.open()&&exists(file(1))&&exists(file(2)));}
    assert(::chmod(file(1).c_str(),0600)==0);
    const auto foreignRoot=root+"/unrelated.txt";seed(foreignRoot,1);
    {GalleryPrivatePage page(root);assert(!page.open()&&exists(foreignRoot)&&exists(file(1)));}
    removed(foreignRoot);
    {GalleryPrivatePage page(root);assert(page.open()&&page.recovered()==2&&!exists(stale)&&page.close());}
    {GalleryPrivatePage page(root);assert(page.open()&&page.recovered()==0&&page.close());}
    assert(exists(foreign));
    removed(root+"/owner.lock");assert(::rmdir(root.c_str())==0);
    removed(foreign);assert(::rmdir(base.c_str())==0);
    std::cout<<"PASS separate gallery store, 12 leases, bounded bytes, owner exclusion, exact stale recovery and refusal\n";
}
