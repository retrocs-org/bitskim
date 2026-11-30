/* BitSkim classic PowerPC proof of concept: cooperative MacTCP, data fork only.
   Native acceptance is required before offering this as a released client. */
#include <Multiverse.h>
#include <stdio.h>
#include <string.h>
#include <stddef.h>
#include "wire.h"
#ifndef BS_CLASSIC_VERSION
#define BS_CLASSIC_VERSION "0.3"
#endif
typedef char CheckTCPResultOffset[(offsetof(TCPiopb,ioResult)==16)?1:-1];
typedef char CheckTCPParamsOffset[(offsetof(TCPiopb,csParam)==32)?1:-1];
typedef char CheckTCPSize[(sizeof(TCPiopb)==102)?1:-1];
static DialogPtr dialog;
static int active,cancelled,quitting;
static short driver;
static StreamPtr stream;
/* Driver-owned buffers/PBs remain static until every request has completed. */
static TCPiopb operation;
static unsigned char receiveRing[8192],networkBuffer[CLASSIC_CHUNK];
static wdsEntry writes[2];
static unsigned char payload[CLASSIC_CHUNK];
static unsigned long tempCounter;
static void pascal_text(const char *s,unsigned char *out){size_t n=strlen(s);if(n>255)n=255;out[0]=(unsigned char)n;memcpy(out+1,s,n);}
static void status(const char *s){short kind;Handle item;Rect rect;Str255 text;pascal_text(s,text);GetDialogItem(dialog,6,&kind,&item,&rect);SetDialogItemText(item,text);}
static void events(void){EventRecord event;DialogPtr selected;short item;
 if(!WaitNextEvent(everyEvent,&event,1,NULL))return;
 if(event.what==keyDown && ((event.message&charCodeMask)==27 || ((event.modifiers&cmdKey)&&(event.message&charCodeMask)=='.')))cancelled=1;
 if(IsDialogEvent(&event)&&DialogSelect(&event,&selected,&item)){if(item==3){quitting=1;cancelled=1;}else if(item==5)cancelled=1;}
}
static void setup_pb(TCPiopb *p,short code){memset(p,0,sizeof *p);p->ioCRefNum=driver;p->csCode=code;p->tcpStream=stream;}
static int wait_operation(void){unsigned long start=TickCount();
 while(operation.ioResult==inProgress){events();if(cancelled||TickCount()-start>120UL*60UL){TCPiopb abort;setup_pb(&abort,TCPAbort);PBControlSync((ParmBlkPtr)&abort);{return 0;}}}
 return operation.ioResult==noErr;
}
static void close_stream(void){TCPiopb p;unsigned long start;if(!stream)return;
 setup_pb(&p,TCPAbort);PBControlSync((ParmBlkPtr)&p);start=TickCount();
 while(operation.ioResult==inProgress&&TickCount()-start<120){events();}
 if(operation.ioResult!=inProgress){setup_pb(&p,TCPRelease);if(PBControlSync((ParmBlkPtr)&p)==noErr)stream=NULL;}
}
static int connect_stream(unsigned long host,int receiving){TCPiopb create;
 close_stream();if(stream){status("Previous driver request has not completed. Quit and check the TCP/IP stack.");{return 0;}}
 setup_pb(&create,TCPCreate);create.csParam.create.rcvBuff=(Ptr)receiveRing;create.csParam.create.rcvBuffLen=sizeof receiveRing;
 if(PBControlSync((ParmBlkPtr)&create)!=noErr){return 0;}stream=create.tcpStream;
 setup_pb(&operation,receiving?TCPPassiveOpen:TCPActiveOpen);operation.csParam.open.remoteHost=host;operation.csParam.open.remotePort=receiving?0:46440;operation.csParam.open.localPort=receiving?46440:0;
 operation.csParam.open.ulpTimeoutValue=30;operation.csParam.open.ulpTimeoutAction=1;operation.csParam.open.validityFlags=timeoutValue|timeoutAction;operation.csParam.open.commandTimeoutValue=120;
 operation.ioResult=inProgress;if(PBControlAsync((ParmBlkPtr)&operation)<0){return 0;}return wait_operation();
}
static int net_write(const void *data,unsigned count){if(operation.ioResult==inProgress||count>sizeof networkBuffer){return 0;}memcpy(networkBuffer,data,count);setup_pb(&operation,TCPSend);writes[0].length=(uint16_t)count;writes[0].ptr=(Ptr)networkBuffer;writes[1].length=0;writes[1].ptr=NULL;operation.csParam.send.wdsPtr=(Ptr)writes;operation.csParam.send.pushFlag=1;operation.csParam.send.ulpTimeoutValue=30;operation.csParam.send.ulpTimeoutAction=1;operation.csParam.send.validityFlags=timeoutValue|timeoutAction;operation.ioResult=inProgress;return PBControlAsync((ParmBlkPtr)&operation)>=0&&wait_operation();}
static int net_read(void *out,unsigned long count){if(operation.ioResult==inProgress){return 0;}unsigned char *to=(unsigned char *)out;while(count){unsigned short got,want=(unsigned short)(count>sizeof networkBuffer?sizeof networkBuffer:count);setup_pb(&operation,TCPRcv);operation.csParam.receive.rcvBuff=(Ptr)networkBuffer;operation.csParam.receive.rcvBuffLen=want;operation.csParam.receive.commandTimeoutValue=120;operation.ioResult=inProgress;if(PBControlAsync((ParmBlkPtr)&operation)<0||!wait_operation()){return 0;}got=operation.csParam.receive.rcvBuffLen;if(!got||got>want){return 0;}memcpy(to,networkBuffer,got);to+=got;count-=got;}return 1;}
static int send_frame(int kind,const void *data,unsigned count){unsigned char header[12];memset(header,0,sizeof header);memcpy(header,"BSK1",4);header[5]=(unsigned char)kind;classic_put32(header+8,count);return net_write(header,sizeof header)&&(!count||net_write(data,count));}
static int read_frame(int *kind,unsigned long *count){unsigned char header[12];return net_read(header,sizeof header)&&classic_header(header,kind,count)&&(!*count||net_read(payload,*count));}
static int greeting(void){unsigned char hello[80];unsigned long value=TickCount(),count;int i,kind;const char *name="Classic Mac",*platform="Mac OS 8/9";
 memset(hello,0,sizeof hello);for(i=0;i<16;i++){value=value*1664525UL+1013904223UL;hello[i]=(unsigned char)(value>>24);}hello[16]=46440>>8;hello[17]=46440&255;hello[18]=(unsigned char)strlen(name);hello[19]=(unsigned char)strlen(platform);memcpy(hello+20,name,strlen(name));memcpy(hello+20+strlen(name),platform,strlen(platform));
 if(!send_frame(1,hello,20+strlen(name)+strlen(platform))||!read_frame(&kind,&count)){return 0;}
 return kind==1&&count>=20&&payload[18]<=63&&payload[19]<=31&&count>=20UL+payload[18]+payload[19];
}
static int address(unsigned long *out){short type;Handle item;Rect rect;Str255 text;char input[256],*p,*start;unsigned long host=0,value;int part;
 GetDialogItem(dialog,4,&type,&item,&rect);GetDialogItemText(item,text);memcpy(input,text+1,text[0]);input[text[0]]=0;p=input;
 for(part=0;part<4;part++){start=p;value=0;while(*p>='0'&&*p<='9'){value=value*10+(*p++-'0');if(p-start>3||value>255){return 0;}}if(p==start||(p-start>1&&*start=='0')||(part==0&&value>=224)){return 0;}host=(host<<8)|value;if(part<3){if(*p++!='.'){return 0;}}else if(*p){return 0;}}
 if(!host||host==0xffffffffUL){return 0;}*out=host;return 1;
}
static int catalog(const FSSpec *spec,CInfoPBRec *pb){memset(pb,0,sizeof *pb);pb->hFileInfo.ioNamePtr=(StringPtr)spec->name;pb->hFileInfo.ioVRefNum=spec->vRefNum;pb->hFileInfo.ioDirID=spec->parID;pb->hFileInfo.ioFDirIndex=0;return PBGetCatInfoSync(pb)==noErr;}
typedef struct {FSSpec temporary,destination;short ref;unsigned long fileID;int owned,committed;} ReceiveFile;
static int same_temporary(ReceiveFile *f){CInfoPBRec pb;return f->owned&&catalog(&f->temporary,&pb)&&(unsigned long)pb.hFileInfo.ioDirID==f->fileID&&!(pb.hFileInfo.ioFlAttrib&16)&&!(pb.hFileInfo.ioFlFndrInfo.fdFlags&0x8000);}
static void discard(ReceiveFile *f){if(f->ref){FSClose(f->ref);f->ref=0;}if(!f->committed&&same_temporary(f))FSpDelete(&f->temporary);f->owned=0;}
static int create_receive(ReceiveFile *f,const char *name){StandardFileReply reply;Str255 prompt,suggested;FInfo info;int i;OSErr result;CInfoPBRec pb;char temporary[32];
 memset(f,0,sizeof *f);pascal_text("Receive data fork (choose an unused name)",prompt);pascal_text(name,suggested);StandardPutFile(prompt,suggested,&reply);if(!reply.sfGood||cancelled){return 0;}
 if(reply.sfReplacing || FSpGetFInfo(&reply.sfFile,&info)!=fnfErr){status("Destination exists or cannot be checked. Existing files were kept.");{return 0;}}f->destination=reply.sfFile;
 for(i=0;i<1000;i++){f->temporary=f->destination;sprintf(temporary,"BSK%08lX.TMP",++tempCounter);pascal_text(temporary,f->temporary.name);result=FSpCreate(&f->temporary,'BTSK','BINA',smSystemScript);if(result==dupFNErr)continue;if(result!=noErr){return 0;}f->owned=1;break;}
 if(!f->owned||!catalog(&f->temporary,&pb)){return 0;}f->fileID=(unsigned long)pb.hFileInfo.ioDirID;
 if(FSpOpenDF(&f->temporary,fsRdWrPerm,&f->ref)!=noErr){discard(f);{return 0;}}return 1;
}
static int commit_receive(ReceiveFile *f,unsigned long size,unsigned long expected){unsigned long crc=0,left=size;long length,got;unsigned char bytes[CLASSIC_CHUNK];
 if(GetEOF(f->ref,&length)!=noErr||length<0||(unsigned long)length!=size||SetFPos(f->ref,fsFromStart,0)!=noErr){return 0;}
 status("Verifying the written data fork...");
 while(left){got=(long)(left>sizeof bytes?sizeof bytes:left);if(FSRead(f->ref,&got,bytes)!=noErr||got<=0){return 0;}crc=classic_crc(crc,bytes,(size_t)got);left-=(unsigned long)got;events();if(cancelled){return 0;}}
 if(crc!=expected||FSClose(f->ref)!=noErr){return 0;}f->ref=0;
 if(FlushVol(NULL,f->temporary.vRefNum)!=noErr||!same_temporary(f)){return 0;}
 if(FSpRename(&f->temporary,f->destination.name)!=noErr){return 0;}f->committed=1;
 return FlushVol(NULL,f->destination.vRefNum)==noErr;
}
static void send_file(void){StandardFileReply reply;CInfoPBRec info;short file=0;long total,got;unsigned long host,left,crc=0,count;int kind;char name[32],progress[120];unsigned char offer[42],bytes[CLASSIC_CHUNK],end[4];
 if(!address(&host)){status("Enter four decimal IPv4 octets for the receiver. Port: 46440.");return;}
 StandardGetFile(NULL,-1,NULL,&reply);if(!reply.sfGood)return;
 if(reply.sfIsFolder||reply.sfFile.name[0]>31||!catalog(&reply.sfFile,&info)||(info.hFileInfo.ioFlAttrib&16)||(info.hFileInfo.ioFlFndrInfo.fdFlags&0x8000)){status("Choose a regular file; folders and aliases are not sent.");return;}
 memcpy(name,reply.sfFile.name+1,reply.sfFile.name[0]);name[reply.sfFile.name[0]]=0;
 if(!classic_name(name)){status("This prototype sends ASCII filenames up to 31 bytes. Use an encoded archive if needed.");return;}
 if(info.hFileInfo.ioFlRLgLen){status("Resource fork present: encode the file as MacBinary or an archive before sending.");return;}
 if(FSpOpenDF(&reply.sfFile,fsRdPerm,&file)!=noErr||GetEOF(file,&total)!=noErr||total<0){goto failed;}
 status("Connecting (plaintext)...");if(!connect_stream(host,0)||!greeting()){goto failed;}
 memset(offer,0,sizeof offer);classic_put32(offer+4,(unsigned long)total);offer[9]=(unsigned char)strlen(name);memcpy(offer+10,name,strlen(name));if(!send_frame(2,offer,10+strlen(name))){goto failed;}
 status("Waiting for receiver approval...");if(!read_frame(&kind,&count)||kind!=3||count){goto failed;}
 left=(unsigned long)total;while(left){got=(long)(left>sizeof bytes?sizeof bytes:left);if(FSRead(file,&got,bytes)!=noErr||got<=0||!send_frame(5,bytes,(unsigned)got)){goto failed;}crc=classic_crc(crc,bytes,(size_t)got);left-=got;sprintf(progress,"Sent %lu / %lu bytes (awaiting final receipt)",(unsigned long)total-left,(unsigned long)total);status(progress);events();if(cancelled){goto failed;}}
 if(GetEOF(file,&got)!=noErr||got!=total){goto failed;}classic_put32(end,crc);
 if(!send_frame(6,end,4)||!read_frame(&kind,&count)||kind!=7||count){goto failed;}
 FSClose(file);status("Delivered: completion acknowledgement received. Receiver readback is unconfirmed.");return;
failed:if(file)FSClose(file);if(stream&&!cancelled)send_frame(9,"Classic Mac send stopped",24);status(cancelled?"Transfer cancelled.":"Transfer stopped: check the peer, file, approval and network. No success receipt received.");
}
static void receive_file(void){int kind;unsigned long count,total,remaining,crc=0,expected;char name[32],progress[120];ReceiveFile file;memset(&file,0,sizeof file);
 status("Listening on TCP 46440. Cancel stops listening; no discovery in this prototype.");
 if(!connect_stream(0,1)||!greeting()||!read_frame(&kind,&count)||kind!=2||!classic_offer(payload,count,name,&total)){goto failed;}
 status("Incoming file: choose an unused destination to approve. Only the data fork is transferred.");
 if(!create_receive(&file,name)){send_frame(4,NULL,0);discard(&file);return;}
 if(!send_frame(3,NULL,0)){goto failed;}remaining=total;
 for(;;){long written;if(!read_frame(&kind,&count)){goto failed;}if(kind==6){if(count!=4||remaining){goto failed;}expected=classic_get32(payload);if(crc!=expected||!commit_receive(&file,total,expected)){goto failed;}break;}
  if(kind!=5||!count||count>remaining){goto failed;}written=(long)count;if(FSWrite(file.ref,&written,payload)!=noErr||(unsigned long)written!=count){goto failed;}crc=classic_crc(crc,payload,(size_t)count);remaining-=count;sprintf(progress,"Received %lu / %lu bytes; not committed yet",total-remaining,total);status(progress);events();if(cancelled){goto failed;}
 }
 if(!send_frame(7,NULL,0)){status("Written data fork verified and committed; sender receipt could not be delivered.");return;}
 status("Received and committed. Written data fork verified (CRC32). No resource fork or Finder metadata.");return;
failed:discard(&file);if(stream&&!cancelled)send_frame(9,"Classic Mac receive stopped",27);status(file.committed?"File committed, but the final flush/receipt was not confirmed.":cancelled?"Transfer cancelled; temporary cleanup attempted only for the owned file.":"Receive failed: network, name, disk or integrity error. Existing destinations were preserved.");
}
int main(void){EventRecord event;DialogPtr selected;short item;unsigned char driverName[]={4,'.','I','P','P'};
 InitGraf(&qd.thePort);InitFonts();InitWindows();InitMenus();TEInit();InitDialogs(NULL);InitCursor();dialog=GetNewDialog(128,NULL,(WindowPtr)-1);if(!dialog)return 1;
 status("BitSkim " BS_CLASSIC_VERSION " prototype. Plaintext, one ASCII data-fork file at a time. Native validation pending.");
 if(OpenDriver(driverName,&driver)!=noErr){status("MacTCP-compatible TCP/IP driver unavailable. Enable TCP/IP before running this prototype.");driver=0;}
 while(!quitting){if(!WaitNextEvent(everyEvent,&event,1,NULL))continue;if(IsDialogEvent(&event)&&DialogSelect(&event,&selected,&item)){if(item==3)quitting=1;else if((item==1||item==2)&&!active&&driver){cancelled=0;active=1;if(item==1)send_file();else receive_file();close_stream();active=0;}}}
 close_stream();if(driver)CloseDriver(driver);DisposeDialog(dialog);{return 0;}
}
