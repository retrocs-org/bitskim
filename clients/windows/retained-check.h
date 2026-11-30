/* Native Windows ownership and changed-after-review cleanup acceptance. */
static int retained_fixture(const char *root,const char *name,int owned,int malformed) {
    char part[BS_PATH_MAX+1],meta[BS_PATH_MAX+1];unsigned char header[54];FILE *file;int okay;
    snprintf(part,sizeof part,"%s/%.32s.bsk-part",root,name);
    snprintf(meta,sizeof meta,"%s/%.32s.bsk-resume",root,name);
    memset(header,0,sizeof header);memcpy(header,"BSRSM01",8);memset(header+8,'a',32);
    header[43]=100;header[45]=8;memcpy(header+46,"item.bin",8);
    if(malformed)header[0]='?';
    file=bsp_create_file(part);if(!file)return 0;
    okay=fputs("synthetic partial",file)>=0 && (!owned || bsp_checkpoint_mark(file));
    if(fclose(file))okay=0;
    file=bsp_create_file(meta);if(!file)return 0;
    if(fwrite(header,1,sizeof header,file)!=sizeof header)okay=0;
    if(fclose(file))okay=0;
    return okay;
}
static void retained_check(BSClient *client,const char *folder) {
    char root[BS_PATH_MAX-80],path[BS_PATH_MAX+1];FILE *file;int okay,i,phase;
    unsigned long serial,size;BSRetainedItem item;
    const char *names[]={"owned","changed","unmarked","malformed"};
    if(strlen(folder)>sizeof root-16){check(0,"private retained review path fits");return;}
    strcpy(root,folder);strcat(root,"/RetainedReview");
    okay=bsp_mkdir(root);
    okay=retained_fixture(root,"owned",1,0) && okay;
    okay=retained_fixture(root,"changed",1,0) && okay;
    okay=retained_fixture(root,"unmarked",0,0) && okay;
    okay=retained_fixture(root,"malformed",1,1) && okay;
    snprintf(path,sizeof path,"%s/final.bin",root);file=bsp_create_file(path);
    if(file){fputs("verified final sentinel",file);fclose(file);}else okay=0;
    serial=bs_retained_scan(client,root);phase=bs_retained_phase(client);
    for(i=0;i<100 && phase==1;i++)phase=bs_retained_step(client);
    check(okay && serial && phase==2 && bs_retained_count(client)==2,
          "retained review lists only owned valid checkpoint pairs");
    check(!bs_retained_remove(client,serial+1),"retained cleanup refuses an unreviewed serial");
    snprintf(path,sizeof path,"%s/changed.bsk-part",root);file=bsp_open_file(path,"ab");
    if(file){fputs("changed after review",file);fclose(file);}else okay=0;
    okay=bs_retained_remove(client,serial) && okay;phase=bs_retained_phase(client);
    for(i=0;i<100 && phase==3;i++)phase=bs_retained_step(client);
    check(okay && phase==4,"retained cleanup completes without touching a changed checkpoint");
    for(i=0;i<bs_retained_count(client);i++) {
        if(bs_retained_item(client,i,&item))
            check(item.removed==(!strcmp(item.path,"owned")?1:-1),"native file identity is rechecked at cleanup");
    }
    snprintf(path,sizeof path,"%s/owned.bsk-part",root);okay=bsp_path_kind(path)==0;
    snprintf(path,sizeof path,"%s/owned.bsk-resume",root);okay=okay && bsp_path_kind(path)==0;
    check(okay,"confirmed owned pair is removed on native Windows filesystem");
    for(i=1;i<4;i++) {
        snprintf(path,sizeof path,"%s/%.32s.bsk-part",root,names[i]);okay=bsp_size(path,&size);
        snprintf(path,sizeof path,"%s/%.32s.bsk-resume",root,names[i]);okay=okay && bsp_size(path,&size);
        check(okay,"changed, unmarked and malformed pairs are preserved");
    }
    snprintf(path,sizeof path,"%s/final.bin",root);file=bsp_open_file(path,"rb");
    {char data[32]={0};okay=file && fread(data,1,31,file)==23 && !strcmp(data,"verified final sentinel");if(file)fclose(file);}
    check(okay,"retained cleanup preserves completed file bytes");
    bs_retained_close(client);
    for(i=0;i<4;i++) {
        snprintf(path,sizeof path,"%s/%.32s.bsk-part",root,names[i]);bsp_remove_file(path);
        snprintf(path,sizeof path,"%s/%.32s.bsk-resume",root,names[i]);bsp_remove_file(path);
    }
    snprintf(path,sizeof path,"%s/final.bin",root);bsp_remove_file(path);remove_directory(root);
}
