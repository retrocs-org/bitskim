/* Genuine Win16 setup. The DOS cleanup helper deletes its locked image only
   after this process exits. Settings and unrelated destination files are kept. */
#include <windows.h>
#include <ddeml.h>
#include <dos.h>
#include <io.h>
#include <fcntl.h>
#include "files.h"
#include "version.h"
#include "payload.h"
static HINSTANCE instance;
static HBRUSH face_brush;
static HWND directory,status_text,action_button;
static int removing,busy;
static char source_module[128],source_folder[128];
static char detail[256];
static int safe_rename(const char *from,const char *to){
    union REGS in,out;struct SREGS seg;
    if(install_kind(to))return 0;
    memset(&in,0,sizeof in);segread(&seg);in.h.ah=0x56;seg.ds=FP_SEG(from);in.x.dx=FP_OFF(from);seg.es=FP_SEG(to);in.x.di=FP_OFF(to);intdosx(&in,&out,&seg);return !out.x.cflag;
}
static int create_directory(char *root,int *created){
    char path[128];size_t i;int kind;strcpy(path,root);*created=0;
    for(i=3;;i++)if(path[i]=='\\'||!path[i]){
        char end=path[i];path[i]=0;kind=install_kind(path);
        if(kind==0){if(mkdir(path))return 0;if(!end)*created=1;}
        else if(kind!=2)return 0;
        path[i]=end;if(!end)break;
    }return 1;
}
static void temporary_name(const char *root,int index,int old,char *path){char name[13];sprintf(name,"B16_%02d.%s",index,old?"OLD":"NEW");install_join(root,name,path);}
static int copy_file(const char *from,const char *to,const InstalledFile *expected){
    FILE *in,*out;int fd,bad=0;unsigned char buffer[2048];size_t n;
    if(!(in=fopen(from,"rb")))return 0;
    fd=open(to,O_CREAT|O_EXCL|O_WRONLY|O_BINARY,S_IREAD|S_IWRITE);if(fd<0){fclose(in);return 0;}
    out=fdopen(fd,"wb");if(!out){close(fd);fclose(in);remove(to);return 0;}
    while((n=fread(buffer,1,sizeof buffer,in))!=0)if(fwrite(buffer,1,n,out)!=n){bad=1;break;}
    if(ferror(in)||ferror(out))bad=1;if(fclose(in))bad=1;if(fclose(out))bad=1;
    if(bad||!install_matches(to,expected)){remove(to);return 0;}return 1;
}
static int write_manifest(const char *path,const InstalledFile *files){
    int fd,i,bad=0;FILE *file;fd=open(path,O_CREAT|O_EXCL|O_WRONLY|O_TEXT,S_IREAD|S_IWRITE);if(fd<0)return 0;
    file=fdopen(fd,"w");if(!file){close(fd);remove(path);return 0;}
    if(fprintf(file,"BitSkim-Win16-1\nVersion %s\n",INSTALL_VERSION)<0)bad=1;
    for(i=0;i<OWNED_COUNT;i++)if(fprintf(file,"%s %lu %08lx\n",owned_names[i],files[i].size,files[i].crc)<0)bad=1;
    if(fclose(file))bad=1;if(bad)remove(path);return !bad;
}
HDDEDATA FAR PASCAL _export dde_callback(UINT type,UINT format,HCONV conv,HSZ one,HSZ two,HDDEDATA data,DWORD a,DWORD b){(void)type;(void)format;(void)conv;(void)one;(void)two;(void)data;(void)a;(void)b;return (HDDEDATA)0;}
static int dde_execute(HCONV conversation,const char *command){DWORD result=0;return DdeClientTransaction((LPVOID)command,(DWORD)strlen(command)+1,conversation,0,0,XTYP_EXECUTE,5000,&result)!=0;}
static int shortcuts(const char *root,int remove_items){
    DWORD dde=0;HSZ service,topic;HCONV conv;FARPROC callback;char command[256];int okay=0;
    callback=MakeProcInstance((FARPROC)dde_callback,instance);
    if(!callback)return 0;
    if(DdeInitialize(&dde,(PFNCALLBACK)callback,APPCMD_CLIENTONLY,0)!=DMLERR_NO_ERROR){FreeProcInstance(callback);return 0;}
    service=DdeCreateStringHandle(dde,"PROGMAN",CP_WINANSI);topic=DdeCreateStringHandle(dde,"PROGMAN",CP_WINANSI);conv=DdeConnect(dde,service,topic,NULL);
    if(conv){
        if(remove_items){dde_execute(conv,"[ShowGroup(BitSkim,1)]");dde_execute(conv,"[DeleteItem(BitSkim)]");dde_execute(conv,"[DeleteItem(Uninstall BitSkim)]");okay=1;}
        else if(dde_execute(conv,"[CreateGroup(BitSkim)]")){
            /* Missing ReplaceItem is a normal first-install result. Never let
               its NACK prevent the following AddItem transaction. */
            dde_execute(conv,"[ReplaceItem(BitSkim)]");sprintf(command,"[AddItem(%s\\BITSKIM.EXE,BitSkim)]",root);okay=dde_execute(conv,command);
            dde_execute(conv,"[ReplaceItem(Uninstall BitSkim)]");sprintf(command,"[AddItem(%s\\SETUP.EXE /REMOVE,Uninstall BitSkim)]",root);if(!dde_execute(conv,command))okay=0;
        }
        DdeDisconnect(conv);
    }
    DdeFreeStringHandle(dde,service);DdeFreeStringHandle(dde,topic);DdeUninitialize(dde);FreeProcInstance(callback);return okay;
}
static int install(const char *root){
    InstalledFile next[OWNED_COUNT+1],previous[OWNED_COUNT+1];char from[128],to[128],old[128],stage[128];
    int staged[OWNED_COUNT+1],backed[OWNED_COUNT+1],committed[OWNED_COUNT+1],exists,i,created=0,okay=0,rollback=1;
    memset(staged,0,sizeof staged);memset(backed,0,sizeof backed);memset(committed,0,sizeof committed);memset(previous,0,sizeof previous);
    for(i=0;i<OWNED_COUNT;i++){
        if(i==1)strcpy(from,source_module);else{if(!install_join(source_folder,"FILES",to)||!install_join(to,owned_names[i],from))return 0;}
        if(!install_hash(from,&next[i]) || (i!=1 && (next[i].size!=payload_size[i]||next[i].crc!=payload_crc[i]))){sprintf(detail,"Missing or damaged package file: %s. Run INSTALL.EXE from the complete extracted package.",owned_names[i]);return 0;}
    }
    install_join(root,"SETUP.EXE",to);if(!stricmp(to,source_module)){strcpy(detail,"Run INSTALL.EXE from the extracted package to install or update.");return 0;}
    if(!create_directory((char *)root,&created)){strcpy(detail,"Cannot create the chosen folder. Check the path and available disk space.");return 0;}
    exists=install_manifest(root,previous);
    install_join(root,"INSTALL.DAT",to);
    if(install_kind(to) && !exists){strcpy(detail,"An unrecognized INSTALL.DAT already exists. Choose another folder.");goto finished;}
    if(exists && !install_hash(to,&previous[OWNED_COUNT])){strcpy(detail,"Cannot read the existing ownership manifest.");goto finished;}
    for(i=0;i<OWNED_COUNT;i++){
        install_join(root,owned_names[i],to);
        if(install_kind(to) && (!exists || !install_matches(to,&previous[i]))){sprintf(detail,"Existing or changed %s is preserved. Choose another folder or restore the original program file before updating.",owned_names[i]);goto finished;}
    }
    for(i=0;i<=OWNED_COUNT;i++){
        temporary_name(root,i,0,stage);temporary_name(root,i,1,old);
        if(install_kind(stage)||install_kind(old)){strcpy(detail,"A previous setup staging/backup file exists. Review B16_*.NEW/OLD first; setup will not overwrite it.");goto finished;}
    }
    for(i=0;i<OWNED_COUNT;i++){
        if(i==1)strcpy(from,source_module);else{install_join(source_folder,"FILES",to);install_join(to,owned_names[i],from);}
        temporary_name(root,i,0,stage);if(!copy_file(from,stage,&next[i])){strcpy(detail,"Could not stage and verify the package. Check free space and write access. The original installation is kept.");goto finished;}staged[i]=1;
    }
    temporary_name(root,OWNED_COUNT,0,stage);
    if(!write_manifest(stage,next)){strcpy(detail,"Cannot stage the ownership manifest. The original installation is kept.");goto finished;}staged[OWNED_COUNT]=1;if(!install_hash(stage,&next[OWNED_COUNT])){strcpy(detail,"Cannot verify the ownership manifest.");goto finished;}
    for(i=0;i<=OWNED_COUNT;i++){
        install_join(root,i==OWNED_COUNT?"INSTALL.DAT":owned_names[i],to);temporary_name(root,i,0,stage);temporary_name(root,i,1,old);
        if(install_kind(to)){
            if(!exists || !install_matches(to,&previous[i]) || !safe_rename(to,old)){strcpy(detail,"An installed file changed or is locked. Setup is restoring the original files.");goto finished;}backed[i]=1;
        }
        if(!safe_rename(stage,to)){strcpy(detail,"Cannot commit the staged file. Setup is restoring the original files.");goto finished;}staged[i]=0;committed[i]=1;
    }
    okay=1;
finished:
    if(!okay){
        for(i=OWNED_COUNT;i>=0;i--){install_join(root,i==OWNED_COUNT?"INSTALL.DAT":owned_names[i],to);temporary_name(root,i,1,old);
            if(committed[i] && (!install_matches(to,&next[i]) || remove(to)))rollback=0;
            if(backed[i] && !safe_rename(old,to))rollback=0;
        }
    }
    for(i=0;i<=OWNED_COUNT;i++){
        if(staged[i]){temporary_name(root,i,0,stage);if(install_matches(stage,&next[i]))remove(stage);}
        if(okay && backed[i]){temporary_name(root,i,1,old);if(install_matches(old,&previous[i]))remove(old);}
    }
    if(!okay && !rollback)strcpy(detail,"Setup stopped; saved B16_*.OLD files need review. No unknown files were replaced.");
    if(!okay && created)rmdir(root);
    return okay;
}
static void run_action(HWND owner){
    char root[128],path[128],command[256];InstalledFile files[OWNED_COUNT];int shortcut_ok;
    GetWindowText(directory,root,sizeof root);
    if(!install_root(root)){MessageBox(owner,"Use an absolute DOS 8.3 folder, for example C:\\BITSKIM. Drive roots and relative paths are refused.","Choose a folder",MB_OK|MB_ICONEXCLAMATION);return;}
    if(FindWindow("BitSkim16",NULL)){MessageBox(owner,"Close all Windows 3.x BitSkim windows before installing, updating or removing the program.","BitSkim is running",MB_OK|MB_ICONEXCLAMATION);return;}
    if(removing){
        if(!install_manifest(root,files)){MessageBox(owner,"No valid BitSkim ownership manifest in this folder. Nothing removed.","Uninstall",MB_OK|MB_ICONEXCLAMATION);return;}
        install_join(root,"REMOVE.EXE",path);
        if(!install_matches(path,&files[2])){MessageBox(owner,"The removal helper is missing or changed. Re-extract the matching setup package; nothing removed.","Uninstall",MB_OK|MB_ICONEXCLAMATION);return;}
        if(MessageBox(owner,"Remove matching installed BitSkim program files? Settings, received files and modified files are kept.","Remove BitSkim",MB_YESNO|MB_DEFBUTTON2|MB_ICONQUESTION)!=IDYES)return;
        shortcuts(root,1);sprintf(command,"%s %s /CONFIRMED",path,root);
        if(WinExec(command,SW_SHOWNORMAL)<32){MessageBox(owner,"Could not start the removal helper. Program files are kept.","Uninstall",MB_OK|MB_ICONEXCLAMATION);return;}
        DestroyWindow(owner);return;
    }
    busy=1;EnableWindow(action_button,FALSE);EnableWindow(directory,FALSE);SetWindowText(status_text,"Staging and verifying program files...");UpdateWindow(owner);SetCursor(LoadCursor(NULL,IDC_WAIT));
    if(install(root)){
        shortcut_ok=shortcuts(root,0);sprintf(detail,"Installed BitSkim " INSTALL_VERSION " in %s. %s",root,shortcut_ok?"Program Manager shortcuts are ready.":"Shortcuts could not be added; run BITSKIM.EXE from this folder.");
        SetWindowText(status_text,detail);MessageBox(owner,detail,"BitSkim installed",MB_OK|MB_ICONINFORMATION);
    }else {if(!detail[0])strcpy(detail,"Setup could not complete. Check the extracted package and destination.");SetWindowText(status_text,detail);MessageBox(owner,detail,"Setup stopped",MB_OK|MB_ICONEXCLAMATION);}
    SetCursor(LoadCursor(NULL,IDC_ARROW));EnableWindow(directory,TRUE);EnableWindow(action_button,TRUE);busy=0;SetFocus(action_button);
}
LRESULT FAR PASCAL _export setup_proc(HWND window,UINT message,WPARAM wp,LPARAM lp){
    if(message==WM_CTLCOLOR && HIWORD(lp)==CTLCOLOR_STATIC){SetBkColor((HDC)wp,GetSysColor(COLOR_BTNFACE));SetTextColor((HDC)wp,GetSysColor(COLOR_BTNTEXT));return (LRESULT)face_brush;}
    if(message==WM_CREATE){
        CreateWindow("STATIC",removing?"Remove BitSkim " INSTALL_VERSION:"Install BitSkim " INSTALL_VERSION " for Windows 3.1 / 3.11",WS_CHILD|WS_VISIBLE,16,14,565,22,window,0,instance,NULL);
        CreateWindow("STATIC","Requires a Winsock 1.1 TCP/IP stack to run. This client uses plaintext and DOS 8.3 filenames. No Win32s is required.",WS_CHILD|WS_VISIBLE,16,48,560,48,window,0,instance,NULL);
        CreateWindow("STATIC","&Destination folder:",WS_CHILD|WS_VISIBLE,16,108,180,20,window,0,instance,NULL);
        directory=CreateWindow("EDIT",removing?source_folder:"C:\\BITSKIM",WS_CHILD|WS_VISIBLE|WS_BORDER|WS_TABSTOP|ES_AUTOHSCROLL|(removing?ES_READONLY:0),16,134,560,26,window,(HMENU)1,instance,NULL);SendMessage(directory,EM_LIMITTEXT,100,0);
        action_button=CreateWindow("BUTTON",removing?"&Remove program files":"&Install / Update",WS_CHILD|WS_VISIBLE|WS_TABSTOP|BS_DEFPUSHBUTTON,16,182,230,32,window,(HMENU)2,instance,NULL);
        CreateWindow("BUTTON","&Close",WS_CHILD|WS_VISIBLE|WS_TABSTOP,436,182,140,32,window,(HMENU)3,instance,NULL);
        status_text=CreateWindow("STATIC","Existing installations are updated only when their installed program files still match the ownership manifest. Settings and other files are preserved.",WS_CHILD|WS_VISIBLE,16,234,560,100,window,0,instance,NULL);return 0;
    }
    if(message==WM_COMMAND){if(wp==2&&!busy)run_action(window);else if(wp==3&&!busy)DestroyWindow(window);return 0;}
    if(message==WM_CLOSE){if(!busy)DestroyWindow(window);return 0;}
    if(message==WM_DESTROY){PostQuitMessage(0);return 0;}
    return DefWindowProc(window,message,wp,lp);
}
int PASCAL WinMain(HINSTANCE current,HINSTANCE previous,LPSTR command,int show){
    WNDCLASS cls;HWND window;MSG message;char *slash;instance=current;face_brush=CreateSolidBrush(GetSysColor(COLOR_BTNFACE));
    GetModuleFileName(current,source_module,sizeof source_module);strcpy(source_folder,source_module);slash=strrchr(source_folder,'\\');if(!slash)return 1;*slash=0;
    removing=strstr(command,"/REMOVE")!=NULL;
    if(!previous){memset(&cls,0,sizeof cls);cls.lpfnWndProc=setup_proc;cls.hInstance=current;cls.hCursor=LoadCursor(NULL,IDC_ARROW);cls.hIcon=LoadIcon(current,MAKEINTRESOURCE(1));cls.hbrBackground=(HBRUSH)(COLOR_BTNFACE+1);cls.lpszClassName="BitSkim16Setup";if(!RegisterClass(&cls))return 1;}
    window=CreateWindow("BitSkim16Setup",removing?"Uninstall BitSkim":"BitSkim " INSTALL_VERSION " Setup",WS_OVERLAPPED|WS_CAPTION|WS_SYSMENU|WS_MINIMIZEBOX,CW_USEDEFAULT,CW_USEDEFAULT,610,390,NULL,NULL,current,NULL);
    if(!window)return 1;if(strstr(command,"/QA")&&!removing)SetWindowText(directory,"C:\\BSKQA");ShowWindow(window,show);UpdateWindow(window);SetFocus(directory);
    while(GetMessage(&message,NULL,0,0)){if(!IsDialogMessage(window,&message)){TranslateMessage(&message);DispatchMessage(&message);}}
    if(face_brush)DeleteObject(face_brush);return (int)message.wParam;
}
