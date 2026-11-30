/* Read-only destination preview. No destination directories/files are created.
   A fixed bitmap marks conservative case/name-collision hints; the real receive
   planner still chooses safe paths and rechecks them immediately before use. */
struct BSPreflight {
    BSPreflightProgress progress;unsigned short *flags;
    unsigned char seen[8192];
    unsigned long serial,heartbeat;int policy,resume,first,invalid;
    char folder[BS_PATH_MAX+1],root[256];
};
static void preflight_clear(BSClient *c){
    if(c && c->preflight){free(c->preflight->flags);free(c->preflight);c->preflight=NULL;}
}
void bs_preflight_close(BSClient *c){preflight_clear(c);}
static int preflight_valid(const BSClient *c){
    return c && c->preflight && c->preflight->serial==c->transfer_serial &&
        c->status.awaiting_decision && c->in_batch;
}
static int preflight_join(const char *folder,const char *relative,char *out,size_t size){
    size_t length=strlen(folder),extra=length && folder[length-1]!='/' && folder[length-1]!='\\' && folder[length-1]!=':';
    if(!length || length+extra+strlen(relative)>=size){return 0;}
    copystr(out,folder,size);if(extra)strcat(out,"/");strcat(out,relative);return 1;
}
static int preflight_kind(const char *folder,const char *relative){
    char path[BS_PATH_MAX+1];size_t i,start=strlen(folder);int kind;
    if(bsp_path_kind(folder)!=2 || !preflight_join(folder,relative,path,sizeof path))return -1;
    for(i=start;i<strlen(path);i++)if(path[i]=='/' && i>start){path[i]=0;kind=bsp_path_kind(path);path[i]='/';if(kind==0){return 0;}if(kind!=2)return -1;}
    i=strlen(path);if(i && path[i-1]=='/')path[i-1]=0;
    return bsp_path_kind(path);
}
static int preflight_row(const BSClient *c,int index,BSPreflightItem *out){
    const BSBatchItem *item;struct BSPreflight *p=c->preflight;BSCapabilities caps;
    char name[256],mapped[256],full[BS_PATH_MAX+1];const char *tail;int kind;
    memset(out,0,sizeof *out);item=bs_batch_item(c,p->first+index);if(!item){return 0;}
    copystr(out->source,item->filename,sizeof out->source);out->bytes=item->total;
    if(!bs_batch_save_name(c,p->first+index,name,sizeof name)){out->flags|=BS_PREFLIGHT_BLOCKED;return 1;}
    copystr(mapped,name,sizeof mapped);
    if(c->in_batch->tree){tail=strchr(name,'/');if(!tail || strlen(p->root)+strlen(tail)>=sizeof mapped){out->flags|=BS_PREFLIGHT_BLOCKED;return 1;}copystr(mapped,p->root,sizeof mapped);strcat(mapped,tail);}
    copystr(out->destination,mapped,sizeof out->destination);
    if(strcmp(out->source,mapped))out->flags|=BS_PREFLIGHT_RENAMED;
    for(tail=out->source;*tail;tail++)if((unsigned char)*tail>=128){out->flags|=BS_PREFLIGHT_UNICODE;break;}
    bs_local_capabilities(c,&caps);
    if(out->bytes>caps.max_receive_file || !preflight_join(p->folder,mapped,full,sizeof full) || strlen(full)>caps.path_bytes)out->flags|=BS_PREFLIGHT_BLOCKED;
    else{
        kind=preflight_kind(p->folder,mapped);
        if(kind<0)out->flags|=BS_PREFLIGHT_BLOCKED;
        else if(kind){
            size_t n=strlen(mapped);int directory=n && mapped[n-1]=='/';
            out->flags|=BS_PREFLIGHT_EXISTS;
            if((directory && kind!=2)||(!directory && kind!=1))out->flags|=BS_PREFLIGHT_BLOCKED;
            else if(!directory && !p->resume && p->policy==BS_CONFLICT_SKIP)out->flags|=BS_PREFLIGHT_SKIP;
        }
    }return 1;
}
int bs_preflight_begin(BSClient *c,const char *folder,int resume_existing){
    struct BSPreflight *p;char root[256],path[BS_PATH_MAX+1];const BSBatchItem *first;char *slash;
    if(!c || !c->status.awaiting_decision || !c->in_batch || !folder || !*folder ||
       strlen(folder)>BS_PATH_MAX-300 || bsp_path_kind(folder)!=2 || (resume_existing && !bs_batch_can_resume(c))){if(c)set_error(c,BS_ERR_INPUT,"Choose a safe destination for this current offer");{return 0;}}
    preflight_clear(c);p=(struct BSPreflight *)calloc(1,sizeof *p);if(!p){set_error(c,BS_ERR_INTERNAL,"Not enough memory for destination preview");{return 0;}}
    p->first=bs_batch_index(c);p->progress.total=(unsigned long)(bs_batch_count(c)-p->first);
    p->flags=(unsigned short *)calloc((size_t)p->progress.total,sizeof *p->flags);
    if(!p->flags){free(p);set_error(c,BS_ERR_INTERNAL,"Not enough memory for destination preview");{return 0;}}
    p->serial=c->transfer_serial;p->policy=c->conflict_policy;p->resume=resume_existing!=0;p->heartbeat=bsp_seconds();copystr(p->folder,folder,sizeof p->folder);c->preflight=p;
    if(c->in_batch->tree){
        first=bs_batch_item(c,0);if(!first)goto invalid;copystr(root,first->filename,sizeof root);slash=strchr(root,'/');if(!slash)goto invalid;*slash=0;
        if(resume_existing){if(!bs_suggest_name(root,0,p->root,sizeof p->root))goto invalid;}
        else {if(!bs_suggest_destination(folder,root,0,path,sizeof path))goto invalid;copystr(p->root,path+strlen(folder),sizeof p->root);if(p->root[0]=='/' || p->root[0]=='\\')memmove(p->root,p->root+1,strlen(p->root));}
    }
    notify(c,BS_EVENT_STATUS);return 1;
invalid:preflight_clear(c);set_error(c,BS_ERR_DESTINATION,"Cannot preview the destination folder safely");{return 0;}
}
static void preflight_tick(BSClient *c){
    struct BSPreflight *p;int budget=32;
    if(!c || !c->preflight)return;
    if(!preflight_valid(c)){preflight_clear(c);return;}p=c->preflight;
    if(p->progress.complete)return;
    if(p->policy!=c->conflict_policy){p->invalid=1;p->progress.blocked++;p->progress.complete=1;notify(c,BS_EVENT_STATUS);return;}
    while(budget-- && p->progress.checked<p->progress.total){
        BSPreflightItem item;unsigned long hash=2166136261UL;unsigned bit;const unsigned char *name;unsigned flags;
        if(!preflight_row(c,(int)p->progress.checked,&item)){p->progress.blocked++;p->invalid=1;p->progress.complete=1;break;}
        flags=item.flags;name=(const unsigned char *)item.destination;
        while(*name){if(*name=='/' && !name[1])break;hash=((hash^(unsigned long)tolower(*name))*16777619UL)&0xffffffffUL;name++;}
        bit=(unsigned)(hash&65535UL);
        if(p->seen[bit>>3]&(1U<<(bit&7)))flags|=BS_PREFLIGHT_COLLISION;
        p->seen[bit>>3]|=(unsigned char)(1U<<(bit&7));p->flags[p->progress.checked]=(unsigned short)flags;
        if(flags&BS_PREFLIGHT_RENAMED)p->progress.renamed++;
        if(flags&BS_PREFLIGHT_EXISTS)p->progress.existing++;
        if(flags&BS_PREFLIGHT_SKIP)p->progress.skipped++;
        if(flags&BS_PREFLIGHT_COLLISION)p->progress.possible_collisions++;
        if(flags&BS_PREFLIGHT_UNICODE)p->progress.unicode_names++;
        if(flags&BS_PREFLIGHT_BLOCKED)p->progress.blocked++;
        p->progress.checked++;
    }
    if(p->progress.checked==p->progress.total)p->progress.complete=1;
    /* Reuse the negotiated tree-preparation heartbeat while scanning. */
    if(c->in_batch->tree && !c->tx_count && bsp_seconds()-p->heartbeat>=2){frame(c,TREE_WAIT,NULL,0);p->heartbeat=bsp_seconds();c->decision_start=p->heartbeat;}
    notify(c,BS_EVENT_STATUS);
}
int bs_preflight_progress(const BSClient *c,BSPreflightProgress *out){
    if(!out){return 0;}memset(out,0,sizeof *out);if(!preflight_valid(c)){return 0;}*out=c->preflight->progress;return 1;
}
int bs_preflight_item(const BSClient *c,int index,BSPreflightItem *out){
    if(!out || !preflight_valid(c) || index<0 || (unsigned long)index>=c->preflight->progress.checked){return 0;}
    if(!preflight_row(c,index,out)){return 0;}out->flags|=c->preflight->flags[index];return 1;
}
static int preflight_accepts(BSClient *c,const char *folder,int resume_existing){
    struct BSPreflight *p=c->preflight;if(!p)return 1;
    if(!preflight_valid(c)||p->invalid||!p->progress.complete||p->progress.blocked||p->policy!=c->conflict_policy||p->resume!=(resume_existing!=0)||strcmp(p->folder,folder)){
        set_error(c,BS_ERR_DESTINATION,"Destination preview is incomplete or expired; review the current destination again");{return 0;}
    }return 1;
}

int bs_preflight_summary(const BSClient *c,char *out,size_t capacity){
 BSPreflightProgress p;char text[768];
 if(!out||!capacity){return 0;}out[0]=0;if(!bs_preflight_progress(c,&p)){return 0;}
 sprintf(text,"Destination preview: %lu / %lu entries checked%s\n%lu renamed; %lu existing; %lu skipped; %lu possible name/case collisions; %lu blocked.\nUnicode normalization may differ by volume. Original files are unchanged. Final paths are rechecked during receive.\nFile contents are transferred; resource forks, ACLs and unsupported metadata are not preserved. Negotiated metadata is checked per file.",p.checked,p.total,p.complete?"":" (checking)",p.renamed,p.existing,p.skipped,p.possible_collisions,p.blocked);
 if(strlen(text)>=capacity){return 0;}strcpy(out,text);return 1;
}
