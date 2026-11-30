#ifndef BITSKIM_AMINOTIS_WIRE_H
#define BITSKIM_AMINOTIS_WIRE_H
/* Minimal AmiNotis v2 POST ABI. Protocol reference: retrocs-org/aminotis,
   docs/PROTOCOL.md and SDK at release 0.2 (f95a9e2). No SDK/runtime dependency.
   Exec messages stay linked until reply, including while the service handles
   them under Forbid. This permits atomic cancellation on timeout/shutdown. */
#ifndef BITSKIM_AMINOTIS_HOST
#include <exec/ports.h>
#endif
typedef struct {
    ULONG id,created,updated,attention,expires;
    ULONG severity,unread,presentation,badge;
    char app[32],name[48],source[32],event[48],group[32];
    char action[32],item[64],title[81],body[513];
} BSANEvent;
typedef struct {
    char app[32],source[32],name[48];
    ULONG health,count_known,unread,updated;
} BSANSource;
typedef struct {
    ULONG operation,flags,id,offset,limit,epoch,epoch_fraction,revision,value;
    BSANEvent event;
    BSANSource source;
} BSANRequest;
typedef struct {
    ULONG result,id,count,more,status[14];
    BSANEvent page[4];
} BSANResponse;
typedef struct {
    struct Message message;
    ULONG magic,version,phase;
    BSANRequest request;
    BSANResponse response;
} BSANMessage;
#define BSAN_PORT "AMINOTIS.SERVICE"
#define BSAN_MAGIC 0x414e4f54UL
#define BSAN_VERSION 2
#define BSAN_POST 2
#define BSAN_REPLIED 2
#define BSAN_QUEUE_LIMIT 24
#ifndef BITSKIM_AMINOTIS_HOST
/* The native SDK uses 32-bit ULONGs and standard Amiga (two-byte) alignment. */
typedef char BSANEventSize[(sizeof(BSANEvent)==918)?1:-1];
typedef char BSANRequestSize[(sizeof(BSANRequest)==1082)?1:-1];
typedef char BSANResponseSize[(sizeof(BSANResponse)==3744)?1:-1];
typedef char BSANMessageSize[(sizeof(BSANMessage)==4858)?1:-1];
#endif
#endif
