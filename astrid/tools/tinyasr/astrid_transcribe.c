/* ASTRID adapter for the public tinyasr C interface. Output is decoder JSON
   (timestamps in seconds), never a guessed transcript. No sockets or subprocess. */
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <stdint.h>
#include "tinyasr.h"
#ifdef _WIN32
#include <io.h>
#include <fcntl.h>
#endif
static void drain(tinyasr_file *f,int *first) {
    const char *part;
    while ((part=tinyasr_file_next(f))!=NULL) {
        if (!*first) fputc(',',stdout);
        fputs(part,stdout);*first=0;
    }
}
static int stream_input(char **argv){
    char err[512]={0};float buf[96000];unsigned char h[4];int ok=0;
#ifdef _WIN32
    _setmode(_fileno(stdin), _O_BINARY);
#endif
    tinyasr_models *m=tinyasr_load_file(argv[2],argv[3],err,sizeof err);
    if(!m)return 4;
    tinyasr_set_threads(m,2);
    tinyasr_session *s=tinyasr_session_new(m,"ru",NULL,4,0,err,sizeof err);
    if(!s){tinyasr_free(m);return 5;}
    puts("{\"type\":\"ready\"}");fflush(stdout);
    while(1){
        size_t got=fread(h,1,4,stdin);
        if(!got && feof(stdin)){ok=1;break;}
        if(got!=4)break;
        uint32_t n=(uint32_t)h[0]|((uint32_t)h[1]<<8)|((uint32_t)h[2]<<16)|((uint32_t)h[3]<<24);
        if(!n || n%4 || n>sizeof(buf) || fread(buf,1,n,stdin)!=n)break;
        const char *j=tinyasr_session_push(s,buf,n/4);
        if(!j)break;
        printf("{\"type\":\"events\",\"events\":%s}\n",j);fflush(stdout);
    }
    if(ok){
        const char *j=tinyasr_session_finish(s);
        if(!j)ok=0;
        else {printf("{\"type\":\"final-events\",\"events\":%s}\n",j);fflush(stdout);}
    }
    tinyasr_session_free(s);tinyasr_free(m);return ok?0:8;
}
int main(int argc,char **argv){
    if(argc==6 && !strcmp(argv[1],"--stream") && !strcmp(argv[4],"ru") && !strcmp(argv[5],"4"))return stream_input(argv);
    char err[512]={0}; float buf[8000];size_t n,total=0;int first=1,failed=0;
    if(argc!=7 || strcmp(argv[4],"ru") || strcmp(argv[6],"4"))return 2;
    FILE *source=fopen(argv[5],"rb");if(!source)return 3;
    tinyasr_models *m=tinyasr_load_file(argv[1],argv[2],err,sizeof err);
    if(!m){fclose(source);return 4;}
    tinyasr_set_threads(m,2);
    if(!tinyasr_set_para_file(m,argv[3],err,sizeof err)){fclose(source);tinyasr_free(m);return 5;}
    tinyasr_file *f=tinyasr_file_new(m,"ru",4,err,sizeof err);
    if(!f){fclose(source);tinyasr_free(m);return 6;}
    fputs("{\"wordGroups\":[",stdout);
    while((n=fread(buf,sizeof(float),8000,source))>0){
        total+=n;if(total>16000u*60u){failed=1;break;}
        tinyasr_file_push(f,buf,n);drain(f,&first);
    }
    if(ferror(source))failed=1;
    if(!failed){tinyasr_file_finish(f);drain(f,&first);}
    fputs("]}\n",stdout);tinyasr_file_free(f);tinyasr_free(m);fclose(source);
    return failed?7:0;
}
