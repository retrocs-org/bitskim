/* A frozen, explicitly redacted preview. No raw diagnostics enter this window. */
static HWND bs_support_window,bs_support_choices[3],bs_support_text,bs_support_copy;
static TCHAR bs_support_snapshot[20000];
static void bs_support_refresh(void){
    char *report=(char *)malloc(16384);unsigned flags=0;size_t i,j=0;
    for(i=0;i<3;i++)if(SendMessage(bs_support_choices[i],BM_GETCHECK,0,0)==BST_CHECKED)flags|=1U<<i;
    bs_support_snapshot[0]=0;
    if(report && bs_support_report(bs_tools_client,flags,report,16384)){
        /* Support values escape non-ASCII/control bytes, so conversion is exact
           on both the Unicode and Windows Classic ANSI builds. */
        for(i=0;report[i] && j<19997;i++){if(report[i]=='\n')bs_support_snapshot[j++]=TEXT('\r');bs_support_snapshot[j++]=(TCHAR)(unsigned char)report[i];}
        bs_support_snapshot[j]=0;
    }
    if(report)free(report);
    SetWindowText(bs_support_text,bs_support_snapshot[0]?bs_support_snapshot:TEXT("Report unavailable."));
    EnableWindow(bs_support_copy,bs_support_snapshot[0]!=0);
}
static void bs_support_layout(HWND window){
    RECT rect;int width,height;GetClientRect(window,&rect);width=MulDiv(rect.right,96,bs_tools_dpi);height=MulDiv(rect.bottom,96,bs_tools_dpi);
    MoveWindow(bs_support_text,bs_tools_scale(16),bs_tools_scale(150),bs_tools_scale(width-32),bs_tools_scale(height>208?height-208:40),TRUE);
    MoveWindow(bs_support_copy,bs_tools_scale(16),bs_tools_scale(height-44),bs_tools_scale(150),bs_tools_scale(28),TRUE);
    MoveWindow(GetDlgItem(window,105),bs_tools_scale(180),bs_tools_scale(height-44),bs_tools_scale(150),bs_tools_scale(28),TRUE);
    MoveWindow(GetDlgItem(window,106),bs_tools_scale(width-116),bs_tools_scale(height-44),bs_tools_scale(100),bs_tools_scale(28),TRUE);
}
static LRESULT CALLBACK bs_support_proc(HWND window,UINT msg,WPARAM wp,LPARAM lp){
    int handled,i;LRESULT painted=bs_tools_paint(window,msg,wp,lp,&handled);if(handled)return painted;
    if(msg==WM_CREATE){
        static const TCHAR *names[]={TEXT("Include hostnames"),TEXT("Include network addresses"),TEXT("Include paths and filenames")};
        bs_tools_control(window,TEXT("STATIC"),TEXT("Preview before sharing. Credentials, pairing codes, device IDs and raw errors are always excluded. Nothing is uploaded automatically."),0,16,12,560,40,0);
        for(i=0;i<3;i++){
            bs_support_choices[i]=CreateWindow(TEXT("BUTTON"),names[i],WS_CHILD|WS_VISIBLE|WS_TABSTOP|BS_AUTOCHECKBOX,bs_tools_scale(16),bs_tools_scale(58+i*28),bs_tools_scale(400),bs_tools_scale(24),window,(HMENU)(INT_PTR)(101+i),(HINSTANCE)GetWindowLongPtr(window,GWLP_HINSTANCE),NULL);
            SendMessage(bs_support_choices[i],WM_SETFONT,(WPARAM)GetStockObject(DEFAULT_GUI_FONT),TRUE);
        }
        bs_support_text=bs_tools_control(window,TEXT("EDIT"),TEXT(""),WS_BORDER|WS_VSCROLL|WS_TABSTOP|ES_MULTILINE|ES_AUTOVSCROLL|ES_READONLY,16,150,560,320,104);
        SendMessage(bs_support_text,EM_SETLIMITTEXT,20000,0);
        bs_support_copy=bs_tools_control(window,TEXT("BUTTON"),TEXT("Copy this preview"),WS_TABSTOP,16,480,150,28,107);
        bs_tools_control(window,TEXT("BUTTON"),TEXT("Refresh preview"),WS_TABSTOP,180,480,150,28,105);
        bs_tools_control(window,TEXT("BUTTON"),TEXT("Close"),WS_TABSTOP,476,480,100,28,106);
        bs_support_layout(window);bs_support_refresh();return 0;
    }
    if(msg==WM_SIZE){if(bs_support_text)bs_support_layout(window);return 0;}
    if(msg==WM_COMMAND){int id=LOWORD(wp);
        if((id>=101 && id<=103)||id==105)bs_support_refresh();
        else if(id==106)DestroyWindow(window);
        else if(id==107 && bs_support_snapshot[0]){
            SIZE_T size=(_tcslen(bs_support_snapshot)+1)*sizeof(TCHAR);HGLOBAL copy=GlobalAlloc(GMEM_MOVEABLE,size);void *bytes;
            if(copy){bytes=GlobalLock(copy);if(bytes){memcpy(bytes,bs_support_snapshot,size);GlobalUnlock(copy);
                if(OpenClipboard(window)){EmptyClipboard();
#ifdef UNICODE
                    if(SetClipboardData(CF_UNICODETEXT,copy))copy=NULL;
#else
                    if(SetClipboardData(CF_TEXT,copy))copy=NULL;
#endif
                    CloseClipboard();}
            }if(copy)GlobalFree(copy);}
        }return 0;
    }
    if(msg==WM_CLOSE){DestroyWindow(window);return 0;}
    if(msg==WM_DESTROY){bs_support_window=bs_support_text=bs_support_copy=NULL;bs_support_snapshot[0]=0;return 0;}
    return DefWindowProc(window,msg,wp,lp);
}
static void bs_support_open(HWND owner){
    WNDCLASS cls;RECT work,fit;HINSTANCE instance=(HINSTANCE)GetWindowLongPtr(owner,GWLP_HINSTANCE);
    if(bs_support_window){SetForegroundWindow(bs_support_window);return;}
    ZeroMemory(&cls,sizeof cls);cls.hInstance=instance;cls.lpfnWndProc=bs_support_proc;cls.hCursor=LoadCursor(NULL,IDC_ARROW);cls.lpszClassName=TEXT("BitSkimSupportPreview");RegisterClass(&cls);
    work.left=work.top=0;work.right=GetSystemMetrics(SM_CXSCREEN);work.bottom=GetSystemMetrics(SM_CYSCREEN);SystemParametersInfo(SPI_GETWORKAREA,0,&work,0);
    fit=bs_window_fit(work,bs_tools_scale(620),bs_tools_scale(570));
    bs_support_window=CreateWindow(cls.lpszClassName,TEXT("BitSkim - Support report preview"),WS_OVERLAPPED|WS_CAPTION|WS_SYSMENU|WS_VISIBLE,fit.left,fit.top,fit.right-fit.left,fit.bottom-fit.top,owner,NULL,instance,NULL);
}
