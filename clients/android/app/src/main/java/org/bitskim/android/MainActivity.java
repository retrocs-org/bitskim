package org.bitskim.android;

import android.Manifest;
import android.app.*;
import android.content.*;
import android.content.pm.PackageManager;
import android.content.res.ColorStateList;
import android.graphics.Color;
import android.net.Uri;
import android.net.wifi.WifiManager;
import android.os.*;
import android.view.*;
import android.widget.*;
import androidx.core.content.FileProvider;
import com.journeyapps.barcodescanner.ScanContract;
import com.journeyapps.barcodescanner.ScanOptions;
import com.google.zxing.BarcodeFormat;
import com.google.zxing.qrcode.QRCodeWriter;
import org.json.*;
import java.io.*;
import java.util.*;

public final class MainActivity extends Activity implements ClientService.Listener {
    private TextView offerPreviewRows,offerPreviewSummary;private CheckBox offerRecovery;private int offerPage;private String offerPreviewKey="";
    private static final String LOCAL_NETWORK="android.permission.ACCESS_LOCAL_NETWORK";
    private ClientService client;
    private LinearLayout root,body,peerRows;
    private TextView status,details,diagnostics,pairing;
    private ProgressBar progress,overall;
    private AlertDialog offerDialog,fileDialog,retainedDialog;
    private TextView retainedReport,retainedList;
    private long retainedLoadedSerial;
    private int retainedLoadedPhase;
    private boolean retainedListReady;

    private Dialog reviewDialog;
    private long offeredSerial;
    private String peerKey="",addressDraft="",pendingKey="",deferredError="";
    private int tab,base,surface,text,muted,accent;
    private boolean pickerOpen,importing,permissionRequested,started;
    private File receivedFolder,exportSource;
    private InputPolicy.Target target;
    private List<File> forwarding=new ArrayList<>();
    private WifiManager.MulticastLock multicast;
    private final Handler ui=new Handler(Looper.getMainLooper());

