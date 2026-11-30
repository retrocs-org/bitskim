/* Native Win16 core/platform acceptance, separate from the shipping UI.
   Only D:\Qxxxxxxx and a marked, disposable A: FAT image may be written. */
#include "bitskim.h"
#include "platform.h"
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <ctype.h>
static BSClient *client;
static char root[24],report[48];
static int failures;
static unsigned char block[4096];
static void log_result(const char *name,int okay){FILE *f=fopen(report,"a");if(f){fprintf(f,"%s %s\n",okay?"PASS":"FAIL",name);fclose(f);}if(!okay)failures++;}
static void pump(void){MSG msg;bs_tick(client);while(PeekMessage(&msg,0,0,0,PM_REMOVE)){TranslateMessage(&msg);DispatchMessage(&msg);}Yield();}
static int marked_disk(void){FILE *f=fopen("A:\\BITSKIM.QA","rb");char mark[32];size_t n;if(!f)return 0;n=fread(mark,1,sizeof mark,f);fclose(f);return n==strlen("BitSkim private FAT fixture")&&!memcmp(mark,"BitSkim private FAT fixture",n)&&bsp_path_kind("A:\\FILLER.DAT")==0;}
static int fill_disk(unsigned long leave){FILE *f;unsigned long hi,lo,unit,left,start;int okay=0;
 if(!marked_disk()||!bsp_disk_free("A:\\",&hi,&lo,&unit)||hi||lo<=leave)return 0;
 left=lo-leave;left-=left%unit;f=bsp_create_file("A:\\FILLER.DAT");if(!f)return 0;start=GetTickCount();
 while(left&&GetTickCount()-start<20000UL){size_t amount=(size_t)(left>sizeof block?sizeof block:left),written=fwrite(block,1,amount,f);left-=written;if(written!=amount)break;Yield();}
 okay=!left; if(fclose(f))okay=leave==0;
 return okay&&bsp_disk_free("A:\\",&hi,&lo,&unit)&&!hi&&lo<=leave+unit;
}
static void filename_checks(void){const char *bad[]={"TOOLONG99.TXT","12345678.ABCD","CON.TXT","NUL","..\\LEAK.TXT","caf\351.TXT"};char path[128];FILE *f;int i,okay=1;
 for(i=0;i<6;i++){sprintf(path,"%s\\%s",root,bad[i]);f=bsp_create_file(path);if(f){okay=0;fclose(f);remove(path);}}
 sprintf(path,"%s\\ABCDEFGH.XYZ",root);f=bsp_create_file(path);if(!f)okay=0;else{fclose(f);remove(path);}log_result("DOS_8_3_BOUNDARIES_RESERVED_AND_UNICODE",okay);
}
int PASCAL WinMain(HINSTANCE instance,HINSTANCE previous,LPSTR command,int show){BSConfig config;unsigned long start;int stage=0,accepted=0,cancelled=0,i;char destination[64],line[64];const char *names[]={"ABCDEFGH.XYZ","CANCEL.DAT","DISKPRE.DAT","DISKFULL.DAT","AGAIN.TXT"};const BSStatus *s;(void)instance;(void)previous;(void)show;
 if(strlen(command)!=8||command[0]!='Q')return 2;for(i=1;i<8;i++)if(!isxdigit((unsigned char)command[i]))return 2;
 sprintf(root,"D:\\%s",command);sprintf(report,"%s\\RESULT.TXT",root);if(bsp_path_kind(root)!=2||bsp_path_kind(report)!=0||!marked_disk())return 2;
 if(!bs_platform_init()){log_result("WINSOCK_STARTUP",0);return 1;}memset(&config,0,sizeof config);strcpy(config.name,"Win311 isolated native QA");strcpy(config.platform,"Win16 QA");strcpy(config.id,"74747474747474747474747474747474");config.port=46440;config.visible=config.receiving=1;client=bs_create(&config,NULL,NULL);
 log_result("WINSOCK_CORE_STARTUP",client!=NULL);if(!client){bs_platform_cleanup();return 1;}filename_checks();start=GetTickCount();
 while(!bs_peer_count(client)&&GetTickCount()-start<30000UL)pump();
 log_result("DIRECTED_UDP_DISCOVERY_CATALOGUE",bs_peer_count(client)==1&&!strcmp(bs_peer(client,0)->id,"73737373737373737373737373737373"));
 start=GetTickCount();
 while(stage<5&&GetTickCount()-start<180000UL){
  pump();s=bs_status(client);
  if(s->awaiting_decision&&!accepted){
   if(strcmp(s->filename,names[stage])||s->total!=(stage==4?0:65536UL)){log_result("EXPECTED_BOUNDED_FIXTURE",0);bs_decline(client);break;}
   sprintf(destination,stage>=2&&stage<=3?"A:\\%s":"%s\\%s",stage>=2&&stage<=3?names[stage]:root,names[stage]);
   if(stage==2){BSStorage space;int filled=fill_disk(32768UL);log_result("LOW_DISK_PRECHECK",filled&&bs_destination_space_info(client,destination,0,&space)&&space.known&&!space.enough&&!bs_accept(client,destination)&&bsp_path_kind(destination)==0);bs_decline(client);accepted=2;remove("A:\\FILLER.DAT");}
   else {accepted=bs_accept(client,destination);if(!accepted){log_result("ACCEPT_EXPECTED_FIXTURE",0);bs_decline(client);break;}if(stage==3)log_result("EXHAUST_DISPOSABLE_FAT_DISK_AFTER_ACCEPT",fill_disk(0));}
  }
  if(stage==1&&accepted&&!cancelled&&s->transferred>=4096UL&&s->active){bs_cancel(client);cancelled=1;}
  if(accepted&&!bs_status(client)->active){int okay=0;BSResult result=bs_transfer_result(client);
   if(stage==0||stage==4)okay=result==BS_RESULT_COMPLETE&&bsp_path_kind(destination)==1;
   else if(stage==1)okay=cancelled&&result==BS_RESULT_CANCELLED&&bsp_path_kind(destination)==0;
   else if(stage==2)okay=result==BS_RESULT_DECLINED&&bsp_path_kind(destination)==0;
   else if(stage==3){okay=result==BS_RESULT_FAILED&&bs_error_code(client)==BS_ERR_STORAGE&&bsp_path_kind(destination)==0;remove("A:\\FILLER.DAT");}
   sprintf(line,"STAGE_%d_%s",stage,names[stage]);log_result(line,okay);accepted=0;stage++;start=GetTickCount();
  }
 }
 log_result("ALL_NATIVE_STAGES_COMPLETED",stage==5);bs_destroy(client);bs_platform_cleanup();log_result("CLEAN_ENGINE_SHUTDOWN",1);log_result("NATIVE_ACCEPTANCE",failures==0);
 ExitWindows(0,0);return failures?1:0;
}
