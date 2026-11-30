/* Experimental Windows 3.1+ client; Winsock 1.1 must be installed. */
#include "../../core/bitskim.h"
#include "../../core/platform.h"
#include <commdlg.h>
#include <stdio.h>
#include <string.h>
#include <stdlib.h>
#define PEERS 100
#define ADDRESS 101
#define SEND 102
#define REFRESH 103
#define CANCEL 104
#define DETAILS 105
static HINSTANCE app_instance;
static BSClient *client;static HWND peers,address,status,diagnostic_window;static int offering,dirty=1;static unsigned long shown_serial;
static void core_event(void *data,BSEvent event){(void)data;if(event==BS_EVENT_PEERS)dirty=1;}
static void failure(HWND w){MessageBox(w,bs_user_error(client),"BitSkim",MB_OK|MB_ICONEXCLAMATION);}
static void incoming(HWND w){const BSStatus *s=bs_status(client);OPENFILENAME dialog;char path[128],question[512];unsigned long serial;
 if(offering || !s->awaiting_decision || shown_serial==bs_transfer_serial(client))return;offering=1;shown_serial=serial=bs_transfer_serial(client);
 sprintf(question,"%.63s wants to send %.255s (%lu bytes). Names are unverified. This port uses plaintext. Receive?",s->peer_name,s->filename,s->total);
 if(MessageBox(w,question,"Incoming transfer",MB_YESNO|MB_DEFBUTTON2|MB_ICONQUESTION)==IDYES){
  if(bs_transfer_serial(client)!=serial || !bs_status(client)->awaiting_decision){offering=0;return;}
  if(!bs_suggest_name(s->filename,0,path,sizeof path)){failure(w);bs_decline(client);offering=0;return;}
  memset(&dialog,0,sizeof dialog);dialog.lStructSize=sizeof dialog;dialog.hwndOwner=w;dialog.lpstrFile=path;dialog.nMaxFile=sizeof path;dialog.lpstrTitle="Receive file (ASCII 8.3; existing files preserved)";dialog.Flags=OFN_PATHMUSTEXIST|OFN_HIDEREADONLY;
  if(GetSaveFileName(&dialog)){if(bs_transfer_serial(client)==serial && bs_status(client)->awaiting_decision && !bs_accept_conflict(client,path)){failure(w);bs_decline(client);}}
  else if(bs_transfer_serial(client)==serial && bs_status(client)->awaiting_decision)bs_decline(client);
 }else if(bs_transfer_serial(client)==serial && bs_status(client)->awaiting_decision)bs_decline(client);offering=0;
}
static void send_file(HWND w){OPENFILENAME dialog;char path[128]="",ip[48];int index,okay=0;const BSPeer *peer;
 memset(&dialog,0,sizeof dialog);dialog.lStructSize=sizeof dialog;dialog.hwndOwner=w;dialog.lpstrFile=path;dialog.nMaxFile=sizeof path;dialog.lpstrTitle="Send file (ASCII 8.3)";dialog.Flags=OFN_FILEMUSTEXIST|OFN_PATHMUSTEXIST|OFN_HIDEREADONLY;
 if(!GetOpenFileName(&dialog))return;GetWindowText(address,ip,sizeof ip);index=(int)SendMessage(peers,LB_GETCURSEL,0,0);
 if(ip[0])okay=bs_queue_address(client,ip,BS_PORT,path);else if(index>=0 && (peer=bs_peer(client,index))!=NULL)okay=bs_queue_peer_address(client,peer->id,peer->address,peer->port,path);else {MessageBox(w,"Select a client or enter its IPv4 address.","BitSkim",MB_OK);return;}if(!okay)failure(w);
}
/* A read-only snapshot with native scrolling avoids the Win16 multiline EDIT
   buffer's local-heap limits in this large-model application. */
