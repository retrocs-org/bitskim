"""Exercise the production AmiNotis adapter with Exec queue/service doubles."""
from pathlib import Path
import subprocess
import tempfile
import unittest

ROOT=Path(__file__).resolve().parents[1]
class AmiNotis(unittest.TestCase):
    def test_result_grouping_privacy_and_nonblocking_message_ownership(self):
        source=r'''
#include <assert.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include "bitskim.h"
typedef uint32_t ULONG;
typedef char *STRPTR;
struct Node {struct Node *ln_Succ,*ln_Pred;};
struct List {struct Node *lh_Head,*lh_Tail,*lh_TailPred;};
struct MsgPort {struct List mp_MsgList;unsigned mp_SigBit;};
struct Message {struct Node mn_Node;struct MsgPort *mn_ReplyPort;unsigned short mn_Length;};
#define BITSKIM_AMINOTIS_HOST
#define MEMF_PUBLIC 1
#define MEMF_CLEAR 2
static void new_list(struct List *l){l->lh_Head=(struct Node *)&l->lh_Tail;l->lh_Tail=NULL;l->lh_TailPred=(struct Node *)&l->lh_Head;}
static void append(struct List *l,struct Node *n){n->ln_Succ=(struct Node *)&l->lh_Tail;n->ln_Pred=l->lh_TailPred;l->lh_TailPred->ln_Succ=n;l->lh_TailPred=n;}
static void Remove(struct Node *n){assert(n->ln_Pred && n->ln_Succ);n->ln_Pred->ln_Succ=n->ln_Succ;n->ln_Succ->ln_Pred=n->ln_Pred;n->ln_Pred=n->ln_Succ=NULL;}
static int ports,allocations,posts,available=1,respond=1,allocation_failure,port_failure;
static struct MsgPort service;
static void Forbid(void){}
static void Permit(void){}
static struct MsgPort *CreateMsgPort(void){struct MsgPort *p;if(port_failure)return NULL;p=calloc(1,sizeof *p);assert(p);new_list(&p->mp_MsgList);p->mp_SigBit=2;ports++;return p;}
static void DeleteMsgPort(struct MsgPort *p){assert(!p->mp_MsgList.lh_Head->ln_Succ);ports--;free(p);}
static void *AllocVec(size_t n,int flags){void *p;(void)flags;if(allocation_failure)return NULL;p=calloc(1,n);assert(p);allocations++;return p;}
static void FreeVec(void *p){assert(p && allocations>0);allocations--;free(p);}
static struct MsgPort *FindPort(STRPTR name){assert(!strcmp(name,"AMINOTIS.SERVICE"));return available?&service:NULL;}
static struct Message *GetMsg(struct MsgPort *port){struct Node *n=port->mp_MsgList.lh_Head;if(!n->ln_Succ)return NULL;Remove(n);return (struct Message *)n;}
static void PutMsg(struct MsgPort *,struct Message *);
static void *FindTask(void *ignored){(void)ignored;return (void *)0x1234;}
static void CurrentTime(ULONG *s,ULONG *m){*s=100;*m=200;}
static BSClient *client=(BSClient *)1;
static int aminotis_notifications=1,queued,paused,scanning,batch,batch_index,has_history;
static unsigned long now;
static BSHistoryItem history;
static BSStatus status;
unsigned long bsp_seconds(void){return now;}
int bs_history_item(const BSClient *c,int i,BSHistoryItem *h){assert(c==client && i==0);*h=history;return has_history;}
BSResult bs_transfer_result(const BSClient *c){assert(c==client);return (BSResult)history.result;}
unsigned long bs_transfer_serial(const BSClient *c){assert(c==client);return history.serial;}
const BSStatus *bs_status(const BSClient *c){assert(c==client);return &status;}
int bs_queue_scanning(const BSClient *c){assert(c==client);return scanning;}
int bs_queue_count(const BSClient *c){assert(c==client);return queued;}
int bs_queue_paused(const BSClient *c){assert(c==client);return paused;}
int bs_batch_count(const BSClient *c){assert(c==client);return batch;}
int bs_batch_index(const BSClient *c){assert(c==client);return batch_index;}
int bs_to_local(const char *in,char *out,size_t size){if((unsigned char)in[0]>127)return 0;snprintf(out,size,"%s",in);return 1;}
static void copy(char *out,const char *in,size_t size){snprintf(out,size,"%s",in);}
#pragma pack(push,2)
#include "aminotis_client.h"
#pragma pack(pop)
static BSANEvent posted;
static void PutMsg(struct MsgPort *port,struct Message *m){
 BSANMessage *packet=(BSANMessage *)m;assert(port==&service);posts++;
 assert(packet->magic==BSAN_MAGIC && packet->version==2 && packet->request.operation==2 && packet->request.flags==0);
 assert(m->mn_Length==sizeof *packet);posted=packet->request.event;append(&service.mp_MsgList,&m->mn_Node);
 if(respond){Remove(&m->mn_Node);packet->phase=BSAN_REPLIED;append(&m->mn_ReplyPort->mp_MsgList,&m->mn_Node);}
}
static void reset(void){aminotis_close();assert(allocations==0 && ports==0);memset(&amiga_notices,0,sizeof amiga_notices);memset(&history,0,sizeof history);memset(&status,0,sizeof status);new_list(&service.mp_MsgList);has_history=1;queued=paused=scanning=batch=batch_index=0;now=10;posts=0;respond=available=aminotis_notifications=1;allocation_failure=port_failure=0;}
static void result(int outcome,int incoming,int verified){history.serial++;history.result=outcome;history.incoming=incoming;history.verified=verified;strcpy(history.filename,"fixture.bin");strcpy(history.path,"Work:Private/secret-file");strcpy(history.message,"secret error path");strcpy(history.peer,"private hostname");aminotis_observe();}
static void ready(void){now+=2;aminotis_poll();}
int main(void){struct Node fake[24];int i;
 reset();result(BS_RESULT_COMPLETE,1,1);aminotis_poll();assert(posts==0);ready();assert(posts==1 && aminotis_pending && allocations==1);assert(aminotis_signals()==4);
 assert(!strcmp(posted.title,"File received") && strstr(posted.body,"Written file verified (CRC32)"));assert(!strstr(posted.body,"Private") && !strstr(posted.body,"hostname") && !strstr(posted.body,"error"));
 aminotis_poll();assert(!aminotis_pending && allocations==0);aminotis_observe();ready();assert(posts==1);
 reset();status.active=1;queued=3;result(BS_RESULT_COMPLETE,0,1);ready();assert(posts==0);result(BS_RESULT_COMPLETE,0,1);queued=0;status.active=0;result(BS_RESULT_COMPLETE,0,1);ready();assert(posts==1 && strstr(posted.body,"3 sent") && strstr(posted.body,"verified: 3"));
 reset();batch=3;batch_index=0;result(BS_RESULT_COMPLETE,1,1);ready();assert(posts==0);batch_index=1;result(BS_RESULT_FAILED,1,0);ready();assert(posts==1 && posted.severity==2 && strstr(posted.body,"1 failed"));
 reset();batch=3;batch_index=0;result(BS_RESULT_COMPLETE,1,1);ready();assert(posts==0);now+=4;aminotis_poll();assert(posts==1 && !strcmp(posted.title,"Transfer results") && strstr(posted.body,"1 received"));
 reset();queued=2;paused=1;result(BS_RESULT_FAILED,0,0);ready();assert(posts==1 && !strcmp(posted.title,"Transfer failed"));
 reset();result(BS_RESULT_COMPLETE,0,0);ready();assert(strstr(posted.body,"verification not confirmed") && !strstr(posted.body,"verified (CRC32)"));
 for(i=BS_RESULT_FAILED;i<=BS_RESULT_SKIPPED;i++){reset();result(i,0,0);ready();assert(posts==1);assert(posted.severity==(i==BS_RESULT_FAILED?2:(i==BS_RESULT_CANCELLED || i==BS_RESULT_DECLINED)?1:0));}
 reset();result(BS_RESULT_COMPLETE,1,1);aminotis_notifications=0;ready();assert(posts==0 && !amiga_notices.pending);aminotis_notifications=1;aminotis_observe();ready();assert(posts==0);
 reset();result(BS_RESULT_COMPLETE,1,1);strcpy(history.filename,"bad\nname\x81.bin");history.serial++;aminotis_observe();ready();assert(!strchr(posted.body,0x81) && !strstr(posted.body,"bad\nname"));
 reset();available=0;result(BS_RESULT_COMPLETE,1,1);ready();assert(posts==0 && allocations==0 && !aminotis_pending);available=1;ready();assert(posts==0);
 reset();result(BS_RESULT_COMPLETE,1,1);ready();aminotis_pending->version=99;aminotis_pending->response.result=5;aminotis_poll();assert(!aminotis_pending && allocations==0 && history.result==BS_RESULT_COMPLETE);
 reset();respond=0;result(BS_RESULT_COMPLETE,1,1);ready();assert(aminotis_pending && allocations==1);now+=3;aminotis_poll();assert(!aminotis_pending && allocations==0 && ports==0 && !service.mp_MsgList.lh_Head->ln_Succ);
 reset();respond=0;result(BS_RESULT_COMPLETE,1,1);ready();aminotis_close();assert(!allocations && !ports && !aminotis_signals());
 reset();for(i=0;i<24;i++)append(&service.mp_MsgList,&fake[i]);result(BS_RESULT_COMPLETE,1,1);ready();assert(posts==0 && allocations==0);for(i=0;i<24;i++)Remove(&fake[i]);
 reset();allocation_failure=1;result(BS_RESULT_COMPLETE,1,1);ready();assert(posts==0 && !allocations);allocation_failure=0;
 reset();port_failure=1;result(BS_RESULT_COMPLETE,1,1);ready();assert(posts==0 && !ports);port_failure=0;
 reset();has_history=0;aminotis_observe();ready();assert(posts==0);
 aminotis_close();assert(!allocations && !ports);puts("PASS AmiNotis grouping, privacy, absent/busy service, timeout and shutdown ownership");return 0;
}
'''
        with tempfile.TemporaryDirectory() as temporary:
            folder=Path(temporary);(folder/'notice.c').write_text(source)
            subprocess.run(['cc','-std=c99','-Wall','-Wextra','-Werror','-I'+str(ROOT/'core'),'-I'+str(ROOT/'clients/amiga'),str(folder/'notice.c'),'-o',str(folder/'notice')],check=True)
            subprocess.run([str(folder/'notice')],check=True)
