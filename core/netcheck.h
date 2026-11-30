/* A bounded TCP reachability check, serviced by the ordinary event loop. */
static void network_check_finish(BSClient *c,const char *result,int state) {
    if(c->check_pending)bsp_close(c->check_socket);
    c->check_pending=0;c->check_state=state;copystr(c->check_result,result,sizeof c->check_result);
    notify(c,BS_EVENT_STATUS);
}
static int check_ipv4(const char *text){
    unsigned value;int count=0,digits;const char *start;
    if(!text || !*text)return 0;
    while(*text){start=text;value=0;digits=0;while(*text>='0' && *text<='9'){value=value*10+(unsigned)(*text++-'0');if(++digits>3 || value>255)return 0;}
        if(!digits || (digits>1 && *start=='0'))return 0;
        if(++count>4 || (count==1 && value>=224))return 0;
        if(!*text)return count==4;
        if(*text++!='.' || !*text)return 0;
    }return 0;
}
int bs_network_test(BSClient *c,const char *ip,unsigned short port){return bs_network_test_from(c,ip,port,NULL);}
int bs_network_test_from(BSClient *c,const char *ip,unsigned short port,const char *local_ipv4) {
    struct sockaddr_in address;int result;char entered[64],*colon,*end,*digit;unsigned long number;
    if(!c)return 0;
    if(c->check_pending){set_error(c,BS_ERR_BUSY,"A connection test is already running");return 0;}
    c->check_state=5;c->check_local[0]=c->check_target[0]=0;
    if(!ip || !*ip){
        if(c->status.peer_address[0]){ip=c->status.peer_address;if(!port)port=c->remote_port;}
        else if(c->peer_count){ip=c->peers[0].address;if(!port)port=c->peers[0].port;}
        else{set_error(c,BS_ERR_NETWORK,"Select a computer or enter an IPv4 address to test");return 0;}
    }
    if(strlen(ip)>=sizeof entered){set_error(c,BS_ERR_NETWORK,"Address is too long");return 0;}
    copystr(entered,ip,sizeof entered);colon=strchr(entered,':');
    if(colon){*colon++=0;for(digit=colon;*digit;digit++)if(*digit<'0' || *digit>'9'){set_error(c,BS_ERR_INPUT,"Enter a numeric port");return 0;}number=strtoul(colon,&end,10);if(!*colon || *end || !number || number>65535){set_error(c,BS_ERR_INPUT,"Enter a valid port");return 0;}port=(unsigned short)number;}
    ip=entered;
    if(!check_ipv4(ip)){set_error(c,BS_ERR_INPUT,"Enter four decimal IPv4 octets");return 0;}
    memset(&address,0,sizeof address);address.sin_family=AF_INET;
    address.sin_addr.s_addr=inet_addr(ip);address.sin_port=htons(port?port:BS_PORT);
    if(!address.sin_addr.s_addr || address.sin_addr.s_addr==INADDR_NONE){set_error(c,BS_ERR_NETWORK,"Enter a valid IPv4 address");return 0;}
    c->check_socket=socket(AF_INET,SOCK_STREAM,0);
    if(c->check_socket==BS_INVALID_SOCKET){set_error(c,BS_ERR_NETWORK,"Cannot create test socket");return 0;}
    if(bsp_nonblock(c->check_socket)<0){bsp_close(c->check_socket);set_error(c,BS_ERR_NETWORK,"Cannot configure test socket");return 0;}
    if(!local_ipv4)local_ipv4=c->config.bind_address;
    if(*local_ipv4 && strcmp(local_ipv4,"0.0.0.0")){
        struct sockaddr_in local;memset(&local,0,sizeof local);local.sin_family=AF_INET;
        if(!check_ipv4(local_ipv4)){bsp_close(c->check_socket);set_error(c,BS_ERR_INPUT,"Choose a valid local IPv4 interface");return 0;}
        local.sin_addr.s_addr=inet_addr(local_ipv4);
        if(bind(c->check_socket,(struct sockaddr *)&local,sizeof local)<0){bsp_close(c->check_socket);set_error(c,BS_ERR_NETWORK,"The selected local IPv4 interface is unavailable");return 0;}
    }
    c->check_pending=1;c->check_state=1;c->check_start=bsp_seconds();
    sprintf(c->check_target,"%.47s:%u",ip,port?port:BS_PORT);
    sprintf(c->check_result,"Testing TCP %.47s:%u...",ip,port?port:BS_PORT);
    result=connect(c->check_socket,(struct sockaddr *)&address,sizeof address);
    if(result<0 && !
#ifdef BS_OPENSSL
       bsp_network_wouldblock()
#else
       bsp_wouldblock()
#endif
    ){network_check_finish(c,"TCP connection failed: check the address, listener and firewall",3);return 1;}
    notify(c,BS_EVENT_STATUS);return 1;
}
static void network_check_tick(BSClient *c) {
    int result;if(!c->check_pending)return;
    result=bsp_connected(c->check_socket);
    if(result>0){
#if !defined(BS_DOS) && !defined(BS_ATARI)
        struct sockaddr_in address;BSSockLen size=sizeof address;
        if(!getsockname(c->check_socket,(struct sockaddr *)&address,&size))
            copystr(c->check_local,inet_ntoa(address.sin_addr),sizeof c->check_local);
#endif
        network_check_finish(c,"TCP reachable. No file sent. Discovery and encryption are checked during normal transfers.",2);
    }else if(result<0)network_check_finish(c,"TCP connection refused or unreachable",3);
    else if(bsp_seconds()-c->check_start>=6)network_check_finish(c,"TCP check timed out: check address, firewall and network route",4);
}
