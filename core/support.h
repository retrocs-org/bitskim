/* Export only allowlisted state. Never redact the raw diagnostics/history text:
   those fields can contain arbitrary remote names, errors and local paths. */
typedef struct {char *out;size_t size,used;int ok;} BSSupportWriter;
static void support_add(BSSupportWriter *w,const char *text){
    size_t n=strlen(text);if(!w->ok)return;
    if(n>=w->size-w->used){w->ok=0;return;}
    memcpy(w->out+w->used,text,n+1);w->used+=n;
}
static void support_field(BSSupportWriter *w,const char *label,const char *text){
    const unsigned char *p=(const unsigned char *)text;char clean[5];
    support_add(w,label);support_add(w,": ");
    while(*p){if(*p<32 || *p>=127)sprintf(clean,"\\x%02X",(unsigned)*p);else{clean[0]=(char)*p;clean[1]=0;}support_add(w,clean);p++;}
    support_add(w,"\n");
}
static void support_number(BSSupportWriter *w,const char *label,unsigned long value){
    char number[32];sprintf(number,"%lu",value);support_field(w,label,number);
}
int bs_support_report(const BSClient *c,unsigned flags,char *out,size_t capacity){
    BSSupportWriter w;const BSHistoryItem *h;int i;BSRecoveryProgress recovery;
    if(!out || !capacity){return 0;}
    out[0]=0;
    if(!c || (flags&~(BS_SUPPORT_NAMES|BS_SUPPORT_ADDRESSES|BS_SUPPORT_PATHS)))return 0;
    w.out=out;w.size=capacity;w.used=0;w.ok=1;
    support_add(&w,"BitSkim support report v1\n");support_field(&w,"Version",BS_VERSION);support_field(&w,"Build",bs_build_id());
#if defined(BS_WIN16)
    support_field(&w,"Platform","Windows 3.x");
#elif defined(_WIN32)
    support_field(&w,"Platform","Windows");
#elif defined(__ANDROID__)
    support_field(&w,"Platform","Android");
#elif defined(__APPLE__)
    support_field(&w,"Platform","Apple");
#elif defined(__linux__)
    support_field(&w,"Platform","Linux");
#elif defined(__amigaos__)
    support_field(&w,"Platform","AmigaOS");
#elif defined(__riscos__)
    support_field(&w,"Platform","RISC OS");
#elif defined(BS_DOS)
    support_field(&w,"Platform","DOS");
#elif defined(BS_ATARI)
    support_field(&w,"Platform","Atari");
#endif
    support_add(&w,"Credentials, pairing codes, keys, pins, device IDs and raw error text are excluded.\n");
    support_field(&w,"Hostnames",flags&BS_SUPPORT_NAMES?"included by choice":"redacted");
    support_field(&w,"Addresses",flags&BS_SUPPORT_ADDRESSES?"included by choice":"redacted");
    support_field(&w,"Paths and filenames",flags&BS_SUPPORT_PATHS?"included by choice":"redacted");
    support_number(&w,"Incoming enabled",(unsigned long)c->config.receiving);
    support_number(&w,"Visible",(unsigned long)c->config.visible);
    support_number(&w,"Peers",(unsigned long)c->peer_count);
    support_number(&w,"Security mode",(unsigned long)c->security_mode);
    support_number(&w,"Current transport encrypted",(unsigned long)bs_transfer_encrypted(c));
    support_number(&w,"Active transfer",(unsigned long)c->status.active);
    support_number(&w,"Transferred bytes",c->status.transferred);
    support_number(&w,"Total bytes",c->status.total);
    support_number(&w,"Written-file verification confirmed",(unsigned long)bs_transfer_verified(c));
    support_number(&w,"Error category",(unsigned long)bs_error_code(c));
    support_number(&w,"Connection check",(unsigned long)c->check_state);
    support_number(&w,"Discovery probes sent",c->discovery_sent);
    support_number(&w,"Discovery valid packets received",c->discovery_received);
    support_number(&w,"Queued entries",(unsigned long)c->queue_count);
    support_number(&w,"Queue paused",(unsigned long)c->queue_paused);
    if(bs_recovery_progress(c,&recovery)){
        support_number(&w,"Recovery phase",(unsigned long)recovery.phase);
        support_number(&w,"Recovery verified files",recovery.verified);
        support_number(&w,"Recovery resumed files",recovery.resumed);
        support_number(&w,"Recovery received files",recovery.received);
        support_number(&w,"Recovery remaining files",recovery.remaining);
    }
    if(flags&BS_SUPPORT_NAMES){support_field(&w,"Local hostname",c->config.name);support_field(&w,"Remote hostname",c->status.peer_name);}
    if(flags&BS_SUPPORT_ADDRESSES){support_field(&w,"Bind address",c->config.bind_address);support_field(&w,"Remote address",c->status.peer_address);support_field(&w,"Probe target",c->check_target);support_field(&w,"Probe local route",c->check_local);}
    if(flags&BS_SUPPORT_PATHS){support_field(&w,"Current filename",c->status.filename);support_field(&w,"Source path",c->source);support_field(&w,"Destination path",c->dest);}
    for(i=0;i<c->history_count;i++){
        h=&c->history[(c->history_next+BS_HISTORY_MAX-1-i)%BS_HISTORY_MAX];
        support_add(&w,"\nRecent result\n");support_number(&w,"Incoming",(unsigned long)h->incoming);support_number(&w,"Result",(unsigned long)h->result);
        support_number(&w,"Bytes transferred",h->transferred);support_number(&w,"Bytes total",h->total);support_number(&w,"Written-file verification",(unsigned long)h->verified);
        if(flags&BS_SUPPORT_NAMES)support_field(&w,"Hostname",h->peer);
        if(flags&BS_SUPPORT_ADDRESSES)support_field(&w,"Address",h->address);
        if(flags&BS_SUPPORT_PATHS){support_field(&w,"Filename",h->filename);support_field(&w,"Path",h->path);}
    }
    if(!w.ok){out[0]=0;return 0;}return 1;
}
int bs_transfer_center(const BSClient *c,char *out,size_t capacity){
    BSSupportWriter w;BSRecoveryProgress p;
    if(!out || !capacity){return 0;}
    out[0]=0;if(!c)return 0;
    w.out=out;w.size=capacity;w.used=0;w.ok=1;
    support_add(&w,"Transfer recovery\n");
    if(bs_recovery_progress(c,&p)){
        support_number(&w,"Verified files",p.verified);support_number(&w,"Resumed files",p.resumed);support_number(&w,"Received files",p.received);support_number(&w,"Remaining files",p.remaining);
        if(p.phase==2){support_number(&w,"Existing bytes checked",p.checked_bytes);support_number(&w,"Existing bytes to check",p.check_total);}
    }else support_add(&w,"No active folder recovery.\n");
    support_number(&w,"Queued entries",(unsigned long)c->queue_count);
    support_field(&w,"Queue",c->queue_paused?"Paused; Continue starts the reviewed waiting work":"Running or empty");
    if(bs_error_actions(c)&BS_ERROR_RETRY)support_add(&w,"Retry is available for the last unsuccessful outgoing file.\n");
    support_add(&w,"Resume a retained folder only during an incoming offer from a trusted encrypted device. Existing matching files are verified; differences stop recovery.\nTo restart, ask the sender to resend and choose a new destination folder. Completed files stay preserved.\n");
    if(!w.ok){out[0]=0;return 0;}return 1;
}
int bs_connection_guide(const BSClient *c,char *out,size_t capacity){
    BSSupportWriter w;
    if(!out || !capacity){return 0;}
    out[0]=0;if(!c)return 0;
    w.out=out;w.size=capacity;w.used=0;w.ok=1;
    support_add(&w,"Connection assistant\n");
    support_field(&w,"Local receiving",c->config.receiving?"enabled":"disabled; enable it to accept incoming files");
    support_field(&w,"Local visibility",c->config.visible?"enabled":"disabled; other clients may need a manual address");
    if(c->check_target[0])support_field(&w,"Test destination",c->check_target);
    if(c->check_local[0])support_field(&w,"Local route used",c->check_local);
    support_field(&w,"TCP test",c->check_state==1?"running":c->check_state==2?"reachable; no file sent":c->check_state==3?"refused or unreachable":c->check_state==4?"timed out":c->check_state==5?"invalid address or unavailable local interface":"not run");
    support_add(&w,"A successful TCP test confirms a listener only; it does not verify its identity, receiving setting, protocol or encryption.\n");
    if(!c->peer_count)support_add(&w,"No clients discovered. Check visibility, UDP broadcasts and guest Wi-Fi/client isolation. NAT and VPNs can block discovery.\n");
    support_add(&w,"If TCP fails, check the receiver address, listening port, trusted-LAN firewall rules and routing. These are possible causes, not a diagnosis of a particular firewall or VPN.\nChoose the LAN address that the other client can reach. Loopback addresses refer to that computer itself; NAT may require an explicit test mapping.\n");
    if(!w.ok){out[0]=0;return 0;}return 1;
}
