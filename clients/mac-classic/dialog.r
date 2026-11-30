#include "Dialogs.r"
#include "Processes.r"
resource 'DLOG' (128) {{40,40,320,600},dBoxProc,visible,noGoAway,0,128,"BitSkim Classic",centerMainScreen};
resource 'DITL' (128) {{
 {235,16,260,120},Button {enabled,"Send file..."};
 {235,130,260,240},Button {enabled,"Receive file..."};
 {235,440,260,540},Button {enabled,"Quit"};
 {62,16,86,540},EditText {enabled,"192.168.1.20"};
 {235,260,260,420},Button {enabled,"Cancel transfer"};
 {105,16,205,540},StaticText {enabled,"Starting BitSkim..."};
 {14,16,48,540},StaticText {enabled,"BitSkim 0.3 - PowerPC Mac OS 8/9 prototype\nReceiver IPv4 address (TCP 46440):"};
}};
resource 'SIZE' (-1) {reserved,acceptSuspendResumeEvents,reserved,canBackground,doesActivateOnFGSwitch,backgroundAndForeground,dontGetFrontClicks,ignoreChildDiedEvents,is32BitCompatible,notHighLevelEventAware,onlyLocalHLEvents,notStationeryAware,dontUseTextEditServices,reserved,reserved,reserved,768*1024,768*1024};
