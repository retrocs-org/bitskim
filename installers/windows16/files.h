/* BitSkim-owned install files only. No wildcards, shell commands or tree removal. */
#include <stdio.h>
#include <string.h>
#include <stdlib.h>
#include <ctype.h>
#include <sys/stat.h>
#ifdef BS_INSTALLER_HOST_TEST
#include <unistd.h>
#else
#include <direct.h>
#endif
#define OWNED_COUNT 6
static const char *owned_names[OWNED_COUNT]={"BITSKIM.EXE","SETUP.EXE","REMOVE.EXE","README.TXT","LICENSE.TXT","NOTICES.TXT"};
typedef struct {unsigned long size,crc;} InstalledFile;
static int install_join(const char *root,const char *name,char *out){
    size_t n=strlen(root);if(!n || n+strlen(name)+2>=128)return 0;
    strcpy(out,root);if(root[n-1]!='\\')strcat(out,"\\");strcat(out,name);return 1;
}
static int install_root(char *root){
    size_t n=strlen(root);int base=0,ext=-1;const unsigned char *p;
    if(n>3 && root[n-1]=='\\')root[--n]=0;
    if(n<4 || n>100 || !isalpha((unsigned char)root[0]) || root[1]!=':' || root[2]!='\\')return 0;
    for(p=(unsigned char *)root+3;*p;p++){
        if(*p=='\\'){if(!base || (ext==0))return 0;base=0;ext=-1;continue;}
        if(*p=='.'){if(!base || ext>=0)return 0;ext=0;continue;}
        if(!((*p>='a'&&*p<='z')||(*p>='A'&&*p<='Z')||(*p>='0'&&*p<='9')||*p=='_'||*p=='-'||*p=='~'))return 0;
        if(ext>=0){if(++ext>3)return 0;}else if(++base>8)return 0;
    }return base && ext!=0;
}
static int install_kind(const char *path){struct stat st;if(stat(path,&st))return 0;return (st.st_mode&S_IFMT)==S_IFREG?1:(st.st_mode&S_IFMT)==S_IFDIR?2:-1;}
static unsigned long install_crc(unsigned long crc,const unsigned char *bytes,unsigned length){
    unsigned i;int bit;crc^=0xffffffffUL;for(i=0;i<length;i++){crc^=bytes[i];for(bit=0;bit<8;bit++)crc=(crc>>1)^((crc&1)?0xedb88320UL:0);}return crc^0xffffffffUL;
}
static int install_hash(const char *path,InstalledFile *value){
    FILE *file;unsigned char bytes[2048];size_t n;InstalledFile result;
    if(install_kind(path)!=1 || !(file=fopen(path,"rb")))return 0;result.size=result.crc=0;
    while((n=fread(bytes,1,sizeof bytes,file))!=0){if(result.size>16777216UL-(unsigned long)n){fclose(file);return 0;}result.size+=(unsigned long)n;result.crc=install_crc(result.crc,bytes,(unsigned)n);}
    if(ferror(file)){fclose(file);return 0;}if(fclose(file))return 0;*value=result;return 1;
}
static int install_matches(const char *path,const InstalledFile *expected){InstalledFile actual;return install_hash(path,&actual)&&actual.size==expected->size&&actual.crc==expected->crc;}
static int install_manifest(const char *root,InstalledFile *files){
    char path[128],line[80],name[13],version[24];int i,ch;FILE *file;
    if(!install_join(root,"INSTALL.DAT",path) || !(file=fopen(path,"r")))return 0;
    if(!fgets(line,sizeof line,file) || strcmp(line,"BitSkim-Win16-1\n") || !fgets(line,sizeof line,file) || sscanf(line,"Version %23s",version)!=1){fclose(file);return 0;}
    for(i=0;i<OWNED_COUNT;i++){
        if(!fgets(line,sizeof line,file)||sscanf(line,"%12s %lu %lx",name,&files[i].size,&files[i].crc)!=3||strcmp(name,owned_names[i])||files[i].size>16777216UL){fclose(file);return 0;}
    }
    while((ch=fgetc(file))!=EOF)if(!isspace(ch)){fclose(file);return 0;}
    fclose(file);return 1;
}