    @Override public void onCreate(Bundle state) {
        super.onCreate(state);client=ClientService.shared(this);client.attach(this);receivedFolder=client.received;
        if(state!=null){tab=state.getInt("tab",0);addressDraft=state.getString("address","");}
        render();handleSharedIntent(getIntent());
    }
    @Override protected void onSaveInstanceState(Bundle state){super.onSaveInstanceState(state);state.putInt("tab",tab);state.putString("address",addressDraft);}
    @Override public void onConfigurationChanged(android.content.res.Configuration config){super.onConfigurationChanged(config);render();}
    @Override protected void onStart(){super.onStart();started=true;client.foreground=true;render();ensureNetwork(false);ensureNotifications(false);if(!deferredError.isEmpty()){String message=deferredError;deferredError="";error(message);}}
    @Override protected void onStop(){started=false;client.foreground=false;if(!pickerOpen){dismissDialogs();offeredSerial=0;client.leaveForeground();releaseMulticast();}super.onStop();}
    @Override protected void onDestroy(){client.detach(this);releaseMulticast();super.onDestroy();}
    @Override protected void onNewIntent(Intent intent){super.onNewIntent(intent);setIntent(intent);handleSharedIntent(intent);}
    private boolean networkAllowed(){return Build.VERSION.SDK_INT<37||checkSelfPermission(LOCAL_NETWORK)==PackageManager.PERMISSION_GRANTED;}
    private void ensureNetwork(boolean explicit){
        if(networkAllowed()){client.start();acquireMulticast();}
        else if(explicit||!permissionRequested){permissionRequested=true;requestPermissions(new String[]{LOCAL_NETWORK},41);}
    }
    @Override public void onRequestPermissionsResult(int code,String[] permissions,int[] results){super.onRequestPermissionsResult(code,permissions,results);if(code==42){client.preferences.edit().putBoolean("backgroundTransfers",results.length>0&&results[0]==PackageManager.PERMISSION_GRANTED).apply();render();return;}if(code==41){if(networkAllowed()){client.start();acquireMulticast();ensureNotifications(false);}else error("Local network access is needed to discover clients and transfer files. Files can still be selected locally.");render();}}
    private void ensureNotifications(boolean explicit){
        if(Build.VERSION.SDK_INT<33)return;
        if(checkSelfPermission(Manifest.permission.POST_NOTIFICATIONS)==PackageManager.PERMISSION_GRANTED)return;
        if(explicit||(!client.preferences.getBoolean("askedNotifications",false)&&networkAllowed())){client.preferences.edit().putBoolean("askedNotifications",true).apply();requestPermissions(new String[]{Manifest.permission.POST_NOTIFICATIONS},42);}
    }
    private void acquireMulticast(){
        if(!BuildConfig.DISCOVERY||multicast!=null)return;
        try{WifiManager wifi=(WifiManager)getApplicationContext().getSystemService(WIFI_SERVICE);if(wifi!=null){multicast=wifi.createMulticastLock("BitSkim discovery");multicast.setReferenceCounted(false);multicast.acquire();}}catch(SecurityException e){error("Wi-Fi discovery lock unavailable. Manual connections remain available.");}
    }
    private void releaseMulticast(){if(multicast!=null){if(multicast.isHeld())multicast.release();multicast=null;}}
    private void dismissDialogs(){if(retainedDialog!=null){retainedDialog.dismiss();retainedDialog=null;}if(fileDialog!=null){fileDialog.dismiss();fileDialog=null;}if(offerDialog!=null){offerDialog.dismiss();offerDialog=null;}if(reviewDialog!=null){reviewDialog.dismiss();reviewDialog=null;}}
    private int dp(int value){return Math.round(value*getResources().getDisplayMetrics().density);}
    private TextView label(String value,int size,int color){TextView view=new TextView(this);view.setText(value);view.setTextSize(size);view.setTextColor(color);view.setPadding(dp(10),dp(8),dp(10),dp(8));return view;}
    private Button button(String title,Runnable action){Button view=new Button(this);view.setText(title);view.setAllCaps(false);view.setTextColor(accent);view.setBackgroundTintList(ColorStateList.valueOf(surface));view.setMinHeight(dp(48));view.setOnClickListener(v->action.run());return view;}
    private EditText input(String hint){EditText view=new EditText(this);view.setHint(hint);view.setTextColor(text);view.setHintTextColor(muted);view.setSingleLine(true);view.setPadding(dp(12),dp(10),dp(12),dp(10));return view;}
    private void section(String name){body.addView(label(name,19,text));}
    private void loadTheme(){
        String id=client.preferences.getString("theme","mocha");if(id.equals("system"))id=(getResources().getConfiguration().uiMode&android.content.res.Configuration.UI_MODE_NIGHT_MASK)==android.content.res.Configuration.UI_MODE_NIGHT_YES?"mocha":"latte";
        try(InputStream in=getAssets().open("palettes.json")){JSONArray palettes=new JSONArray(readText(in));JSONObject chosen=palettes.getJSONObject(3);for(int i=0;i<palettes.length();i++)if(palettes.getJSONObject(i).getString("id").equals(id))chosen=palettes.getJSONObject(i);base=Color.parseColor("#"+chosen.getString("base"));surface=Color.parseColor("#"+chosen.getString("surface"));text=Color.parseColor("#"+chosen.getString("text"));muted=Color.parseColor("#"+chosen.getString("muted"));accent=Color.parseColor("#"+chosen.getString("accent"));}
        catch(Exception e){base=0xff1e1e2e;surface=0xff313244;text=0xffcdd6f4;muted=0xffbac2de;accent=0xffcba6f7;}
    }
    private void render(){
        loadTheme();setTheme((Color.red(base)+Color.green(base)+Color.blue(base))>500?android.R.style.Theme_Material_Light_NoActionBar:android.R.style.Theme_Material_NoActionBar);peerKey="";peerRows=null;status=null;details=null;diagnostics=null;pairing=null;progress=null;overall=null;
        root=new LinearLayout(this);root.setOrientation(LinearLayout.VERTICAL);root.setBackgroundColor(base);root.setPadding(dp(12),0,dp(12),0);
        root.setOnApplyWindowInsetsListener((view,insets)->{if(Build.VERSION.SDK_INT>=30){android.graphics.Insets edges=insets.getInsets(WindowInsets.Type.systemBars());view.setPadding(dp(12)+edges.left,edges.top,dp(12)+edges.right,edges.bottom);}else view.setPadding(dp(12),insets.getSystemWindowInsetTop(),dp(12),insets.getSystemWindowInsetBottom());return insets;});
        root.addView(label("BitSkim "+BuildConfig.VERSION_NAME+" · Experimental",23,text));
        ScrollView scroll=new ScrollView(this);scroll.setFillViewport(true);body=new LinearLayout(this);body.setOrientation(LinearLayout.VERTICAL);scroll.addView(body);root.addView(scroll,new LinearLayout.LayoutParams(-1,0,1));
        String[] tabs={"Clients","Files","Received","Settings"};LinearLayout bar=new LinearLayout(this);for(int i=0;i<tabs.length;i++){final int next=i;Button b=button(tabs[i],()->{tab=next;render();});if(i==tab)b.setTextColor(text);bar.addView(b,new LinearLayout.LayoutParams(0,-2,1));}root.addView(bar);setContentView(root);
        switch(tab){case 0:clientsPage();break;case 1:filesPage();break;case 2:receivedPage();break;default:settingsPage();}
        changed(client.state);
    }
    private void clientsPage(){
        if(!networkAllowed())body.addView(button("Allow local network access",()->ensureNetwork(true)));
        body.addView(label("Keep BitSkim open for new offers. Approved transfers can continue with a notification.",14,muted));
        section("Nearby clients");peerRows=new LinearLayout(this);peerRows.setOrientation(LinearLayout.VERTICAL);body.addView(peerRows);
        if(BuildConfig.DISCOVERY)body.addView(button("Refresh clients",()->client.command(1,0,"")));else body.addView(label("This build uses manual connections.",14,muted));
        body.addView(button("Scan connection QR",this::scanInvitation));body.addView(button("Show my connection QR",this::showInvitation));
        section("Connect by IP");EditText address=input("192.168.1.20 or 192.168.1.20:46440");address.setText(addressDraft);body.addView(address);body.addView(button("Choose client",()->{addressDraft=address.getText().toString();try{choose(InputPolicy.target(addressDraft));}catch(Exception e){error(e.getMessage());}}));
        body.addView(button("Save address to Favorites",()->{try{InputPolicy.Target target=InputPolicy.target(address.getText().toString());JSONObject p=new JSONObject();p.put("id","");p.put("name",target.address);p.put("platform","Saved address");p.put("address",target.address);p.put("port",target.port);client.favorite(p);}catch(Exception failure){error(failure.getMessage());}}));
        section("Receive on this device");body.addView(label(ClientService.addresses(),14,muted));
        section("Transfer");status=label("Starting local network…",16,text);body.addView(status);details=label("",14,muted);body.addView(details);
        progress=new ProgressBar(this,null,android.R.attr.progressBarStyleHorizontal);progress.setMax(1000);progress.setProgressTintList(ColorStateList.valueOf(accent));body.addView(progress);
        overall=new ProgressBar(this,null,android.R.attr.progressBarStyleHorizontal);overall.setMax(1000);overall.setProgressTintList(ColorStateList.valueOf(accent));body.addView(overall);
        pairing=label("",14,accent);pairing.setTextIsSelectable(true);body.addView(pairing);
        body.addView(button("Cancel transfer",()->client.command(2,0,"")));body.addView(button("Retry queued transfer",()->client.command(8,0,"")));
    }
    private void filesPage(){
        section("Files to send");body.addView(button(importing?"Preparing files…":"Browse Android Files",()->pickFiles(null)));body.addView(button("Choose Folder",()->pickFolder(null)));
        body.addView(label("Choose local files or an enabled document provider. Files are copied locally; originals remain unchanged.",14,muted));
        List<File> files=client.selectedFiles();pendingKey=files.toString();section("Ready to send · "+files.size());for(File file:files)body.addView(label(file.getName()+(file.isDirectory()?" · folder":" · "+size(file.length())),16,text));
        if(files.isEmpty())body.addView(label("No files selected.",14,muted));else{body.addView(button("Choose a client",()->{tab=0;render();}));body.addView(button("Clear selection",()->{if(!importing)client.discardSelection(this::render);}));}
    }
    private void choose(InputPolicy.Target selected){
        if(importing){error("Wait for the selected files to finish preparing.");return;}
        target=selected;if(client.selectedFiles().isEmpty()&&forwarding.isEmpty())pickFiles(selected);else review(selected);
    }
    private void pickFiles(InputPolicy.Target selected){
        if(importing)return;target=selected;client.pauseForUi(()->{pickerOpen=true;Intent intent=new Intent(Intent.ACTION_OPEN_DOCUMENT);intent.addCategory(Intent.CATEGORY_OPENABLE);intent.setType("*/*");intent.putExtra(Intent.EXTRA_ALLOW_MULTIPLE,true);try{startActivityForResult(intent,11);}catch(ActivityNotFoundException e){pickerOpen=false;client.releaseUi();error("No Android document picker is installed.");}});
    }
    private void pickFolder(InputPolicy.Target selected){
        if(importing)return;target=selected;client.pauseForUi(()->{pickerOpen=true;Intent intent=new Intent(Intent.ACTION_OPEN_DOCUMENT_TREE);intent.addFlags(Intent.FLAG_GRANT_READ_URI_PERMISSION);try{startActivityForResult(intent,14);}catch(ActivityNotFoundException failure){pickerOpen=false;client.releaseUi();error("No Android folder picker is installed.");}});
    }
    private void importFinished(boolean success){
        importing=false;if(!started){client.releaseUi();return;}if(success&&target!=null)review(target);else{tab=1;render();}
    }
    private void handleSharedIntent(Intent intent){
        if(intent==null)return;if(Intent.ACTION_VIEW.equals(intent.getAction())&&intent.getData()!=null){openInvitation(intent.getData().toString());setIntent(new Intent(this,MainActivity.class));return;}String action=intent.getAction();List<Uri> uris=new ArrayList<>();
        if(Intent.ACTION_SEND.equals(action)){Uri uri=intent.getParcelableExtra(Intent.EXTRA_STREAM);if(uri!=null)uris.add(uri);}
        else if(Intent.ACTION_SEND_MULTIPLE.equals(action)){ArrayList<Uri> list=intent.getParcelableArrayListExtra(Intent.EXTRA_STREAM);if(list!=null)uris.addAll(list);}else return;
        target=null;if(!uris.isEmpty())importUris(uris);setIntent(new Intent(this,MainActivity.class));
    }
    private void importUris(List<Uri> uris){
        importing=true;render();client.importFiles(uris,this::importFinished);
    }
    @Override protected void onActivityResult(int request,int result,Intent data){super.onActivityResult(request,result,data);pickerOpen=false;
        if(request==14){if(result==RESULT_OK&&data!=null&&data.getData()!=null){importing=true;render();client.importFolder(data.getData(),this::importFinished);}else client.releaseUi();return;}
        if(request==13){client.releaseUi();String value=new ScanContract().parseResult(result,data).getContents();if(value!=null)openInvitation(value);return;}
        if(request==11){if(result==RESULT_OK&&data!=null){List<Uri> uris=new ArrayList<>();if(data.getClipData()!=null)for(int i=0;i<data.getClipData().getItemCount();i++)uris.add(data.getClipData().getItemAt(i).getUri());else if(data.getData()!=null)uris.add(data.getData());importUris(uris);}else client.releaseUi();}
        else if(request==12){File source=exportSource;exportSource=null;client.releaseUi();if(result==RESULT_OK&&data!=null&&data.getData()!=null&&source!=null){Uri uri=data.getData();new Thread(()->{try(InputStream input=new FileInputStream(source);OutputStream out=getContentResolver().openOutputStream(uri)){if(out==null)throw new IOException("Provider could not open destination.");copyStream(input,out);ui.post(()->Toast.makeText(this,"Copy handed to the document provider",Toast.LENGTH_LONG).show());}catch(Exception e){ui.post(()->error(e.getMessage()));}},"BitSkim export").start();}}
    }
    private void review(InputPolicy.Target selected){
        List<File> files=new ArrayList<>(forwarding.isEmpty()?client.selectedFiles():forwarding);if(files.isEmpty()){error("Choose files or a folder first.");return;}
        importing=true;
        client.pauseForUi(()->client.review(files,snapshots->{
            importing=false;if(!started){client.releaseUi();return;}if(snapshots==null){render();return;}
            long total=0;List<String> rows=new ArrayList<>();for(TransferFiles.Snapshot snapshot:snapshots){total+=snapshot.total;for(TransferFiles.Entry entry:snapshot.entries)rows.add((entry.directory?"Folder: ":"File: ")+entry.path+(entry.directory?"":" · "+size(entry.bytes)));}
            int security=client.preferences.getInt("security",1);String protection=security==2?"Encryption required.":security==1?"Encryption preferred; older clients may use plaintext.":"Encryption disabled.";
            reviewDialog=new TransferReviewDialog(this,selected.id.isEmpty()?"Manual client":selected.name,selected.endpoint(),protection,rows,total,base,surface,text,accent,
                ()->client.send(selected,files,snapshots,()->{forwarding.clear();tab=0;render();}),client::releaseUi);
            reviewDialog.show();
        }),()->{importing=false;render();});
    }
    private void receivedPage(){
        section("Received");if(!receivedFolder.equals(client.received))body.addView(button("Parent folder",()->{receivedFolder=receivedFolder.getParentFile();render();}));
        EditText search=input("Search this folder");body.addView(search);LinearLayout filesView=new LinearLayout(this);filesView.setOrientation(LinearLayout.VERTICAL);body.addView(filesView);
        Runnable reload=()->{filesView.removeAllViews();File[] listed=receivedFolder.listFiles();if(listed==null)return;Arrays.sort(listed,Comparator.comparing(File::getName,String.CASE_INSENSITIVE_ORDER));for(File file:listed){if(java.nio.file.Files.isSymbolicLink(file.toPath())||(file.getName().startsWith(".")||file.getName().endsWith(".bsk-part")||file.getName().endsWith(".bsk-resume"))||!file.getName().toLowerCase(Locale.ROOT).contains(search.getText().toString().toLowerCase(Locale.ROOT)))continue;filesView.addView(button((file.isDirectory()?"▸ ":"")+file.getName(),()->{if(file.isDirectory()){receivedFolder=file;render();}else fileActions(file);}));}};
        search.addTextChangedListener(new android.text.TextWatcher(){public void beforeTextChanged(CharSequence s,int start,int count,int after){}public void onTextChanged(CharSequence s,int start,int before,int count){reload.run();}public void afterTextChanged(android.text.Editable e){}});reload.run();
        body.addView(label("Received files are stored privately. Use Share or Save to Files to copy them to another app or provider.",14,muted));
    }
    private void fileActions(File file){
        client.pauseForUi(()->{
            fileDialog=new AlertDialog.Builder(this).setTitle(file.getName()).setItems(new String[]{"Preview","Share","Save to Files","Rename","Delete","Send to a client"},(dialog,which)->{
                if(which==0||which==1){try{InputPolicy.child(client.received,file);Uri uri=FileProvider.getUriForFile(this,getPackageName()+".files",file);String mime=getContentResolver().getType(uri);if(mime==null)mime="application/octet-stream";Intent intent=new Intent(which==0?Intent.ACTION_VIEW:Intent.ACTION_SEND);if(which==0)intent.setDataAndType(uri,mime);else{intent.setType(mime);intent.putExtra(Intent.EXTRA_STREAM,uri);}intent.addFlags(Intent.FLAG_GRANT_READ_URI_PERMISSION);intent.setClipData(ClipData.newRawUri("BitSkim file",uri));startActivity(which==0?intent:Intent.createChooser(intent,"Share received file"));}catch(Exception e){error("No compatible viewer or sharing app is available.");}finally{client.releaseUi();}}
                else if(which==2){exportSource=file;pickerOpen=true;Intent intent=new Intent(Intent.ACTION_CREATE_DOCUMENT);intent.addCategory(Intent.CATEGORY_OPENABLE);intent.setType("application/octet-stream");intent.putExtra(Intent.EXTRA_TITLE,file.getName());try{startActivityForResult(intent,12);}catch(ActivityNotFoundException e){pickerOpen=false;client.releaseUi();error("No Android document picker is installed.");}}
                else if(which==5){forwarding.clear();forwarding.add(file);client.releaseUi();tab=0;render();Toast.makeText(this,"Choose a client to forward this file",Toast.LENGTH_LONG).show();}
                else if(which==3){EditText name=input("Filename including extension");name.setText(file.getName());fileDialog=new AlertDialog.Builder(this).setTitle("Rename").setView(name).setPositiveButton("Rename",(d,w)->{String value=name.getText().toString();client.manageFiles(()->InputPolicy.rename(client.received,file,value),this::render);}).setNegativeButton("Cancel",(d,w)->client.releaseUi()).create();fileDialog.setOnCancelListener(d->client.releaseUi());fileDialog.show();}
                else{fileDialog=new AlertDialog.Builder(this).setTitle("Delete permanently?").setMessage("This cannot be undone.").setPositiveButton("Delete",(d,w)->{client.manageFiles(()->InputPolicy.delete(client.received,file),this::render);}).setNegativeButton("Cancel",(d,w)->client.releaseUi()).create();fileDialog.setOnCancelListener(d->client.releaseUi());fileDialog.show();}
            }).create();fileDialog.setOnCancelListener(d->client.releaseUi());fileDialog.show();
        });
    }
    private void supportReport(){
        LinearLayout content=new LinearLayout(this);content.setOrientation(LinearLayout.VERTICAL);content.setPadding(dp(16),dp(12),dp(16),dp(8));
        content.addView(label("Preview before copying or sharing. Names, addresses and paths are off by default. Credentials, pairing codes, device IDs and raw errors are always excluded. Nothing is uploaded automatically.",14,muted));
        CheckBox[] choices=new CheckBox[3];String[] titles={"Include hostnames","Include network addresses","Include paths and filenames"};
        for(int i=0;i<3;i++){choices[i]=new CheckBox(this);choices[i].setText(titles[i]);choices[i].setTextColor(text);content.addView(choices[i]);}
        TextView preview=label("Preparing preview…",12,text);preview.setTextIsSelectable(true);ScrollView scroll=new ScrollView(this);scroll.addView(preview);content.addView(scroll,new LinearLayout.LayoutParams(-1,dp(260)));
        AlertDialog dialog=new AlertDialog.Builder(this).setTitle("Support report").setView(content).setPositiveButton("Copy preview",null).setNeutralButton("Share preview",null).setNegativeButton("Close",null).create();dialog.show();
        final int[] generation={0};
        Runnable refresh=()->{int request=++generation[0],flags=(choices[0].isChecked()?1:0)|(choices[1].isChecked()?2:0)|(choices[2].isChecked()?4:0);preview.setText("Preparing preview…");dialog.getButton(AlertDialog.BUTTON_POSITIVE).setEnabled(false);dialog.getButton(AlertDialog.BUTTON_NEUTRAL).setEnabled(false);client.supportReport(flags,value->{if(!dialog.isShowing()||request!=generation[0])return;preview.setText(value.isEmpty()?"Report unavailable.":value);dialog.getButton(AlertDialog.BUTTON_POSITIVE).setEnabled(!value.isEmpty());dialog.getButton(AlertDialog.BUTTON_NEUTRAL).setEnabled(!value.isEmpty());});};
        for(CheckBox choice:choices)choice.setOnCheckedChangeListener((view,checked)->refresh.run());
        dialog.getButton(AlertDialog.BUTTON_POSITIVE).setOnClickListener(view->{android.content.ClipboardManager clipboard=(android.content.ClipboardManager)getSystemService(CLIPBOARD_SERVICE);clipboard.setPrimaryClip(android.content.ClipData.newPlainText("BitSkim support report",preview.getText()));});
        dialog.getButton(AlertDialog.BUTTON_NEUTRAL).setOnClickListener(view->{Intent share=new Intent(Intent.ACTION_SEND);share.setType("text/plain");share.putExtra(Intent.EXTRA_TEXT,preview.getText().toString());startActivity(Intent.createChooser(share,"Share reviewed support report"));});
        refresh.run();
    }
    private void settingsPage(){
        section("Appearance");List<String> ids=new ArrayList<>(),names=new ArrayList<>();ids.add("system");names.add("Follow system");try(InputStream in=getAssets().open("palettes.json")){JSONArray palettes=new JSONArray(readText(in));for(int i=0;i<palettes.length();i++){ids.add(palettes.getJSONObject(i).getString("id"));names.add(palettes.getJSONObject(i).getString("name"));}}catch(Exception ignored){}
        Spinner themes=new Spinner(this);ArrayAdapter<String> adapter=new ArrayAdapter<>(this,android.R.layout.simple_spinner_dropdown_item,names);themes.setAdapter(adapter);themes.setSelection(Math.max(0,ids.indexOf(client.preferences.getString("theme","mocha"))));themes.setOnItemSelectedListener(new AdapterView.OnItemSelectedListener(){public void onNothingSelected(AdapterView<?> p){}public void onItemSelected(AdapterView<?> p,View v,int position,long id){String choice=ids.get(position);if(!choice.equals(client.preferences.getString("theme","mocha"))){client.preferences.edit().putString("theme",choice).apply();render();}}});body.addView(themes);
        section("Transfers");body.addView(button("Review retained partial files",this::reviewRetained));Switch background=new Switch(this);background.setText("Continue active transfers while minimized");background.setTextColor(text);background.setChecked(client.backgroundEnabled());background.setOnCheckedChangeListener((v,on)->{client.preferences.edit().putBoolean("backgroundTransfers",on).apply();if(on)ensureNotifications(true);});body.addView(background);
        body.addView(button("Clear saved history",()->{new AlertDialog.Builder(this).setTitle("Clear transfer history?").setMessage("Received files and waiting transfers are kept.").setPositiveButton("Clear",(d,w)->client.command(10,0,"")).setNegativeButton("Cancel",null).show();}));
        Switch metadata=new Switch(this);metadata.setText("Preserve file dates, retro metadata and companion icons");metadata.setTextColor(text);metadata.setChecked(client.preferences.getBoolean("retroMetadata",false));metadata.setOnCheckedChangeListener((v,on)->client.command(11,on?1:0,""));body.addView(metadata);
        body.addView(label("Opt in on both devices. Amiga attributes and RISC OS filetypes are restored natively or retained in CRC-bound .bskmeta companions. Older clients receive ordinary files only.",14,muted));
        section("Encryption");String[] modes={"Disabled","Prefer encryption","Require encryption"};for(int i=0;i<modes.length;i++){final int mode=i;body.addView(button((client.preferences.getInt("security",1)==mode?"✓ ":"")+modes[i],()->{client.command(6,mode,"");ui.postDelayed(this::render,200);}));}
        body.addView(label("Prefer can use plaintext with older clients. Require rejects plaintext. Compare the full code on both devices before trusting.",14,muted));
        section("Device pairing");pairing=label("Pair during an encrypted transfer.",14,text);pairing.setTextIsSelectable(true);body.addView(pairing);EditText code=input("Code from the other device");body.addView(code);body.addView(button("Trust matching code",()->client.command(5,0,code.getText().toString().trim().toUpperCase(Locale.ROOT))));
        body.addView(label("BitSkim 0.3 · Build "+Native.buildId(),14,muted));
        body.addView(button("Preview a support report",this::supportReport));
        section("Diagnostics");diagnostics=label("",12,muted);diagnostics.setTextIsSelectable(true);body.addView(diagnostics);
        body.addView(button("Website",()->startActivity(new Intent(Intent.ACTION_VIEW,Uri.parse("https://bitskim.retrocs.org")))));
    }
    private void reviewRetained(){
        if(retainedDialog!=null)return;retainedLoadedSerial=0;retainedLoadedPhase=0;retainedListReady=false;
        LinearLayout content=new LinearLayout(this);content.setOrientation(LinearLayout.VERTICAL);content.setPadding(dp(20),dp(10),dp(20),dp(10));
        retainedReport=label("Reviewing the Received folder…",14,text);content.addView(retainedReport);content.addView(label("Only recognized checkpoints are eligible. Completed files are kept. Removal discards resume progress.",14,muted));
        retainedList=label("",14,text);retainedList.setTextIsSelectable(true);ScrollView scroll=new ScrollView(this);scroll.addView(retainedList);content.addView(scroll,new LinearLayout.LayoutParams(-1,dp(280)));
        retainedDialog=new AlertDialog.Builder(this).setTitle("Retained partial files").setView(content).setPositiveButton("Remove reviewed…",null).setNegativeButton("Close",null).setNeutralButton("Scan again",null).create();
        retainedDialog.setOnDismissListener(d->{retainedDialog=null;retainedReport=null;retainedList=null;client.command(18,0,"");});
        retainedDialog.setOnShowListener(d->{retainedDialog.getWindow().setBackgroundDrawable(new android.graphics.drawable.ColorDrawable(base));for(int id:new int[]{AlertDialog.BUTTON_POSITIVE,AlertDialog.BUTTON_NEGATIVE,AlertDialog.BUTTON_NEUTRAL})retainedDialog.getButton(id).setTextColor(accent);retainedDialog.getButton(AlertDialog.BUTTON_POSITIVE).setEnabled(false);
            retainedDialog.getButton(AlertDialog.BUTTON_NEUTRAL).setOnClickListener(v->{retainedListReady=false;retainedLoadedSerial=0;client.command(16,0,"");});
            retainedDialog.getButton(AlertDialog.BUTTON_POSITIVE).setOnClickListener(v->{JSONObject state=client.state;long reviewed=state.optLong("retainedSerial");fileDialog=new AlertDialog.Builder(this).setTitle("Remove "+state.optInt("retainedCount")+" partial files?").setMessage("You will lose their resume progress. Completed files are kept; changed or locked checkpoints are preserved.").setNegativeButton("Keep files",null).setPositiveButton("Remove partials",(dialog,which)->client.command(17,reviewed,"")).create();fileDialog.show();fileDialog.getButton(AlertDialog.BUTTON_NEGATIVE).requestFocus();});
        });retainedDialog.show();client.command(16,0,"");
    }
    private void updateRetained(JSONObject state){
        if(retainedDialog==null)return;int phase=state.optInt("retainedPhase");long serial=state.optLong("retainedSerial");retainedReport.setText(state.optString("retainedReport","Reviewing the Received folder…"));
        retainedDialog.getButton(AlertDialog.BUTTON_POSITIVE).setEnabled(phase==2&&state.optInt("retainedCount")>0&&retainedListReady&&!state.optBoolean("active")&&state.optInt("queued")==0);
        retainedDialog.getButton(AlertDialog.BUTTON_NEUTRAL).setEnabled(phase!=3&&!state.optBoolean("active")&&state.optInt("queued")==0);
        if(serial!=0&&(phase==2||phase==4||phase==5)&&(serial!=retainedLoadedSerial||phase!=retainedLoadedPhase)){retainedLoadedSerial=serial;retainedLoadedPhase=phase;retainedListReady=false;client.retainedItems(serial,items->{if(retainedDialog!=null&&retainedLoadedSerial==serial){retainedList.setText(android.text.TextUtils.join("\n\n",items));retainedListReady=true;updateRetained(client.state);}});}
    }
    @Override public void changed(JSONObject state){
        if(!started)return;
        updateRetained(state);
        refreshOfferPreview(state);
        if(status!=null){String value=state.optString("status","Ready on the local network");if(!networkAllowed())value="Local network permission is required.";status.setText(value);long done=state.optLong("done"),total=state.optLong("total"),rate=state.optLong("rate"),remaining=Math.max(0,total-done);String eta=!state.optBoolean("active")?"":rate>0&&remaining>0?"About "+((remaining+rate-1)/rate)+"s left":"Estimating time…";String summary=state.optString("filename")+"\n"+size(done)+" / "+size(total)+" · "+size(rate)+"/s · "+eta+"\n"+state.optString("summary");if(state.optLong("overallTotal")>0)summary+="\nOverall "+size(state.optLong("overallDone"))+" / "+size(state.optLong("overallTotal"));details.setText(summary);progress.setProgress(total>0?(int)Math.min(1000,done*1000/total):0);long all=state.optLong("overallTotal");overall.setVisibility(all>0?View.VISIBLE:View.GONE);overall.setProgress(all>0?(int)Math.min(1000,state.optLong("overallDone")*1000/all):0);}
        if(pairing!=null)pairing.setText(state.optString("code").isEmpty()?"Pair during an encrypted transfer.":"Verify: "+state.optString("code")+(state.optBoolean("trusted")?" · Saved identity matches":" · Not yet trusted"));
        if(diagnostics!=null){StringBuilder report=new StringBuilder(state.optString("diagnostics"));JSONArray history=state.optJSONArray("history");if(history!=null)for(int i=0;i<history.length();i++)report.append("\n\n").append(history.optString(i));diagnostics.setText(report);}
        if(peerRows!=null)updatePeers(state.optJSONArray("peers"));
        if(offerDialog!=null&&!state.optBoolean("awaiting")){offerDialog.dismiss();offerDialog=null;}
        if(state.optBoolean("awaiting")&&state.optLong("serial")!=offeredSerial){offeredSerial=state.optLong("serial");incoming(state);}
    }
    private void updatePeers(JSONArray peers){
        JSONArray saved=client.state.optJSONArray("favorites");String key=(peers==null?"":peers.toString())+(saved==null?"":saved.toString());if(key.equals(peerKey))return;peerKey=key;peerRows.removeAllViews();Map<String,List<JSONObject>> groups=new LinkedHashMap<>();if(peers!=null)for(int i=0;i<peers.length();i++){JSONObject p=peers.optJSONObject(i);if(p!=null)groups.computeIfAbsent(p.optString("id"),k->new ArrayList<>()).add(p);}
        if(saved!=null&&saved.length()>0){peerRows.addView(label("Favorites · checked when connecting",16,text));for(int i=0;i<saved.length();i++){JSONObject p=saved.optJSONObject(i);if(p==null)continue;Button favorite=button(p.optString("name")+" · "+p.optString("address")+":"+p.optInt("port"),()->choose(peerTarget(p)));favorite.setOnLongClickListener(v->{new AlertDialog.Builder(this).setTitle("Remove favorite?").setMessage("This keeps remembered device trust.").setNegativeButton("Keep",null).setPositiveButton("Remove",(d,w)->client.command(21,p.optInt("index"),"")).show();return true;});peerRows.addView(favorite);}}
        if(groups.isEmpty())peerRows.addView(label("No clients found. Check Wi-Fi, permissions and firewall, or connect by IP.",14,muted));
        for(List<JSONObject> endpoints:groups.values()){JSONObject p=endpoints.get(0);String name=p.optString("name")+" · "+p.optString("platform");Button nearby=button(name+(endpoints.size()>1?" · "+endpoints.size()+" addresses":"\n"+p.optString("address")+":"+p.optInt("port")),()->{if(endpoints.size()==1)choose(peerTarget(p));else{String[] items=new String[endpoints.size()];for(int i=0;i<items.length;i++)items[i]=peerTarget(endpoints.get(i)).endpoint();new AlertDialog.Builder(this).setTitle("Choose client address").setItems(items,(d,w)->choose(peerTarget(endpoints.get(w)))).show();}});nearby.setOnLongClickListener(v->{if(endpoints.size()==1)client.favorite(p);else{String[] addresses=new String[endpoints.size()];for(int i=0;i<addresses.length;i++)addresses[i]=peerTarget(endpoints.get(i)).endpoint();new AlertDialog.Builder(this).setTitle("Favorite this endpoint").setItems(addresses,(d,w)->client.favorite(endpoints.get(w))).show();}return true;});peerRows.addView(nearby);}
    }
    private InputPolicy.Target peerTarget(JSONObject p){return new InputPolicy.Target(p.optString("id"),p.optString("name"),p.optString("address"),p.optInt("port"));}
    private void refreshOfferPreview(JSONObject state){if(offerDialog==null||offerPreviewRows==null||state.optLong("serial")!=offeredSerial)return;boolean collection=state.optInt("manifestCount")>0;offerDialog.getButton(AlertDialog.BUTTON_POSITIVE).setEnabled(!collection||(state.optBoolean("preflightReady")&&state.optBoolean("preflightResume")==offerRecovery.isChecked()));if(!collection)return;offerPreviewSummary.setText(state.optString("preflightReport","Checking destination…"));String key=offeredSerial+":"+state.optLong("preflightChecked")+":"+offerPage+":"+offerRecovery.isChecked();if(key.equals(offerPreviewKey))return;offerPreviewKey=key;client.preflightPage(offeredSerial,offerPage,report->{if(offerDialog!=null&&key.equals(offerPreviewKey))offerPreviewRows.setText(report);});}
    private void incoming(JSONObject state){
        long serial=state.optLong("serial");StringBuilder message=new StringBuilder(state.optString("peer")+" wants to send "+state.optString("filename")+"\n"+size(state.optLong("total"))+"\nExisting files are preserved with safe renamed destinations.");JSONArray manifest=state.optJSONArray("manifest");if(manifest!=null&&manifest.length()>0){message.append("\nCollection: ").append(state.optInt("manifestCount")).append(" items\n");for(int i=0;i<manifest.length();i++)message.append(manifest.optString(i)).append('\n');}
        LinearLayout content=new LinearLayout(this);content.setOrientation(LinearLayout.VERTICAL);content.setPadding(dp(12),0,dp(12),0);TextView identity=label(state.optBoolean("encrypted")?(state.optString("code").isEmpty()?"Encrypted connection; verification code unavailable.":"Verify: "+state.optString("code")+ (state.optBoolean("trusted")?" · Saved identity matches":"")):"Unencrypted connection",14,text);content.addView(identity);EditText code=input("Code from the other device");content.addView(code);
        offerPage=0;offerPreviewKey="";offerPreviewRows=null;offerPreviewSummary=null;CheckBox recovery=new CheckBox(this);offerRecovery=recovery;recovery.setText("Resume existing folder: verify matches and partial data; stop on differences. Other files are kept.");recovery.setTextColor(text);if(state.optBoolean("folderRecovery"))content.addView(recovery);
        if(state.optInt("manifestCount")>0){offerPreviewSummary=label("Checking destination…",14,muted);content.addView(offerPreviewSummary);offerPreviewRows=label("Checking filenames…",14,text);offerPreviewRows.setTextIsSelectable(true);content.addView(offerPreviewRows);LinearLayout pages=new LinearLayout(this);pages.addView(button("Previous",()->{offerPage=Math.max(0,offerPage-8);offerPreviewKey="";refreshOfferPreview(client.state);}));pages.addView(button("Next",()->{if(offerPage+8<client.state.optInt("manifestCount"))offerPage+=8;offerPreviewKey="";refreshOfferPreview(client.state);}));content.addView(pages);recovery.setOnCheckedChangeListener((button,checked)->{offerPreviewKey="";offerDialog.getButton(AlertDialog.BUTTON_POSITIVE).setEnabled(false);client.command(checked?20:19,serial,"");});}
        ScrollView reviewScroll=new ScrollView(this);reviewScroll.addView(content);
        offerDialog=new AlertDialog.Builder(this).setTitle("Incoming transfer").setMessage(message).setView(reviewScroll).setPositiveButton("Accept",null).setNegativeButton("Decline",(d,w)->client.command(4,serial,"")).setNeutralButton("Trust code",null).create();offerDialog.setCanceledOnTouchOutside(false);offerDialog.setOnCancelListener(d->client.command(4,serial,""));offerDialog.setOnShowListener(d->{offerDialog.getButton(AlertDialog.BUTTON_POSITIVE).setEnabled(state.optInt("manifestCount")==0);offerDialog.getButton(AlertDialog.BUTTON_POSITIVE).setOnClickListener(v->client.command(recovery.isChecked()?15:3,serial,""));offerDialog.getButton(AlertDialog.BUTTON_NEUTRAL).setEnabled(!state.optString("code").isEmpty());offerDialog.getButton(AlertDialog.BUTTON_NEUTRAL).setOnClickListener(v->client.command(5,0,code.getText().toString().trim().toUpperCase(Locale.ROOT)));});offerDialog.show();if(state.optInt("manifestCount")>0)client.command(19,serial,"");
    }
    private void scanInvitation(){client.pauseForUi(()->{pickerOpen=true;ScanOptions options=new ScanOptions().setDesiredBarcodeFormats(ScanOptions.QR_CODE).setPrompt("Scan the other device's BitSkim invitation").setBeepEnabled(false).setOrientationLocked(false);try{startActivityForResult(new ScanContract().createIntent(this,options),13);}catch(RuntimeException failure){pickerOpen=false;client.releaseUi();error("Camera scanning is unavailable. Paste the invitation instead.");}});}
    private void openInvitation(String value){try{JSONObject info=new JSONObject(Native.parseInvitation(value));String address=info.getString("address");int port=info.getInt("port");InputPolicy.Target next=new InputPolicy.Target(info.getString("id"),"Invited client",address,port,value);new AlertDialog.Builder(this).setTitle("Use this connection invitation?").setMessage(next.endpoint()+"\nRequires encryption and the matching device identity. No file is sent until you review and confirm.").setPositiveButton("Use invitation",(d,w)->choose(next)).setNegativeButton("Cancel",null).show();}catch(Exception failure){error("Invalid or expired invitation. Scan a fresh BitSkim QR code.");}}
    private void showInvitation(){String[] addresses=ClientService.addresses().split("\n");if(addresses.length==0||addresses[0].isEmpty()){error("Connect to a local network first.");return;}String[] ips=new String[addresses.length];for(int i=0;i<addresses.length;i++)ips[i]=addresses[i].split(":")[0];new AlertDialog.Builder(this).setTitle("Choose receiving address").setItems(ips,(d,w)->client.showInvitation(ips[w],value->{try{com.google.zxing.common.BitMatrix matrix=new QRCodeWriter().encode(value,BarcodeFormat.QR_CODE,640,640);android.graphics.Bitmap bitmap=android.graphics.Bitmap.createBitmap(640,640,android.graphics.Bitmap.Config.ARGB_8888);for(int y=0;y<640;y++)for(int x=0;x<640;x++)bitmap.setPixel(x,y,matrix.get(x,y)?Color.BLACK:Color.WHITE);ImageView image=new ImageView(this);image.setImageBitmap(bitmap);new AlertDialog.Builder(this).setTitle("Scan to connect · 5 minutes").setMessage("Keep BitSkim open. Incoming transfers still need approval.").setView(image).setPositiveButton("Close",null).show();}catch(Exception failure){error("Cannot create connection QR code.");}})).show();}
    private static void copyStream(InputStream in,OutputStream out) throws IOException {byte[] buffer=new byte[65536];int n;while((n=in.read(buffer))!=-1)out.write(buffer,0,n);}
    private static String readText(InputStream in) throws IOException {ByteArrayOutputStream out=new ByteArrayOutputStream();copyStream(in,out);return new String(out.toByteArray(),java.nio.charset.StandardCharsets.UTF_8);}
    private static String size(long value){if(value<1024)return value+" B";if(value<1048576)return String.format(Locale.ROOT,"%.1f KiB",value/1024.0);if(value<1073741824L)return String.format(Locale.ROOT,"%.1f MiB",value/1048576.0);return String.format(Locale.ROOT,"%.2f GiB",value/1073741824.0);}
    @Override public void error(String message){importing=false;if(!started){deferredError=message==null?"Action failed":message;return;}if(!isFinishing())new AlertDialog.Builder(this).setTitle("BitSkim").setMessage(message==null?"Action failed":message).setPositiveButton("OK",null).show();}
}