static char diagnostic_report[4096];
static int diagnostic_top,diagnostic_lines,diagnostic_visible=20,diagnostic_height=16;
static void diagnostic_scroll(HWND w,int line){
 int maximum=diagnostic_lines-diagnostic_visible;if(maximum<0)maximum=0;
 if(line<0)line=0;if(line>maximum)line=maximum;diagnostic_top=line;
 SetScrollRange(w,SB_VERT,0,maximum,FALSE);SetScrollPos(w,SB_VERT,line,TRUE);InvalidateRect(w,NULL,TRUE);
}
LRESULT FAR PASCAL _export diagnostic_proc(HWND w,UINT message,WPARAM wp,LPARAM lp){
 if(message==WM_SIZE){diagnostic_visible=(int)HIWORD(lp)/diagnostic_height;if(diagnostic_visible<1)diagnostic_visible=1;diagnostic_scroll(w,diagnostic_top);return 0;}
 if(message==WM_VSCROLL){int line=diagnostic_top;switch(wp){case SB_LINEUP:line--;break;case SB_LINEDOWN:line++;break;case SB_PAGEUP:line-=diagnostic_visible;break;case SB_PAGEDOWN:line+=diagnostic_visible;break;case SB_THUMBTRACK:case SB_THUMBPOSITION:line=(int)LOWORD(lp);break;case SB_TOP:line=0;break;case SB_BOTTOM:line=diagnostic_lines;break;}diagnostic_scroll(w,line);return 0;}
 if(message==WM_KEYDOWN){int line=diagnostic_top;switch(wp){case VK_UP:line--;break;case VK_DOWN:line++;break;case VK_PRIOR:line-=diagnostic_visible;break;case VK_NEXT:line+=diagnostic_visible;break;case VK_HOME:line=0;break;case VK_END:line=diagnostic_lines;break;default:return DefWindowProc(w,message,wp,lp);}diagnostic_scroll(w,line);return 0;}
 if(message==WM_PAINT){PAINTSTRUCT paint;HDC dc;HFONT old;TEXTMETRIC metric;const char *line=diagnostic_report,*end;int number=0,y=4;
  dc=BeginPaint(w,&paint);old=SelectObject(dc,GetStockObject(SYSTEM_FIXED_FONT));GetTextMetrics(dc,&metric);diagnostic_height=metric.tmHeight+metric.tmExternalLeading;
  while(*line){end=strchr(line,'\n');if(!end)end=line+strlen(line);if(number>=diagnostic_top && number<diagnostic_top+diagnostic_visible){TextOut(dc,8,y,line,(int)(end-line));y+=diagnostic_height;}if(number++>=diagnostic_top+diagnostic_visible)break;line=*end?end+1:end;}
  SelectObject(dc,old);EndPaint(w,&paint);return 0;
 }
 if(message==WM_DESTROY){diagnostic_window=0;return 0;}
 return DefWindowProc(w,message,wp,lp);
}
static void show_diagnostics(HWND owner){char raw[2048];size_t from=0,to=0;int column=0;
 if(diagnostic_window){ShowWindow(diagnostic_window,SW_RESTORE);SetFocus(diagnostic_window);return;}
 bs_diagnostics(client,raw,sizeof raw);diagnostic_lines=1;diagnostic_top=0;
 while(raw[from] && to+2<sizeof diagnostic_report){char ch=raw[from++];if(ch=='\r')continue;
  if(ch=='\n'){diagnostic_report[to++]='\n';column=0;diagnostic_lines++;}
  else{if(column==72){diagnostic_report[to++]='\n';column=0;diagnostic_lines++;}diagnostic_report[to++]=ch;column++;}
 }diagnostic_report[to]=0;
 diagnostic_window=CreateWindow("BitSkim16Diagnostics","BitSkim diagnostics snapshot - Alt+F4 to close",WS_OVERLAPPED|WS_CAPTION|WS_SYSMENU|WS_VSCROLL,8,8,620,430,owner,0,app_instance,NULL);
 if(!diagnostic_window)return;ShowWindow(diagnostic_window,SW_SHOW);SetFocus(diagnostic_window);
}
LRESULT FAR PASCAL _export window_proc(HWND w,UINT message,WPARAM wp,LPARAM lp){
 if(message==WM_SETFOCUS){if(address)SetFocus(address);return 0;}
 if(message==WM_SYSCHAR && (wp=='i' || wp=='I')){SetFocus(address);return 0;}
 if(message==WM_CREATE){char title[160];sprintf(title,"BitSkim " BS_VERSION " / Windows 3.x - Build %s - Plaintext",bs_build_id());CreateWindow("STATIC",title,WS_CHILD|WS_VISIBLE,16,12,590,22,w,0,app_instance,NULL);
  peers=CreateWindow("LISTBOX","",WS_CHILD|WS_VISIBLE|WS_BORDER|WS_VSCROLL|WS_TABSTOP|LBS_NOTIFY,16,40,590,220,w,(HMENU)PEERS,app_instance,NULL);
  CreateWindow("STATIC","Or &IPv4 address:",WS_CHILD|WS_VISIBLE,16,276,120,20,w,0,app_instance,NULL);address=CreateWindow("EDIT","",WS_CHILD|WS_VISIBLE|WS_BORDER|WS_TABSTOP|ES_AUTOHSCROLL,145,272,250,24,w,(HMENU)ADDRESS,app_instance,NULL);SendMessage(address,EM_LIMITTEXT,47,0);
  CreateWindow("BUTTON","&Send file...",WS_CHILD|WS_VISIBLE|WS_TABSTOP|BS_DEFPUSHBUTTON,16,310,140,30,w,(HMENU)SEND,app_instance,NULL);
  CreateWindow("BUTTON","&Refresh",WS_CHILD|WS_VISIBLE|WS_TABSTOP,166,310,130,30,w,(HMENU)REFRESH,app_instance,NULL);
  CreateWindow("BUTTON","&Cancel",WS_CHILD|WS_VISIBLE|WS_TABSTOP,306,310,130,30,w,(HMENU)CANCEL,app_instance,NULL);
  CreateWindow("BUTTON","&Diagnostics",WS_CHILD|WS_VISIBLE|WS_TABSTOP,446,310,160,30,w,(HMENU)DETAILS,app_instance,NULL);
  status=CreateWindow("STATIC","Ready",WS_CHILD|WS_VISIBLE,16,355,590,62,w,0,app_instance,NULL);SetTimer(w,1,50,NULL);return 0;}
 if(message==WM_TIMER){char report[512],old[512];int i,index;bs_tick(client);if(dirty){dirty=0;index=(int)SendMessage(peers,LB_GETCURSEL,0,0);SendMessage(peers,LB_RESETCONTENT,0,0);for(i=0;i<bs_peer_count(client);i++){const BSPeer *p=bs_peer(client,i);sprintf(report,"%.63s / %.31s / %.47s:%u",p->name,p->platform,p->address,p->port);SendMessage(peers,LB_ADDSTRING,0,(LPARAM)(LPSTR)report);}if(index>=0)SendMessage(peers,LB_SETCURSEL,index,0);}
  sprintf(report,"%.255s\r\n%lu / %lu bytes",bs_user_status(client),bs_status(client)->transferred,bs_status(client)->total);GetWindowText(status,old,sizeof old);if(strcmp(old,report))SetWindowText(status,report);incoming(w);return 0;}
 if(message==WM_COMMAND){switch(wp){case SEND:send_file(w);break;case REFRESH:bs_refresh(client);break;case CANCEL:bs_cancel(client);bs_queue_clear(client);break;case DETAILS:show_diagnostics(w);break;}return 0;}
 if(message==WM_CLOSE){if(bs_status(client)->active && MessageBox(w,"Cancel the active transfer and quit?","BitSkim",MB_YESNO|MB_DEFBUTTON2)!=IDYES)return 0;DestroyWindow(w);return 0;}
 if(message==WM_DESTROY){KillTimer(w,1);PostQuitMessage(0);return 0;}return DefWindowProc(w,message,wp,lp);
}
int PASCAL WinMain(HINSTANCE instance,HINSTANCE previous,LPSTR command,int show){WNDCLASS wc;HWND window,existing;WNDPROC main_callback,diagnostic_callback;MSG msg;BSConfig config;int i;unsigned long seed;char id[33];(void)command;app_instance=instance;
 existing=FindWindow("BitSkim16",NULL);if(existing){ShowWindow(existing,SW_RESTORE);BringWindowToTop(existing);return 0;}
 if(!bs_platform_init()){MessageBox((HWND)0,"Install a Winsock 1.1 TCP/IP stack before running BitSkim.","BitSkim",MB_OK|MB_ICONSTOP);return 1;}
 memset(&config,0,sizeof config);GetPrivateProfileString("BitSkim","Name","Windows 3.x",config.name,sizeof config.name,"BITSKIM.INI");strcpy(config.platform,"Windows 3.x");GetPrivateProfileString("BitSkim","ID","",id,sizeof id,"BITSKIM.INI");
 if(strlen(id)!=32){seed=GetTickCount()^(unsigned long)instance;for(i=0;i<32;i++){seed=seed*1664525UL+1013904223UL;id[i]="0123456789abcdef"[(seed>>24)&15];}id[32]=0;WritePrivateProfileString("BitSkim","ID",id,"BITSKIM.INI");}strcpy(config.id,id);config.port=BS_PORT;config.visible=config.receiving=1;client=bs_create(&config,core_event,NULL);if(!client){MessageBox((HWND)0,"Cannot listen on TCP/UDP 46440. Close other clients or check TCP/IP.","BitSkim",MB_OK);bs_platform_cleanup();return 1;}
 bs_conflict_policy(client,BS_CONFLICT_RENAME);
 main_callback=(WNDPROC)MakeProcInstance((FARPROC)window_proc,instance);diagnostic_callback=(WNDPROC)MakeProcInstance((FARPROC)diagnostic_proc,instance);
 if(!main_callback || !diagnostic_callback){if(main_callback)FreeProcInstance((FARPROC)main_callback);if(diagnostic_callback)FreeProcInstance((FARPROC)diagnostic_callback);bs_destroy(client);bs_platform_cleanup();return 1;}
 if(!previous){memset(&wc,0,sizeof wc);wc.lpfnWndProc=main_callback;wc.hInstance=instance;wc.hCursor=LoadCursor((HINSTANCE)0,IDC_ARROW);wc.hIcon=LoadIcon(instance,MAKEINTRESOURCE(1));wc.hbrBackground=(HBRUSH)(COLOR_WINDOW+1);wc.lpszClassName="BitSkim16";wc.lpszClassName="BitSkim16Diagnostics";wc.lpfnWndProc=diagnostic_callback;if(!RegisterClass(&wc)){bs_destroy(client);bs_platform_cleanup();return 1;}wc.lpszClassName="BitSkim16";wc.lpfnWndProc=main_callback;if(!RegisterClass(&wc)){bs_destroy(client);bs_platform_cleanup();return 1;}}
 window=CreateWindow("BitSkim16","BitSkim " BS_VERSION " - Experimental Windows 3.x",WS_OVERLAPPED|WS_CAPTION|WS_SYSMENU|WS_MINIMIZEBOX, CW_USEDEFAULT,CW_USEDEFAULT,640,450,(HWND)0,(HMENU)0,instance,NULL);if(!window){bs_destroy(client);bs_platform_cleanup();return 1;}ShowWindow(window,show);UpdateWindow(window);while(GetMessage(&msg,(HWND)0,0,0)){if(!IsDialogMessage(window,&msg)){TranslateMessage(&msg);DispatchMessage(&msg);}}bs_destroy(client);bs_platform_cleanup();FreeProcInstance((FARPROC)main_callback);FreeProcInstance((FARPROC)diagnostic_callback);return (int)msg.wParam;
}
