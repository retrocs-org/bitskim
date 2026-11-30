/* Minimal legacy BSK1 framing shared by the classic Mac prototype and tests. */
#include <stddef.h>
#include <string.h>
#define CLASSIC_CHUNK 4096
static unsigned long classic_get32(const unsigned char *p){return ((unsigned long)p[0]<<24)|((unsigned long)p[1]<<16)|((unsigned long)p[2]<<8)|p[3];}
static void classic_put32(unsigned char *p,unsigned long n){p[0]=(unsigned char)(n>>24);p[1]=(unsigned char)(n>>16);p[2]=(unsigned char)(n>>8);p[3]=(unsigned char)n;}
static unsigned long classic_crc(unsigned long crc,const unsigned char *p,size_t n){size_t i;int b;crc^=0xffffffffUL;for(i=0;i<n;i++){crc^=p[i];for(b=0;b<8;b++)crc=(crc>>1)^((crc&1)?0xedb88320UL:0);}return (crc^0xffffffffUL)&0xffffffffUL;}
static int classic_name(const char *s){size_t i,n=strlen(s);if(!n||n>31||!strcmp(s,".")||!strcmp(s,".."))return 0;for(i=0;i<n;i++)if((unsigned char)s[i]<32||(unsigned char)s[i]>126||s[i]==':'||s[i]=='/'||s[i]=='\\')return 0;return 1;}
static int classic_header(const unsigned char *p,int *kind,unsigned long *size){if(memcmp(p,"BSK1",4)||p[4]||p[6]||p[7]||p[5]<1||p[5]>9)return 0;*kind=p[5];*size=classic_get32(p+8);return *size<=CLASSIC_CHUNK;}
static int classic_offer(const unsigned char *p,unsigned long n,char name[32],unsigned long *size){unsigned count;if(n<11||classic_get32(p))return 0;*size=classic_get32(p+4);count=((unsigned)p[8]<<8)|p[9];if(*size>2147483647UL||!count||count>31||n!=10+count||memchr(p+10,0,count))return 0;memcpy(name,p+10,count);name[count]=0;return classic_name(name);}
