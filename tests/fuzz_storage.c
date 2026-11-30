/* Stateful approved receives with real private files and injected storage faults.
   No network is opened; fuzz bytes never become filesystem paths. */
#include <stdint.h>
#include <assert.h>
#include <dirent.h>
#include <unistd.h>
#include <errno.h>
#include <string.h>
#include <stdlib.h>
#include "../core/bitskim.h"
#include "../core/platform.h"
static int mode,commits,receipt,close_fault,open_fault;
static long remaining;
static FILE *payload_file,*metadata_file;
static char destination[BS_PATH_MAX+1];
static FILE *create_file(const char *path) {
    FILE *f=bsp_create_file(path);
    if(strstr(path,".bsk-resume"))metadata_file=f;else payload_file=f;
    return f;
}
static size_t write_file(const void *p,size_t s,size_t n,FILE *f) {
    size_t allowed=n;
    if(mode==13 && f==metadata_file){errno=ENOSPC;return 0;}
    if(f==payload_file && remaining>=0 && s && n>(size_t)remaining/s)allowed=(size_t)remaining/s;
    n=fwrite(p,s,allowed,f);
    if(f==payload_file && remaining>=0)remaining-=(long)(n*s);
    if(allowed!=n || (f==payload_file && remaining==0))errno=ENOSPC;
    return n;
}
static int close_file(FILE *f) {
    int failed=f==payload_file && close_fault,rc=fclose(f);
    if(f==payload_file)payload_file=NULL;
    if(f==metadata_file)metadata_file=NULL;
    if(failed){close_fault=0;errno=ENOSPC;return EOF;}return rc;
}
static FILE *open_file(const char *path,const char *flags) {
    if(open_fault && !strcmp(flags,"rb")) {
        open_fault=0;
        if(mode==3){errno=EIO;return NULL;}
        if(mode==4){FILE *f=fopen(path,"r+b");assert(f);assert(fputc(0xff,f)!=EOF);assert(!fclose(f));}
    }
    return bsp_open_file(path,flags);
}
static int commit_file(const char *from,const char *to) {
    commits++;
    if((mode==5 || mode==6) && commits==2) {
        if(mode==6){FILE *f=fopen(destination,"wb");assert(f);fputs("competing writer",f);fclose(f);}
        errno=EIO;return -1;
    }
    if(mode==14){errno=EIO;return -1;}
    return bsp_commit(from,to);
}
static int fake_send(BSSocket s,const void *data,int n) {
    const unsigned char *p=(const unsigned char *)data;(void)s;
    if(n>=12 && p[4]==0 && p[5]==7)receipt=1;
    return n;
}
static int fake_recv(BSSocket s,void *p,int n){(void)s;(void)p;(void)n;errno=EWOULDBLOCK;return -1;}
static void no_broadcast(BSSocket s,const void *p,int n,unsigned short port){(void)s;(void)p;(void)n;(void)port;}
#define bsp_create_file create_file
#define fwrite write_file
#define fclose close_file
#define bsp_open_file open_file
#define bsp_commit commit_file
#define bsp_send fake_send
#define bsp_recv fake_recv
#define bsp_broadcast no_broadcast
#include "../core/bitskim.c"
#undef bsp_create_file
#undef fwrite
#undef fclose
#undef bsp_open_file
#undef bsp_commit
#undef bsp_send
#undef bsp_recv
#undef bsp_broadcast
static void put_file(const char *path,const void *data,size_t n) {
    FILE *f=fopen(path,"wb");assert(f);assert(fwrite(data,1,n,f)==n);assert(!fclose(f));
}
static int equals_file(const char *path,const void *data,size_t n) {
    unsigned char buffer[4096];FILE *f=fopen(path,"rb");size_t got;
    if(!f)return 0;got=fread(buffer,1,sizeof buffer,f);fclose(f);
    return got==n && !memcmp(buffer,data,n);
}
int LLVMFuzzerTestOneInput(const uint8_t *data,size_t size) {
    char root[]="/tmp/bitskim-storage-XXXXXX",original[BS_PATH_MAX+1],sentinel[BS_PATH_MAX+1],part[BS_PATH_MAX+1],meta[BS_PATH_MAX+1];
    const char old[]="original destination",untouched[]="unrelated sentinel";
    unsigned char payload[2048],end[4],header[302];size_t n,at,chunk,prefix=0;int i,accepted,success,backups=0;
    BSClient *c;DIR *dir;struct dirent *entry;
    if(size<3 || size>2050)return 0;
    mode=data[0]%16;chunk=1+data[1];n=size-2;memcpy(payload,data+2,n);
    /* Distinct corruption even when fuzzing byte 0xff. */
    if(mode==4)payload[0]=0;
    assert(mkdtemp(root));snprintf(destination,sizeof destination,"%s/receive.bin",root);
    snprintf(original,sizeof original,"%s/original.bin",root);snprintf(sentinel,sizeof sentinel,"%s/sentinel",root);
    put_file(original,old,sizeof old);put_file(sentinel,untouched,sizeof untouched);
    if(mode<10)put_file(destination,old,sizeof old);
    commits=receipt=close_fault=open_fault=0;remaining=-1;payload_file=metadata_file=NULL;
    c=(BSClient *)calloc(1,sizeof *c);assert(c);
    c->listener=c->udp=c->sock=BS_INVALID_SOCKET;for(i=0;i<LINGER_MAX;i++)c->linger[i]=BS_INVALID_SOCKET;
    c->discovery_paused=1;reset_status(c,1,"127.0.0.1");c->state=DECISION;c->status.awaiting_decision=1;
    c->status.total=(unsigned long)n;strcpy(c->status.filename,"receive.bin");memset(c->remote_id,'a',32);
    c->last_io=c->decision_start=bsp_seconds();c->conflict_policy=BS_CONFLICT_REPLACE;
    if(mode>=10) {
        c->resume_enabled=c->resume_offer=1;resume_paths(destination,part,meta);
        prefix=n/2;
        if(mode!=13){int length=resume_header(c,header);if(mode==15)header[8]='b';put_file(part,payload,prefix);put_file(meta,header,(size_t)length);}
        accepted=bs_accept_resumable(c,destination,0);
        if(accepted){c->tx_count=c->tx_sent=0;resume_tick(c,bsp_seconds());assert(c->state==WAIT_RESUME);c->tx_count=c->tx_sent=0;handle_frame(c,RESUME_READY,NULL,0);payload_file=c->file;}
        else assert(mode==13 || mode==15);
    } else {accepted=bs_accept_conflict(c,destination);assert(accepted);}
    if(accepted) {
        c->tx_count=c->tx_sent=0;
        remaining=mode==1?(long)(n/2):-1;close_fault=mode==2;open_fault=mode==3 || mode==4;
        for(at=prefix;at<n && c->state==RECEIVING;at+=chunk){size_t count=n-at<chunk?n-at:chunk;handle_frame(c,DATA,payload+at,(int)count);if((mode==7 || mode==8 || mode==11 || mode==12) && at>=n/3)break;}
        if(mode==7 || mode==12)bs_cancel(c);
        else if(mode==8 || mode==11)connection_failed(c,BS_ERR_NETWORK,"Synthetic disconnect");
        else if(c->state==RECEIVING){put32(end,c->crc^(mode==9?1:0));handle_frame(c,END,end,4);}
        if(c->state==VERIFY_DISK)tick(c);
    }
    success=c->transfer_result==BS_RESULT_COMPLETE;
    assert(success==(mode==0 || mode==10));assert(receipt==success);
    close_fault=open_fault=0;remaining=-1;bs_destroy(c);
    assert(equals_file(original,old,sizeof old));assert(equals_file(sentinel,untouched,sizeof untouched));
    if(success)assert(equals_file(destination,payload,n));
    else if(mode<10 && mode!=6)assert(equals_file(destination,old,sizeof old));
    else if(mode==6)assert(equals_file(destination,"competing writer",16));
    else assert(access(destination,F_OK));
    if(mode==11 || mode==14 || mode==15){assert(!access(part,F_OK));assert(!access(meta,F_OK));}
    if(mode==12 || mode==13){assert(access(part,F_OK));assert(access(meta,F_OK));}
    if(mode==11 || mode==14) {
        unsigned long serial;BSRetainedItem item;int phase,changed=data[2]&1;
        c=(BSClient *)calloc(1,sizeof *c);assert(c);c->listener=c->udp=c->sock=BS_INVALID_SOCKET;
        for(i=0;i<LINGER_MAX;i++)c->linger[i]=BS_INVALID_SOCKET;
        serial=bs_retained_scan(c,root);assert(serial);phase=bs_retained_phase(c);
        for(i=0;i<100 && phase==1;i++)phase=bs_retained_step(c);
        assert(phase==2 && bs_retained_count(c)==1);assert(!bs_retained_remove(c,serial+1));
        if(changed){FILE *f=fopen(part,"ab");assert(f);fputc(1,f);fclose(f);}
        assert(bs_retained_remove(c,serial));phase=bs_retained_phase(c);
        for(i=0;i<100 && phase==3;i++)phase=bs_retained_step(c);
        assert(phase==4 && bs_retained_item(c,0,&item));assert(item.removed==(changed?-1:1));
        assert((access(part,F_OK)==0)==changed);assert((access(meta,F_OK)==0)==changed);
        bs_destroy(c);
        assert(equals_file(original,old,sizeof old));assert(equals_file(sentinel,untouched,sizeof untouched));
    }
    dir=opendir(root);assert(dir);
    while((entry=readdir(dir))!=NULL){char path[BS_PATH_MAX+1];if(entry->d_name[0]=='.')continue;snprintf(path,sizeof path,"%s/%s",root,entry->d_name);
        if(!strncmp(entry->d_name,"BK",2)){assert(mode==6);assert(equals_file(path,old,sizeof old));backups++;}
        if(!strncmp(entry->d_name,"BS",2))assert(0 && "ordinary receive left a partial file");
        assert(!unlink(path));
    }
    closedir(dir);assert(backups==(mode==6));assert(!rmdir(root));return 0;
}
#ifdef BS_STORAGE_STANDALONE
int main(void){unsigned char data[1026];int m,n;for(m=0;m<16;m++)for(n=3;n<=1026;n=n==3?19:1026){memset(data,0x35,sizeof data);data[0]=(unsigned char)m;data[1]=(unsigned char)n;LLVMFuzzerTestOneInput(data,(size_t)n);if(n==1026)break;}puts("PASS approved receive storage faults: 16 modes, three payload sizes");return 0;}
#endif
