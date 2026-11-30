/* DOS helper runs after the native Win16 setup/uninstaller exits, so its
   discardable code image is no longer locked. Safe to delete this DOS image last. */
#include "files.h"
#include "version.h"
int main(int argc,char **argv){
    char root[128],path[128],*slash;InstalledFile files[OWNED_COUNT];int i,kept=0,confirmed=0;
    puts("BitSkim " INSTALL_VERSION " - remove installed program files");
    if(argc>1){if(strlen(argv[1])>=sizeof root)return 1;strcpy(root,argv[1]);}
    else {if(strlen(argv[0])>=sizeof root)return 1;strcpy(root,argv[0]);slash=strrchr(root,'\\');if(slash)*slash=0;else if(!getcwd(root,sizeof root))return 1;}
    if(argc>2 && !strcmp(argv[2],"/CONFIRMED"))confirmed=1;
    if(!install_root(root)||!install_manifest(root,files)){puts("No valid BitSkim ownership manifest in this folder; nothing removed.");return 1;}
    printf("Folder: %s\nChanged files, settings and received files are kept.\n",root);
    if(!confirmed){char answer[16];printf("Remove matching BitSkim program files? Type YES: ");if(!fgets(answer,sizeof answer,stdin)||strcmp(answer,"YES\n"))return 1;}
    /* Validate the complete manifest before the first deletion. */
    for(i=0;i<OWNED_COUNT;i++){
        if(i==2)continue;
        if(!install_join(root,owned_names[i],path)){kept++;continue;}
        if(!install_kind(path))continue;
        if(!install_matches(path,&files[i]) || remove(path)){printf("Kept changed or locked file: %s\n",owned_names[i]);kept++;}
    }
    if(!kept){
        install_join(root,"REMOVE.EXE",path);
        if(!install_matches(path,&files[2]) || remove(path)){puts("Kept removal helper (changed or locked).");return 1;}
        install_join(root,"INSTALL.DAT",path);if(remove(path)){puts("Kept ownership manifest (locked).");return 1;}
        if(rmdir(root))puts("Program files removed. Other files or settings keep the folder in place.");else puts("BitSkim removed.");
    }else puts("Some files were kept. The ownership manifest and removal helper remain for review.");
    return kept?1:0;
}
