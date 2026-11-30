/* Optional, local-only Workbench notifications. No shell or ARexx commands. */
#include "aminotis_wire.h"
#ifndef BITSKIM_AMINOTIS_HOST
#include <exec/memory.h>
#include <proto/exec.h>
#endif
static struct MsgPort *aminotis_reply;
static BSANMessage *aminotis_pending;
static unsigned long aminotis_started,aminotis_sequence;
static void aminotis_close(void) {
    if(aminotis_pending) {
        Forbid();Remove(&aminotis_pending->message.mn_Node);Permit();
        FreeVec(aminotis_pending);aminotis_pending=NULL;
    }
    if(aminotis_reply)DeleteMsgPort(aminotis_reply);
    aminotis_reply=NULL;
}
static ULONG aminotis_signals(void) {
    return aminotis_reply?(1UL<<aminotis_reply->mp_SigBit):0;
}
static void aminotis_receive(unsigned long now) {
    struct Message *reply;
    if(!aminotis_pending)return;
    reply=GetMsg(aminotis_reply);
    if(reply) {
        /* The private reply port has exactly one outstanding owned message. */
        if(reply==&aminotis_pending->message) {
            FreeVec(aminotis_pending);aminotis_pending=NULL;
        }
    } else if(now-aminotis_started>=3)aminotis_close();
}
static void aminotis_post(const BSANEvent *event,unsigned long now) {
    struct MsgPort *service;struct Node *node;unsigned queued=0;int submitted=0;
    BSANMessage *packet;
    if(aminotis_pending)return;
    if(!aminotis_reply)aminotis_reply=CreateMsgPort();
    if(!aminotis_reply)return;
    packet=(BSANMessage *)AllocVec(sizeof *packet,MEMF_PUBLIC|MEMF_CLEAR);
    if(!packet)return;
    packet->message.mn_ReplyPort=aminotis_reply;packet->message.mn_Length=sizeof *packet;
    packet->magic=BSAN_MAGIC;packet->version=BSAN_VERSION;
    packet->request.operation=BSAN_POST;packet->request.event=*event;
    Forbid();
    service=FindPort((STRPTR)BSAN_PORT);
    if(service) {
        for(node=service->mp_MsgList.lh_Head;node->ln_Succ && queued<BSAN_QUEUE_LIMIT;node=node->ln_Succ)queued++;
        if(queued<BSAN_QUEUE_LIMIT) {
            aminotis_pending=packet;aminotis_started=now;
            PutMsg(service,&packet->message);submitted=1;
        }
    }
    Permit();
    if(!submitted)FreeVec(packet);
}
typedef struct {
    unsigned long seen,updated,sent,received,folders,failed,cancelled,declined,skipped,verified,total;
    char filename[160];int pending,collection;
} AmigaNotices;
static AmigaNotices amiga_notices;
static void aminotis_clear_results(void) {
    unsigned long seen=amiga_notices.seen;
    memset(&amiga_notices,0,sizeof amiga_notices);amiga_notices.seen=seen;
}
static void aminotis_observe(void) {
    BSHistoryItem item;AmigaNotices *n=&amiga_notices;char name[256];size_t i;
    if(!client || bs_transfer_serial(client)==n->seen || bs_transfer_result(client)==BS_RESULT_NONE || !bs_history_item(client,0,&item) || item.serial!=bs_transfer_serial(client) || item.serial==n->seen)return;
    n->seen=item.serial;
    if(!aminotis_notifications)return;
    if(item.result<BS_RESULT_COMPLETE || item.result>BS_RESULT_SKIPPED)return;
    n->pending=1;n->updated=bsp_seconds();n->total++;
    if(bs_batch_count(client)>1 || bs_queue_count(client)>1)n->collection=1;
    if(!bs_to_local(item.filename,name,sizeof name))strcpy(name,"File with a Unicode name");
    /* No source/destination paths, addresses, peer IDs or raw errors are sent. */
    for(i=0;name[i];i++)if((unsigned char)name[i]<32 || ((unsigned char)name[i]>=127 && (unsigned char)name[i]<160))name[i]=' ';
    copy(n->filename,name,sizeof n->filename);
    if(item.result==BS_RESULT_COMPLETE) {
        i=strlen(item.filename);
        if(i && item.filename[i-1]=='/')n->folders++;
        else if(item.incoming)n->received++;else n->sent++;
        if(item.verified)n->verified++;
    } else if(item.result==BS_RESULT_FAILED)n->failed++;
    else if(item.result==BS_RESULT_CANCELLED)n->cancelled++;
    else if(item.result==BS_RESULT_DECLINED)n->declined++;
    else n->skipped++;
}
static int aminotis_results_ready(unsigned long now) {
    AmigaNotices *n=&amiga_notices;
    if(!n->pending || !client || bs_status(client)->active || bs_queue_scanning(client) || now-n->updated<1)return 0;
    if(bs_queue_count(client) && !bs_queue_paused(client))return 0;
    if(!n->failed && !n->cancelled && !n->declined && bs_batch_count(client)>0 && bs_batch_index(client)+1<bs_batch_count(client) && now-n->updated<5)return 0;
    return 1;
}
static void aminotis_poll(void) {
    unsigned long now=bsp_seconds();BSANEvent event;AmigaNotices *n=&amiga_notices;
    const char *title;ULONG seconds,micros;
    if(!aminotis_notifications){aminotis_close();aminotis_clear_results();return;}
    aminotis_receive(now);
    if(aminotis_pending || !aminotis_results_ready(now))return;
    memset(&event,0,sizeof event);
    strcpy(event.app,"BitSkim");strcpy(event.name,"BitSkim");strcpy(event.source,"Transfers");
    CurrentTime(&seconds,&micros);aminotis_sequence++;
    snprintf(event.event,sizeof event.event,"%08lx-%08lx-%08lx-%08lx",(unsigned long)seconds,(unsigned long)micros,(unsigned long)FindTask(NULL),aminotis_sequence);
    if(n->failed)title="Transfer failed";
    else if(n->cancelled)title="Transfer cancelled";
    else if(n->declined)title="Transfer declined";
    else if(n->skipped==n->total)title="Transfer skipped";
    else if(bs_queue_count(client)>0 || (bs_batch_count(client)>0 && bs_batch_index(client)+1<bs_batch_count(client)))title="Transfer results";
    else if(n->total==1 && !n->collection && n->received)title="File received";
    else if(n->total==1 && !n->collection && n->sent)title="File sent";
    else title="Transfer complete";
    strcpy(event.title,title);event.severity=n->failed?2:(n->cancelled || n->declined)?1:0;
    if(n->total==1 && !n->collection)snprintf(event.body,sizeof event.body,"%.159s\n%s",n->filename,n->failed?"See BitSkim Transfer tools for the failure details.":n->cancelled?"The transfer was cancelled.":n->declined?"The recipient declined the transfer.":n->skipped?"The file was skipped.":n->verified?"Written file verified (CRC32).":"Receiver disk verification not confirmed.");
    else snprintf(event.body,sizeof event.body,"%lu sent, %lu received, %lu folders; %lu skipped; %lu failed; %lu cancelled; %lu declined.\nWritten-file verified: %lu.",n->sent,n->received,n->folders,n->skipped,n->failed,n->cancelled,n->declined,n->verified);
    aminotis_post(&event,now);aminotis_clear_results();
}
