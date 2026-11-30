/* Isolated native broadcast-discovery acceptance. No user files or profiles. */
#include "bitskim.h"
#include "platform.h"
#include <stdio.h>
#include <string.h>
#include <ctype.h>
static BSClient *client;
static char report[64];
static int failures;
static void result(const char *name,int okay){FILE *file=fopen(report,"a");if(file){fprintf(file,"%s %s\n",okay?"PASS":"FAIL",name);fclose(file);}if(!okay)failures++;}
static void pump(void){MSG msg;bs_tick(client);while(PeekMessage(&msg,0,0,0,PM_REMOVE)){TranslateMessage(&msg);DispatchMessage(&msg);}Yield();}
static int wait_idle(void){unsigned long start=GetTickCount();while(bs_status(client)->active&&GetTickCount()-start<30000UL)pump();return !bs_status(client)->active;}
int PASCAL WinMain(HINSTANCE instance,HINSTANCE previous,LPSTR command,int show){
 BSConfig config;BSPeer peer;unsigned long start,probe;int i,found=0,accepted=0;FILE *file;char root[24],source[64],destination[64],bytes[80];size_t count;
 const char outgoing[]="BitSkim Win16 bridged discovery fixture\n",incoming[]="BitSkim host to bridged Win16 fixture\n";
 (void)instance;(void)previous;(void)show;
 if(strlen(command)!=8||command[0]!='Q')return 2;for(i=1;i<8;i++)if(!isxdigit((unsigned char)command[i]))return 2;
 sprintf(root,"D:\\%s",command);sprintf(report,"%s\\RESULT.TXT",root);sprintf(source,"%s\\LANQA.TXT",root);sprintf(destination,"%s\\LANBACK.TXT",root);
 if(bsp_path_kind(root)!=2||bsp_path_kind(report)!=0||bsp_path_kind(source)!=0||bsp_path_kind(destination)!=0)return 2;
 if(!bs_platform_init()){result("WINSOCK_STARTUP",0);return 1;}
 memset(&config,0,sizeof config);strcpy(config.name,"Win311 bridge QA");strcpy(config.platform,"Win16 QA");strcpy(config.id,"74747474747474747474747474747474");config.port=46440;config.visible=config.receiving=1;client=bs_create(&config,NULL,NULL);
 result("WINSOCK_CORE_STARTUP",client!=NULL);if(!client){bs_platform_cleanup();return 1;}
 start=probe=GetTickCount();
 while(!found&&GetTickCount()-start<60000UL){
  pump();if(GetTickCount()-probe>=2000UL){bs_refresh(client);probe=GetTickCount();}
  for(i=0;i<bs_peer_count(client);i++){const BSPeer *p=bs_peer(client,i);if(!strcmp(p->id,"73737373737373737373737373737373")){peer=*p;found=1;break;}}
  if(bs_status(client)->awaiting_decision)bs_decline(client);
 }
 result("HOST_FOUND_BY_LAN_DISCOVERY",found);if(!found)goto finished;
 file=bsp_create_file(source);if(!file){result("CREATE_PRIVATE_FIXTURE",0);goto finished;}count=fwrite(outgoing,1,sizeof outgoing-1,file);if(fclose(file)||count!=sizeof outgoing-1){result("WRITE_PRIVATE_FIXTURE",0);goto finished;}
 result("SEND_USING_DISCOVERED_ENDPOINT",bs_send_peer_address(client,peer.id,peer.address,peer.port,source)&&wait_idle()&&bs_transfer_result(client)==BS_RESULT_COMPLETE);
 bs_refresh(client);result("READY_FOR_BOUNDED_REPLY",1);start=probe=GetTickCount();
 while(GetTickCount()-start<45000UL){
  const BSStatus *s;pump();s=bs_status(client);
  if(GetTickCount()-probe>=2000UL){bs_refresh(client);probe=GetTickCount();}
  if(s->awaiting_decision){
   if(accepted||strcmp(s->peer_address,peer.address)||strcmp(s->filename,"LANBACK.TXT")||s->total!=sizeof incoming-1){bs_decline(client);continue;}
   accepted=bs_accept(client,destination);if(!accepted){result("ACCEPT_BOUNDED_REPLY",0);bs_decline(client);break;}
  }
  if(accepted&&!s->active)break;
 }
 result("RECEIVE_VIA_BRIDGED_LAN",accepted&&!bs_status(client)->active&&bs_transfer_result(client)==BS_RESULT_COMPLETE);
 file=bsp_open_file(destination,"rb");count=0;if(file){count=fread(bytes,1,sizeof bytes,file);fclose(file);}result("RECEIVED_DISK_BYTES_MATCH",count==sizeof incoming-1&&!memcmp(bytes,incoming,sizeof incoming-1));
finished:
 bs_destroy(client);bs_platform_cleanup();result("CLEAN_ENGINE_SHUTDOWN",1);result("BRIDGED_DISCOVERY_ACCEPTANCE",failures==0);
 ExitWindows(0,0);return failures?1:0;
}
