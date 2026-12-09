// SPDX-License-Identifier: GPL-3.0-only
#include "ScopedImageSession.h"
#include <cassert>
#include <chrono>
#include <iostream>
#include "AccountReplacementFixture.h"
#include "OfflineNavigationFixture.h"
#include "IssuedImageAudit.h"
#include <sys/wait.h>

using S=immich::candidate::ScopedImageSession;
using Scope=S::Scope;
using B=immich::candidate::GalleryPageBudget;
using namespace immich::transport;
const std::string base="/assets/12345678-1234-4234-8234-123456789002/thumbnail?size=";
const auto thumbnail=base+"thumbnail",preview=base+"preview";
static std::string id(unsigned i){return "immich-"+std::to_string(i);}
static bool exists(const std::string& p){struct stat st{};return ::lstat(p.c_str(),&st)==0;}
static S::Poll wait(S& session,const std::string& token,unsigned i){
    const auto deadline=std::chrono::steady_clock::now()+std::chrono::seconds(3);
    while(std::chrono::steady_clock::now()<deadline){
        auto result=session.take(token,id(i));
        if(std::string_view(result.error)!="pending")return result;
        std::this_thread::sleep_for(std::chrono::milliseconds(2));
    }
    assert(false&&"worker timeout");return {"timeout",{},{}};
}
static std::string receive(S& session,const std::string& token,unsigned i){
    auto r=wait(session,token,i);
    assert(std::string_view(r.error)=="none"&&r.response&&r.response->error==Error::none&&
        r.response->body.empty()&&r.file&&r.file->bytes&&exists(r.file->path));
    return r.file->path;
}
static std::string open(S& session,Scope scope){
    auto t=session.open("https://example.test","/api","synthetic",scope);assert(!t.empty());return t;
}
static void removeRoot(const std::string& path){
    assert(::unlink((path+"/gallery/owner.lock").c_str())==0&&::rmdir((path+"/gallery").c_str())==0);
    assert(::unlink((path+"/viewer/owner.lock").c_str())==0&&::rmdir((path+"/viewer").c_str())==0);
    assert(::unlink((path+"/scope.lock").c_str())==0&&::rmdir(path.c_str())==0);
}
static void offlineNavigation(){
    namespace fixture=immich::candidate::offline;
    const std::string base="/assets/12345678-1234-4234-8234-000000000002/thumbnail?size=";
    const auto thumbnail=base+"thumbnail",preview=base+"preview";
    char path[]="/tmp/immich-offline-nav-host-XXXXXX";
    assert(::mkdtemp(path));
    const std::string root=path;
    std::string firstFile,firstHash;
    {
        S s(root,fixture::perform);
        fixture::IssuedImageAudit audit(root);
        auto a=s.open(fixture::origin,"/api",fixture::firstKey,Scope::gallery);
        assert(!a.empty()&&s.start(a,id(1),thumbnail,"GET","",B::maxFileBytes)==std::string("none"));
        auto first=wait(s,a,1);
        assert(first.file&&first.file->bytes==sizeof(fixture::image0));
        firstFile=first.file->path;firstHash=first.file->sha256;
        assert(audit.record(firstFile,first.file->bytes)&&audit.count()==1);
        fixture::IssuedImageAudit retained(root);
        assert(retained.record(firstFile,first.file->bytes));
        assert(!retained.absent()&&retained.failed()&&!retained.finish());
        fixture::IssuedImageAudit wrongBytes(root);
        assert(!wrongBytes.record(firstFile,first.file->bytes+1)&&wrongBytes.failed());
        fixture::IssuedImageAudit external(root);
        assert(!external.record(root+"/../outside.png",1)&&external.failed());
        fixture::IssuedImageAudit duplicate(root);
        assert(duplicate.record(firstFile,first.file->bytes)&&!duplicate.record(firstFile,first.file->bytes));
        assert(firstHash=="d4990e4511b1b59cfa78a91e05eb1e74247449df7342966a9407585b92588b5c");
        // A gallery-to-gallery renewal uses two real scope transitions,
        // never the native same-scope no-op. No intermediate image issued.
        assert(s.switchScope(a,Scope::viewer)&&!exists(firstFile)&&audit.absent()&&audit.count()==1);
        assert(s.switchScope(a,Scope::gallery)&&audit.absent());
        assert(s.start(a,id(2),thumbnail,"GET","",B::maxFileBytes)==std::string("none"));
        auto renewed=wait(s,a,2);
        assert(renewed.file&&renewed.file->path!=firstFile&&renewed.file->sha256==firstHash);
        assert(audit.record(renewed.file->path,renewed.file->bytes)&&audit.count()==2);
        assert(!s.releaseImage(a,id(1))&&exists(renewed.file->path));
        assert(s.switchScope(a,Scope::viewer)&&audit.absent());
        assert(s.start(a,id(3),preview,"GET","",6*1024*1024)==std::string("none"));
        auto view=wait(s,a,3);assert(view.file&&view.file->sha256==firstHash);
        assert(audit.record(view.file->path,view.file->bytes)&&audit.count()==3);
        assert(s.close(a)&&!exists(view.file->path)&&audit.finish()&&audit.count()==0);
        assert(!retained.finish());
        auto b=s.open(fixture::origin,"/api",fixture::secondKey,Scope::gallery);
        assert(!b.empty()&&b!=a&&s.start(b,id(1),thumbnail,"GET","",B::maxFileBytes)==std::string("none"));
        auto second=wait(s,b,1);
        assert(second.file&&second.file->bytes==sizeof(fixture::image1)&&second.file->path!=firstFile);
        assert(second.file->sha256=="2c88be63de3f1789ee1171edf61610c00fb4092a1e12be0da69fba51e5f36dd4");
        assert(audit.record(second.file->path,second.file->bytes));
        assert(!s.releaseImage(a,id(1))&&!s.close(a)&&exists(second.file->path));
        assert(s.close(b)&&!exists(second.file->path)&&audit.finish()&&audit.count()==0);
    }
    removeRoot(root);
    std::atomic_bool stop{false};
    Request r{};r.origin=fixture::origin;r.apiKey=fixture::firstKey;r.path="/api"+thumbnail;r.maxBytes=512;
    assert(fixture::perform(r,stop).body.size()==sizeof(fixture::image0));
    r.apiKey="wrong";assert(fixture::perform(r,stop).error==Error::invalid_input);
    r.apiKey=fixture::secondKey;r.origin="https://other.invalid";assert(fixture::perform(r,stop).error==Error::invalid_input);
    r.origin=fixture::origin;r.path="/api/assets/invalid";assert(fixture::perform(r,stop).error==Error::invalid_input);
    r.path="/api"+thumbnail;r.maxBytes=1;assert(fixture::perform(r,stop).error==Error::limit);
    r.maxBytes=512;stop=true;assert(fixture::perform(r,stop).error==Error::cancelled);
    std::cout<<"PASS offline two-account PNG ownership, issued-path audit and fixed route policy\n";
}
static void auditLimits(){
    namespace fixture=immich::candidate::offline;
    char path[]="/tmp/immich-audit-host-XXXXXX";
    assert(::mkdtemp(path));
    const std::string root=path;
    const auto gallery=root+"/gallery",viewer=root+"/viewer",page=gallery+"/gallery-page-ABC123";
    assert(::mkdir(gallery.c_str(),0700)==0&&::mkdir(viewer.c_str(),0700)==0&&::mkdir(page.c_str(),0700)==0);
    fixture::IssuedImageAudit audit(root);
    for(std::size_t i=1;i<=fixture::IssuedImageAudit::capacity+1;++i){
        const auto file=page+"/thumb-"+std::to_string(i)+".png";
        const int fd=::open(file.c_str(),O_WRONLY|O_CREAT|O_EXCL|O_NOFOLLOW,0600);
        assert(fd>=0&&::write(fd,"x",1)==1&&::close(fd)==0);
        assert(audit.record(file,1)==(i<=fixture::IssuedImageAudit::capacity));
        assert(::unlink(file.c_str())==0);
    }
    assert(audit.failed()&&!audit.finish());
    const auto linked=page+"/thumb-1.png";
    assert(::symlink("missing.png",linked.c_str())==0);
    fixture::IssuedImageAudit symlink(root);
    assert(!symlink.record(linked,1)&&symlink.failed());
    assert(::unlink(linked.c_str())==0);
    const int fd=::open(linked.c_str(),O_WRONLY|O_CREAT|O_EXCL|O_NOFOLLOW,0600);
    assert(fd>=0&&::write(fd,"x",1)==1&&::close(fd)==0);
    fixture::IssuedImageAudit replaced(root);
    assert(replaced.record(linked,1)&&::unlink(linked.c_str())==0);
    assert(::symlink("missing.png",linked.c_str())==0);
    assert(!replaced.absent()&&replaced.failed());
    assert(::unlink(linked.c_str())==0);
    assert(::rmdir(page.c_str())==0&&::rmdir(gallery.c_str())==0&&::rmdir(viewer.c_str())==0&&::rmdir(root.c_str())==0);
    std::cout<<"PASS issued-path audit capacity and symlink rejection\n";
}
int main(){
    offlineNavigation();
    auditLimits();
    char path[]="/tmp/immich-scoped-host-XXXXXX";
    assert(::mkdtemp(path));
    const std::string root=path;
    std::atomic_bool stall{false},entered{false},badMime{false};
    std::atomic_size_t size{188000},seenLimit{0},calls{0};
    auto perform=[&](const Request& r,const std::atomic_bool& stop)->Response{
        assert(r.origin=="https://example.test"&&r.apiKey=="synthetic");
        seenLimit=r.maxBytes;++calls;
        if(stall){
            entered=true;
            while(!stop)std::this_thread::sleep_for(std::chrono::milliseconds(1));
            return {Error::cancelled,0,{}};
        }
        if(r.path=="/api/server/version")return {Error::none,200,"{}","application/json"};
        assert(r.path=="/api"+thumbnail||r.path=="/api"+preview);
        return {Error::none,200,std::string(size.load(),'x'),badMime?"text/plain":"image/png"};
    };
    {
        S s(root,perform);auto token=open(s,Scope::gallery);
        S contender(root,perform);assert(contender.open("https://example.test","/api","synthetic",Scope::viewer).empty());
        auto start=[&](unsigned i,const std::string& target=thumbnail,double cap=B::maxFileBytes){
            return std::string(s.start(token,id(i),target,"GET","",cap));
        };
        assert(start(1,preview)=="invalid_input");
        assert(start(1,"/people/12345678-1234-4234-8234-123456789002/thumbnail")=="invalid_input");
        assert(start(1,thumbnail+"&x=1")=="invalid_input");
        assert(start(1,thumbnail,B::maxFileBytes+1)=="invalid_input");
        assert(calls==0);
        std::array<std::string,12> gallery{};
        for(unsigned i=1;i<=12;++i){
            assert(start(i)=="none");
            assert(!s.switchScope(token,Scope::viewer)&&!s.releaseImage(token,id(i)));
            gallery[i-1]=receive(s,token,i);
            assert(seenLimit==B::maxFileBytes);
        }
        assert(start(13)=="limit"&&calls==12);
        assert(start(13,"/server/version",65536)=="none");
        auto version=wait(s,token,13);assert(version.response&&version.response->body=="{}"&&!version.file);
        assert(s.switchScope(token,Scope::viewer));
        for(const auto& p:gallery)assert(!exists(p));
        assert(!s.releaseImage(token,id(1))&&start(12,preview,6*1024*1024)=="invalid_input");
        size=3*1024*1024;
        assert(start(14,preview,6*1024*1024)=="none");
        auto first=receive(s,token,14);assert(seenLimit==6*1024*1024);
        assert(start(15,preview,6*1024*1024)=="none");
        auto second=receive(s,token,15);
        assert(start(16,preview,6*1024*1024)=="busy");
        assert(s.switchScope(token,Scope::gallery)&&!exists(first)&&!exists(second));
        assert(!s.releaseImage(token,id(14)));
        size=B::maxFileBytes;
        for(unsigned i=16;i<23;++i){assert(start(i)=="none");receive(s,token,i);}
        size=B::maxFileBytes-1;
        assert(start(23)=="none");receive(s,token,23);
        size=2;assert(start(24)=="none");
        auto limited=wait(s,token,24);assert(limited.response&&limited.response->error==Error::limit&&!limited.file&&seenLimit==1);
        size=1;assert(start(25)=="none");receive(s,token,25);
        assert(start(26)=="limit");
        assert(s.switchScope(token,Scope::viewer));
        badMime=true;size=3;
        assert(start(26,preview,65536)=="none");auto invalid=wait(s,token,26);
        assert(std::string_view(invalid.error)=="response"&&!invalid.file&&!invalid.response);
        badMime=false;
        stall=true;entered=false;
        assert(start(27,preview,65536)=="none");
        const auto deadline=std::chrono::steady_clock::now()+std::chrono::seconds(3);
        while(!entered&&std::chrono::steady_clock::now()<deadline)std::this_thread::sleep_for(std::chrono::milliseconds(1));
        assert(entered&&!s.switchScope(token,Scope::gallery));
        assert(s.cancel(token,id(27)));
        auto cancelled=wait(s,token,27);assert(cancelled.response&&cancelled.response->error==Error::cancelled&&!cancelled.file);
        assert(s.switchScope(token,Scope::gallery));
        entered=false;assert(start(28)=="none");
        const auto galleryDeadline=std::chrono::steady_clock::now()+std::chrono::seconds(3);
        while(!entered&&std::chrono::steady_clock::now()<galleryDeadline)
            std::this_thread::sleep_for(std::chrono::milliseconds(1));
        assert(entered&&s.close(token));
        stall=false;const auto old=token;token=open(s,Scope::viewer);
        assert(token!=old&&!s.switchScope(old,Scope::gallery)&&!s.releaseImage(old,id(1)));
        assert(start(1,preview,65536)=="none");auto fresh=receive(s,token,1);
        assert(!s.releaseImage(old,id(1))&&exists(fresh));
        assert(s.releaseImage(token,id(1))&&!exists(fresh)&&s.close(token));
    }
    const auto account=immich::candidate::fixture::accountReplacementFixture();
    std::cout<<account<<"\n";
    if(account!=immich::candidate::fixture::accountPass)return 1;
    // A cooperative process exits with a real synthetic file in one scope.
    // The next owner must recover it before admitting the other scope.
    for(const auto previous:{Scope::gallery,Scope::viewer}){
        const auto child=::fork();assert(child>=0);
        if(child==0){
            ::alarm(6);
            S s(root,perform);auto token=open(s,previous);
            assert(std::string(s.start(token,id(1),previous==Scope::gallery?thumbnail:preview,
                "GET","",65536))=="none");
            receive(s,token,1);
            ::_exit(0);
        }
        int status=0;
        assert(::waitpid(child,&status,0)==child&&WIFEXITED(status)&&WEXITSTATUS(status)==0);
        const auto oldRoot=root+(previous==Scope::gallery?"/gallery":"/viewer");
        auto hasPage=[&](){
            DIR* d=::opendir(oldRoot.c_str());assert(d);
            bool page=false;
            while(auto* e=::readdir(d)){
                const std::string_view n(e->d_name);
                if(n=="."||n==".."||n=="owner.lock")continue;
                assert(n.rfind(previous==Scope::gallery?"gallery-page-":"immich-probe-",0)==0);
                assert(!page);page=true;
            }
            assert(::closedir(d)==0);return page;
        };
        assert(hasPage());
        S s(root,perform);
        auto token=open(s,previous==Scope::gallery?Scope::viewer:Scope::gallery);
        assert(!hasPage());
        assert(s.close(token));
    }
    // Both namespaces must be checked before either scope becomes usable.
    // These are synthetic bytes in the known private host fixture only.
    {
        immich::candidate::GalleryPrivatePage g(root+"/gallery");assert(g.open()&&g.reserve(1));
        auto lease=g.writeReserved(1,"image/png","ABC");assert(lease);
        auto dir=lease->path.substr(0,lease->path.find_last_of('/'));
        const auto unknown=dir+"/unknown.txt";
        const int fd=::open(unknown.c_str(),O_WRONLY|O_CREAT|O_EXCL|O_NOFOLLOW,0600);
        assert(fd>=0&&::close(fd)==0&&!g.close()&&exists(unknown));
        S s(root,perform);
        assert(s.open("https://example.test","/api","synthetic",Scope::viewer).empty());
        assert(exists(unknown));
        assert(::unlink(unknown.c_str())==0&&::rmdir(dir.c_str())==0);
        assert(s.open("https://example.test","/api","synthetic",Scope::gallery).empty());
    }
    {
        S s(root,perform);auto t=open(s,Scope::gallery);
        assert(std::string(s.start(t,id(1),thumbnail,"GET","",B::maxFileBytes))=="none");
        auto p=receive(s,t,1);const auto dir=p.substr(0,p.find_last_of('/'));
        const auto unknown=dir+"/unexpected.txt";
        const int fd=::open(unknown.c_str(),O_WRONLY|O_CREAT|O_EXCL|O_NOFOLLOW,0600);
        assert(fd>=0&&::close(fd)==0);
        const auto before=calls.load();
        assert(!s.switchScope(t,Scope::viewer)&&!exists(p)&&exists(unknown));
        assert(std::string(s.start(t,id(2),preview,"GET","",65536))=="invalid_session"&&calls==before);
        assert(!s.close(t)&&s.open("https://example.test","/api","synthetic",Scope::gallery).empty());
        assert(::unlink(unknown.c_str())==0&&::rmdir(dir.c_str())==0);
    }
    removeRoot(root);
    std::cout<<"PASS shared scoped native session, 12/2 leases, reserved transfer caps, worker handoff, stale IDs, failure latching\n";
}
