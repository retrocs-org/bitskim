/* GTK support reports are explicit snapshots, separate from raw diagnostics. */
typedef struct {GtkWindow *window;GtkWidget *choice[3],*text,*copy;char *snapshot;} SupportPreview;
static void support_preview_free(gpointer data){SupportPreview *p=data;g_free(p->snapshot);g_free(p);}
static void support_preview_refresh(GtkCheckButton *button_,gpointer data){
    (void)button_;SupportPreview *p=data;unsigned flags=0;char *next=g_malloc(16384);
    for(int i=0;i<3;i++)if(gtk_check_button_get_active(GTK_CHECK_BUTTON(p->choice[i])))flags|=1U<<i;
    if(!bs_support_report(ui.client.engine,flags,next,16384))next[0]=0;
    g_free(p->snapshot);p->snapshot=next;
    gtk_text_buffer_set_text(gtk_text_view_get_buffer(GTK_TEXT_VIEW(p->text)),*next?next:"Report unavailable.",-1);
    gtk_widget_set_sensitive(p->copy,*next!=0);
}
static void support_preview_copy(GtkButton *button_,gpointer data){
    (void)button_;SupportPreview *p=data;if(p->snapshot&&*p->snapshot)gdk_clipboard_set_text(gtk_widget_get_clipboard(GTK_WIDGET(p->window)),p->snapshot);
}
static void support_preview_open(GtkButton *button_,gpointer data){
    (void)button_;(void)data;SupportPreview *p=g_new0(SupportPreview,1);
    p->window=window("Support report preview — BitSkim",680,600,FALSE);
    gtk_window_set_transient_for(p->window,ui.tools?ui.tools:ui.window);
    g_object_set_data_full(G_OBJECT(p->window),"support-preview",p,support_preview_free);
    GtkWidget *content=box(GTK_ORIENTATION_VERTICAL,12);margins(content,20);gtk_window_set_child(p->window,content);
    gtk_box_append(GTK_BOX(content),label("Preview before copying. Hostnames, addresses and paths are off by default. Credentials, pairing codes, device IDs and raw errors are always excluded. Nothing is uploaded automatically."));
    const char *names[]={"Include hostnames","Include network addresses","Include paths and filenames"};
    for(int i=0;i<3;i++){p->choice[i]=gtk_check_button_new_with_label(names[i]);gtk_box_append(GTK_BOX(content),p->choice[i]);g_signal_connect(p->choice[i],"toggled",G_CALLBACK(support_preview_refresh),p);}
    GtkWidget *scroll=gtk_scrolled_window_new();gtk_widget_set_vexpand(scroll,TRUE);p->text=gtk_text_view_new();gtk_text_view_set_editable(GTK_TEXT_VIEW(p->text),FALSE);gtk_text_view_set_monospace(GTK_TEXT_VIEW(p->text),TRUE);gtk_text_view_set_wrap_mode(GTK_TEXT_VIEW(p->text),GTK_WRAP_WORD_CHAR);gtk_scrolled_window_set_child(GTK_SCROLLED_WINDOW(scroll),p->text);gtk_box_append(GTK_BOX(content),scroll);
    GtkWidget *actions=box(GTK_ORIENTATION_HORIZONTAL,10);p->copy=button("Copy this preview",G_CALLBACK(support_preview_copy),p);gtk_box_append(GTK_BOX(actions),p->copy);gtk_box_append(GTK_BOX(actions),button("Refresh preview",G_CALLBACK(support_preview_refresh),p));gtk_box_append(GTK_BOX(actions),button("Close",G_CALLBACK(close_clicked),p->window));gtk_box_append(GTK_BOX(content),actions);
    support_preview_refresh(NULL,p);gtk_window_present(p->window);
}
