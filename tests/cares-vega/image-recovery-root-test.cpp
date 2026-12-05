// SPDX-License-Identifier: GPL-3.0-only
#include "RecoverablePrivateImages.h"
#include <cassert>
#include <fstream>
#include <iostream>
#include <sys/wait.h>
#include <signal.h>
using immich::candidate::ImageRecoveryRoot;
bool exists(const std::string& p){struct stat st{};return ::lstat(p.c_str(),&st)==0;}
void writeFile(const std::string& p){
    int fd=::open(p.c_str(),O_CREAT|O_EXCL|O_WRONLY,0600);
    assert(fd>=0&&::write(fd,"ABC",3)==3&&::close(fd)==0);
}
int main(){
    char path[]="/tmp/immich-recovery-host-XXXXXX";
    assert(::mkdtemp(path));
    const std::string base=path,root=base+"/store",foreign=base+"/foreign";
    const auto session=root+"/immich-probe-Ab12Cd";
    const auto image=session+"/immich-1.png";
    writeFile(foreign);
    int pipefd[2];assert(::pipe(pipefd)==0);
    pid_t pid=::fork();assert(pid>=0);
    if(pid==0){
        ::alarm(8); // avoid a stranded child if the parent assertion fails
        ::close(pipefd[0]);
        ImageRecoveryRoot owner(root);
        assert(owner.open()&&::mkdir(session.c_str(),0700)==0);
        writeFile(image);
        assert(::write(pipefd[1],"R",1)==1);
        for(;;)::pause();
    }
    ::close(pipefd[1]);char ready=0;
    assert(::read(pipefd[0],&ready,1)==1&&ready=='R');::close(pipefd[0]);
    ImageRecoveryRoot recovery(root);
    assert(!recovery.open()&&exists(image));
    assert(::kill(pid,SIGKILL)==0);
    int status=0;assert(::waitpid(pid,&status,0)==pid&&WIFSIGNALED(status)&&WTERMSIG(status)==SIGKILL);
    assert(exists(image)); // no destructor ran
    assert(recovery.open()&&recovery.recovered()==1&&!exists(session)&&exists(foreign));
    recovery.close();
    assert(::mkdir(session.c_str(),0700)==0);writeFile(image);
    const auto link=session+"/immich-2.jpg";
    assert(::symlink(foreign.c_str(),link.c_str())==0);
    assert(!recovery.open()&&exists(image)&&exists(link)&&exists(foreign));
    assert(::unlink(link.c_str())==0);
    const auto unknown=session+"/unrelated.txt";writeFile(unknown);
    assert(!recovery.open()&&exists(image)&&exists(unknown));
    assert(::unlink(unknown.c_str())==0);
    const auto hard=session+"/immich-2.jpg";assert(::link(foreign.c_str(),hard.c_str())==0);
    assert(!recovery.open()&&exists(image)&&exists(hard)&&exists(foreign));
    assert(::unlink(hard.c_str())==0);
    const auto other=session+"/immich-2.webp",third=session+"/immich-3.png";
    writeFile(other);writeFile(third);
    assert(!recovery.open()&&exists(image)&&exists(other)&&exists(third));
    assert(::unlink(third.c_str())==0);
    assert(recovery.open()&&recovery.recovered()==2&&!exists(session));recovery.close();
    const auto outside=root+"/unrelated.txt";writeFile(outside);
    assert(!recovery.open()&&exists(outside));assert(::unlink(outside.c_str())==0);
    assert(::symlink(foreign.c_str(),session.c_str())==0);
    assert(!recovery.open()&&exists(session)&&exists(foreign));assert(::unlink(session.c_str())==0);
    assert(recovery.open()&&recovery.recovered()==0);recovery.close();
    assert(::unlink((root+"/owner.lock").c_str())==0&&::rmdir(root.c_str())==0);
    // Exercise the real two-lease store, including a process exit without
    // destructors. No glob or unrelated directory is ever removed.
    using immich::candidate::RecoverablePrivateImages;
    pid=::fork();assert(pid>=0);
    if(pid==0){
        RecoverablePrivateImages store(root);
        assert(store.open()&&store.recovered()==0);
        assert(store.put("immich-1","image/png","ABC",3));
        assert(store.put("immich-2","image/jpeg","XYZ",3));
        ::_exit(0);
    }
    assert(::waitpid(pid,&status,0)==pid&&WIFEXITED(status)&&WEXITSTATUS(status)==0);
    {
        RecoverablePrivateImages store(root),otherOwner(root);
        assert(store.open()&&store.recovered()==2&&!otherOwner.open());
        auto fresh=store.put("immich-1","image/png","ABC",3);
        assert(fresh&&exists(fresh->path)&&store.clear()&&!exists(fresh->path));
        assert(otherOwner.open()&&otherOwner.recovered()==0&&otherOwner.clear());
    }
    assert(::unlink((root+"/owner.lock").c_str())==0&&::rmdir(root.c_str())==0);
    assert(::unlink(foreign.c_str())==0&&::rmdir(base.c_str())==0);
    std::cout<<"PASS SIGKILL recovery, live-owner exclusion, bounded cleanup, foreign/symlink/hardlink refusal\n";
}
