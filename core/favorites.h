/* Two checksummed slots retain the last committed local address book. */
#define FAVORITE_BYTES (20+BS_FAVORITE_MAX*180)
struct BSFavorites {char store[BS_PATH_MAX+1];BSPeer item[BS_FAVORITE_MAX];int count;unsigned long sequence;};
static int favorite_label(const char *s,size_t capacity){size_t i;for(i=0;i<capacity;i++){unsigned char ch=(unsigned char)s[i];if(!ch)return 1;if(ch<32 || ch==127){return 0;}}{return 0;}}
static int favorite_valid(const BSPeer *p){int i;
 if(!p || !favorite_label(p->name,sizeof p->name) || !p->name[0] || !favorite_label(p->platform,sizeof p->platform) || !memchr(p->address,0,sizeof p->address) || !check_ipv4(p->address) || !inet_addr(p->address) || inet_addr(p->address)==INADDR_NONE || !p->port){return 0;}
 if(!p->id[0])return 1;
 for(i=0;i<32;i++)if(!isxdigit((unsigned char)p->id[i])){return 0;}
 return p->id[32]==0;
}
static int favorite_matches(const BSClient *c,const char *id,const char *ip,unsigned short port){int i;
 if(!c || !c->favorites || !id || !*id){return 0;}
 for(i=0;i<c->favorites->count;i++){const BSPeer *p=&c->favorites->item[i];if(!strcmp(id,p->id)&&!strcmp(ip,p->address)&&port==p->port)return 1;}{return 0;}
}
int bs_favorite_count(const BSClient *c){return c&&c->favorites?c->favorites->count:0;}
int bs_favorite_item(const BSClient *c,int index,BSPeer *out){if(!out || index<0 || index>=bs_favorite_count(c)){return 0;}*out=c->favorites->item[index];return 1;}
static int favorites_read(const unsigned char *record,struct BSFavorites *value){int i,count;
 if(memcmp(record,"BSF1",4) || !get32(record+4) || get32(record+8)!=bs_crc32(0,record+12,FAVORITE_BYTES-12)){return 0;}
 if(get16(record+12)>BS_FAVORITE_MAX){return 0;}count=(int)get16(record+12);
 for(i=0;i<count;i++){const unsigned char *p=record+20+i*180;BSPeer item;memset(&item,0,sizeof item);
  memcpy(item.id,p,33);memcpy(item.name,p+33,64);memcpy(item.platform,p+97,32);memcpy(item.address,p+129,48);item.port=get16(p+177);
  if(!favorite_valid(&item)){return 0;}value->item[i]=item;
 }value->count=count;value->sequence=get32(record+4);return 1;
}
int bs_favorites_configure(BSClient *c,const char *store){FILE *file;struct BSFavorites *value,*candidate;unsigned char *record;int slot,found=0,kind;
 if(!c || !store || !*store || strlen(store)>BS_PATH_MAX){return 0;}
 kind=bsp_path_kind(store);if(kind && kind!=1){return 0;}
 value=(struct BSFavorites *)calloc(1,sizeof *value);candidate=(struct BSFavorites *)calloc(1,sizeof *candidate);record=(unsigned char *)malloc(FAVORITE_BYTES);
 if(!value||!candidate||!record){free(value);free(candidate);free(record);{return 0;}}
 file=bsp_open_file(store,"rb");
 if(file){for(slot=0;slot<2;slot++){if(fread(record,FAVORITE_BYTES,1,file)!=1)break;if(favorites_read(record,candidate)&&(!found||candidate->sequence>value->sequence)){*value=*candidate;found=1;}}fclose(file);}
 free(record);free(candidate);
 if(kind && !found){free(value);set_error(c,BS_ERR_INPUT,"Favorites store is damaged or unrecognized; it was preserved");{return 0;}}
 copystr(value->store,store,sizeof value->store);free(c->favorites);c->favorites=value;return 1;
}
static int favorites_unchanged(FILE *file,unsigned long sequence){
 unsigned char *record=(unsigned char *)malloc(FAVORITE_BYTES);int slot,found=0,okay=1;
 if(!record){return 0;}
 for(slot=0;slot<2;slot++){
  unsigned long n;
  if(fread(record,FAVORITE_BYTES,1,file)!=1)break;
  n=get32(record+4);
  if(memcmp(record,"BSF1",4)||!n||get32(record+8)!=bs_crc32(0,record+12,FAVORITE_BYTES-12))continue;
  if(n>sequence)okay=0;
  if(n==sequence)found=1;
 }
 free(record);return found&&okay;
}
static int favorites_save(BSClient *c){struct BSFavorites *f=c->favorites;unsigned char *record;FILE *file;unsigned long sequence;int i,okay;
 if(!f || f->sequence==0xffffffffUL){return 0;}
 record=(unsigned char *)calloc(1,FAVORITE_BYTES);if(!record){return 0;}
 sequence=f->sequence+1;memcpy(record,"BSF1",4);put32(record+4,sequence);put16(record+12,(unsigned short)f->count);
 for(i=0;i<f->count;i++){unsigned char *p=record+20+i*180;BSPeer *item=&f->item[i];memcpy(p,item->id,33);memcpy(p+33,item->name,64);memcpy(p+97,item->platform,32);memcpy(p+129,item->address,48);put16(p+177,item->port);}
 put32(record+8,bs_crc32(0,record+12,FAVORITE_BYTES-12));
 file=bsp_open_file(f->store,f->sequence?"r+b":"wbx");if(!file){free(record);{return 0;}}
 okay=(!f->sequence||favorites_unchanged(file,f->sequence))&&!fseek(file,(long)(sequence&1)*(long)FAVORITE_BYTES,SEEK_SET)&&fwrite(record,FAVORITE_BYTES,1,file)==1&&!fflush(file);
 if(fclose(file)){okay=0;}free(record);if(okay)f->sequence=sequence;return okay;
}
int bs_favorite_put(BSClient *c,const BSPeer *item){int i,index;BSPeer previous;struct BSFavorites *f;
 if(!c || !(f=c->favorites) || !favorite_valid(item)){if(c)set_error(c,BS_ERR_INPUT,"Enter a name, decimal IPv4 address and valid port for this favorite");{return 0;}}
 index=f->count;for(i=0;i<f->count;i++)if(f->item[i].port==item->port&&!strcmp(f->item[i].address,item->address)){index=i;break;}
 if(index==BS_FAVORITE_MAX){set_error(c,BS_ERR_LIMIT,"The favorites list is full; remove an entry first");{return 0;}}
 previous=f->item[index];memset(&f->item[index],0,sizeof(BSPeer));copystr(f->item[index].id,item->id,33);copystr(f->item[index].name,item->name,64);copystr(f->item[index].platform,item->platform,32);copystr(f->item[index].address,item->address,48);f->item[index].port=item->port;if(index==f->count)f->count++;
 if(!favorites_save(c)){f->item[index]=previous;if(index==f->count-1&&!previous.name[0])f->count--;set_error(c,BS_ERR_STORAGE,"Could not save favorites; the previous list is retained");{return 0;}}
 notify(c,BS_EVENT_PEERS);return 1;
}
int bs_favorite_remove(BSClient *c,int index){struct BSFavorites *f;BSPeer previous;int i;
 if(!c || !(f=c->favorites) || index<0 || index>=f->count){return 0;}
 previous=f->item[index];for(i=index;i+1<f->count;i++)f->item[i]=f->item[i+1];memset(&f->item[--f->count],0,sizeof(BSPeer));
 if(!favorites_save(c)){for(i=f->count;i>index;i--)f->item[i]=f->item[i-1];f->item[index]=previous;f->count++;set_error(c,BS_ERR_STORAGE,"Could not remove favorite; the previous list is retained");{return 0;}}
 notify(c,BS_EVENT_PEERS);return 1;
}
int bs_queue_favorite(BSClient *c,int index,const char *path){BSPeer item;if(!bs_favorite_item(c,index,&item)){return 0;}return item.id[0]?bs_queue_peer_address(c,item.id,item.address,item.port,path):bs_queue_address(c,item.address,item.port,path);}
