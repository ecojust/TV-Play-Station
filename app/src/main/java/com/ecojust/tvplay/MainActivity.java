package com.ecojust.tvplay;

import android.app.Activity;
import android.os.Bundle;
import android.content.Intent;
import android.hardware.input.InputManager;
import android.net.Uri;
import android.graphics.Color;
import android.graphics.Typeface;
import android.content.res.ColorStateList;
import android.graphics.drawable.GradientDrawable;
import android.graphics.drawable.StateListDrawable;
import android.view.*;
import android.webkit.*;
import android.widget.*;
import org.json.JSONObject;

import java.io.*;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.util.*;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.regex.Matcher;
import java.util.regex.Pattern;

public final class MainActivity extends Activity implements InputManager.InputDeviceListener {
    private record Game(String id, String title, String detail) {}
    private static final Game[] GAMES = {
        new Game("wukong-tiger", "黑神话：悟空 · 虎先锋", "原版高清 · 3D 动作"),
        new Game("3d-fps", "IRONLINE", "原始材质与模型 · 3D 射击")
    };
    private static final int PICK=200, INK=0xff101621, SURFACE=0xff223148, GOLD=0xfff2bb60, TEXT=0xfff1f4fa;
    private static final Pattern DOC_HEAD=Pattern.compile("(?is)<head\\b[^>]*>");
    private final PadInput pad=new PadInput();
    private final ExecutorService worker=Executors.newSingleThreadExecutor();
    private InputManager inputManager;
    private WebView game;
    private Game pending;
    private boolean ready, importing, foreground;
    private String latest;
    private TextView status;
    private final Choreographer.FrameCallback pump=new Choreographer.FrameCallback(){
        @Override public void doFrame(long time){
            if(game==null||!foreground)return;
            pushPad();
            Choreographer.getInstance().postFrameCallback(this);
        }
    };

    @Override public void onCreate(Bundle state){
        super.onCreate(state);
        getWindow().addFlags(WindowManager.LayoutParams.FLAG_KEEP_SCREEN_ON);
        inputManager=getSystemService(InputManager.class);
        if(inputManager!=null)inputManager.registerInputDeviceListener(this,null);
        if(state!=null){int i=state.getInt("pending",-1);if(i>=0&&i<GAMES.length)pending=GAMES[i];}
        home();
    }

    @Override protected void onSaveInstanceState(Bundle b) {
        super.onSaveInstanceState(b);
        for(int i=0;i<GAMES.length;i++) if(pending==GAMES[i]) b.putInt("pending",i);
    }

    @Override protected void onResume(){super.onResume();foreground=true;if(game!=null){game.onResume();schedule();} immersive();}
    @Override protected void onPause(){foreground=false;pad.clear();pushPad();Choreographer.getInstance().removeFrameCallback(pump);if(game!=null)game.onPause();super.onPause();}
    @Override protected void onDestroy(){if(inputManager!=null)inputManager.unregisterInputDeviceListener(this);worker.shutdown();clearGame();super.onDestroy();}
    @Override public void onWindowFocusChanged(boolean has){super.onWindowFocusChanged(has);if(has)immersive();else{pad.clear();pushPad();}}

    private void schedule(){Choreographer.getInstance().removeFrameCallback(pump);Choreographer.getInstance().postFrameCallback(pump);}
    private void immersive(){getWindow().getDecorView().setSystemUiVisibility(
        View.SYSTEM_UI_FLAG_FULLSCREEN|View.SYSTEM_UI_FLAG_HIDE_NAVIGATION|View.SYSTEM_UI_FLAG_IMMERSIVE_STICKY|
        View.SYSTEM_UI_FLAG_LAYOUT_STABLE|View.SYSTEM_UI_FLAG_LAYOUT_FULLSCREEN|View.SYSTEM_UI_FLAG_LAYOUT_HIDE_NAVIGATION);}
    private int dp(int n){return Math.round(n*getResources().getDisplayMetrics().density);}
    private TextView text(String label,int size,int color){TextView t=new TextView(this);t.setText(label);t.setTextSize(size);t.setTextColor(color);return t;}
    private GradientDrawable tile(int color,int stroke){GradientDrawable d=new GradientDrawable();d.setColor(color);d.setCornerRadius(dp(9));d.setStroke(dp(2),stroke);return d;}
    private Button button(String label,Runnable action){
        Button b=new Button(this);
        b.setText(label);b.setAllCaps(false);b.setTextSize(16);b.setFocusable(true);
        b.setTextColor(new ColorStateList(new int[][]{new int[]{android.R.attr.state_focused},new int[0]},new int[]{INK,TEXT}));
        StateListDrawable bg=new StateListDrawable();
        bg.addState(new int[]{android.R.attr.state_focused},tile(GOLD,GOLD));
        bg.addState(new int[0],tile(SURFACE,0xff34425a));
        b.setBackground(bg);b.setMinHeight(dp(47));b.setOnClickListener(v->action.run());return b;
    }
    private void add(LinearLayout parent,View view,int margin){
        LinearLayout.LayoutParams l=new LinearLayout.LayoutParams(-1,-2);l.bottomMargin=dp(margin);parent.addView(view,l);
    }
    private void home(){
        clearGame();
        ScrollView box=new ScrollView(this);box.setFillViewport(true);box.setBackgroundColor(INK);
        LinearLayout page=new LinearLayout(this);page.setOrientation(LinearLayout.VERTICAL);page.setPadding(dp(42),dp(22),dp(42),dp(22));box.addView(page);
        TextView heading=text("TV PLAY STATION",31,TEXT);heading.setTypeface(null,Typeface.BOLD);add(page,heading,3);
        add(page,text("电视游戏库   /   原画质 · 本地运行",16,0xffadc0da),16);
        LinearLayout line=new LinearLayout(this);line.setOrientation(LinearLayout.HORIZONTAL);add(page,line,10);
        Button first=null;
        for(Game g:GAMES){
            File installed=installed(g);
            LinearLayout card=new LinearLayout(this);card.setOrientation(LinearLayout.VERTICAL);
            LinearLayout.LayoutParams c=new LinearLayout.LayoutParams(0,-2,1);c.setMargins(0,0,dp(14),0);line.addView(card,c);
            add(card,text(g.title,21,TEXT),5);add(card,text(g.detail+(installed==null?" · 尚未安装":" · 已安装"),14,0xffadc0da),8);
            Button launch=button(installed==null?"导入本地原版 ZIP":"启动游戏",()->{
                if(importing)return;
                File current=installed(g);
                if(current==null)pick(g);else startGame(g.id,current);
            });
            add(card,launch,7);
            if(first==null)first=launch;
            if(installed!=null)add(card,button("替换本地资源包",()->pick(g)),6);
        }
        add(page,button("检查电视 WebGL 与手柄",()->{if(!importing)startGame("diagnostic",null);}),8);
        status=text("方向键或左摇杆选择 · A 确认 · 电视遥控器返回键回游戏库",14,0xffadc0da);add(page,status,0);
        setContentView(box);if(first!=null)first.requestFocus();immersive();
    }
    private File installed(Game g){
        String id=getPreferences(MODE_PRIVATE).getString("installed_"+g.id,"");
        if(!id.matches("[a-fA-F0-9-]{36}"))return null;
        File f=new File(new File(getFilesDir(),"packs"),id);
        return new File(f,"index.html").isFile()?f:null;
    }
    private void pick(Game g){
        if(importing)return;
        Intent i=new Intent(Intent.ACTION_OPEN_DOCUMENT).addCategory(Intent.CATEGORY_OPENABLE).setType("*/*");
        pending=g;
        try{startActivityForResult(i,PICK);}
        catch(android.content.ActivityNotFoundException e){
            try{startActivityForResult(new Intent(Intent.ACTION_GET_CONTENT).addCategory(Intent.CATEGORY_OPENABLE).setType("*/*"),PICK);}
            catch(android.content.ActivityNotFoundException noPicker){pending=null;status.setText("本电视没有可用的文件选择器。请先安装能从其他应用选文件的文件管理器。");}
        }
    }

    @Override protected void onActivityResult(int request,int result,Intent value){
        super.onActivityResult(request,result,value);
        if(request!=PICK)return;
        Game slot=pending;pending=null;
        Uri uri=value==null?null:value.getData();
        if(result!=RESULT_OK||slot==null||uri==null||importing)return;
        importing=true;
        status.setText("正在校验并安装原版素材。请勿关闭应用。");
        worker.execute(()->{
            File old=installed(slot);
            String build=UUID.randomUUID().toString();
            File stage=new File(new File(getFilesDir(),"packs"),build);
            boolean committed=false;String message;
            try{
                if(!stage.mkdirs())throw new IOException("无法创建安装目录");
                InputStream stream=getContentResolver().openInputStream(uri);
                if(stream==null)throw new IOException("不能读取文件");
                ZipInstaller.extract(stream,stage);
                File manifest=new File(stage,"tvpack.json"), index=new File(stage,"index.html");
                if(!index.isFile()||!manifest.isFile()||manifest.length()>16384)throw new IOException("ZIP 根目录须含 index.html 和 tvpack.json");
                JSONObject pack=new JSONObject(new String(Files.readAllBytes(manifest.toPath()),StandardCharsets.UTF_8));
                if(!slot.id.equals(pack.optString("id"))||pack.optInt("version")!=1||!"original".equals(pack.optString("quality")))
                    throw new IOException("资源包与所选游戏不匹配，或不是原版电视包");
                if(!getPreferences(MODE_PRIVATE).edit().putString("installed_"+slot.id,build).commit())
                    throw new IOException("不能保存安装状态");
                committed=true;
                if(old!=null&&!stage.equals(old))ZipInstaller.delete(old);
                message=slot.title+" 已安装。";
            }catch(Exception e){message="导入失败："+(e.getMessage()==null?"请检查文件和可用空间。":e.getMessage())+"（之前的安装未替换）";}
            finally{if(!committed)ZipInstaller.delete(stage);}
            String resultText=message;
            runOnUiThread(()->{importing=false;if(!isDestroyed()){home();status.setText(resultText);}});
        });
    }

    private void startGame(String id,File files){
        WebView view=new WebView(this);
        String origin="https://"+id+".tvplay.invalid";
        game=view;ready=false;latest=null;pad.clear();
        view.setBackgroundColor(Color.BLACK);view.setLayerType(View.LAYER_TYPE_NONE,null);
        WebSettings settings=view.getSettings();
        settings.setJavaScriptEnabled(true);settings.setDomStorageEnabled(true);
        settings.setAllowFileAccess(false);settings.setAllowContentAccess(false);
        settings.setMixedContentMode(WebSettings.MIXED_CONTENT_NEVER_ALLOW);
        settings.setSupportMultipleWindows(false);settings.setJavaScriptCanOpenWindowsAutomatically(false);
        settings.setMediaPlaybackRequiresUserGesture(false);
        view.addJavascriptInterface(new Bridge(view),"TVHost");
        view.setWebViewClient(new WebViewClient(){
            @Override public boolean shouldOverrideUrlLoading(WebView v, WebResourceRequest req){return !same(req.getUrl(),origin);}
            @Override public WebResourceResponse shouldInterceptRequest(WebView v,WebResourceRequest req){
                if(!same(req.getUrl(),origin)||!"GET".equals(req.getMethod()))return missing(403,"Forbidden");
                try{
                    String path=req.getUrl().getPath();
                    if(path==null)return missing(404,"Not Found");
                    if(path.equals("/__tv/bridge.js"))return reply("text/javascript","UTF-8",getAssets().open("tv-bridge.js"));
                    if(path.equals("/"))path="/index.html";
                    if(files==null){
                        if(!path.equals("/index.html"))return missing(404,"Not Found");
                        try(InputStream a=getAssets().open("diagnostic.html");ByteArrayOutputStream b=new ByteArrayOutputStream()){byte[] buf=new byte[4096];for(int n;(n=a.read(buf))!=-1;)b.write(buf,0,n);return html(b.toByteArray());}
                    }
                    File src=ZipInstaller.child(files,path.substring(1));
                    if(!src.isFile())return missing(404,"Not Found");
                    if(path.equals("/index.html")){
                        if(src.length()>8*1024*1024)return missing(413,"Content Too Large");
                        return html(Files.readAllBytes(src.toPath()));
                    }
                    return serveFile(src,req.getRequestHeaders());
                }catch(Exception e){return missing(404,"Not Found");}
            }
            @Override public boolean onRenderProcessGone(WebView v, android.webkit.RenderProcessGoneDetail details){
                if(game==v){home();status.setText("电视 WebView 已结束。请先运行 WebGL 检查，或更新系统 WebView。");}
                return true;
            }
            @Override public void onReceivedHttpError(WebView v,WebResourceRequest r,WebResourceResponse e){
                if(r.isForMainFrame()&&v==game)Toast.makeText(MainActivity.this,"无法读取游戏入口",Toast.LENGTH_LONG).show();
            }
        });
        setContentView(view);view.setFocusable(true);view.setFocusableInTouchMode(true);view.requestFocus();
        view.loadUrl(origin+"/index.html");immersive();if(foreground)schedule();
    }

    private static boolean same(Uri uri,String origin){return "https".equals(uri.getScheme())&&uri.getUserInfo()==null&&uri.getPort()==-1&&origin.equals("https://"+uri.getHost());}
    private static WebResourceResponse reply(String mime,String encoding,InputStream data){return new WebResourceResponse(mime,encoding,200,"OK",Collections.singletonMap("X-Content-Type-Options","nosniff"),data);}
    private static WebResourceResponse html(byte[] raw){
        String html=new String(raw,StandardCharsets.UTF_8);
        String tag="<script src=\"/__tv/bridge.js\"></script>";
        Matcher m=DOC_HEAD.matcher(html);
        if(m.find()){int at=m.end();html=html.substring(0,at)+tag+html.substring(at);}
        else{
            Matcher doctype=Pattern.compile("(?is)^\\s*<!doctype[^>]*>").matcher(html);
            int at=doctype.find()?doctype.end():0;
            html=html.substring(0,at)+tag+html.substring(at);
        }
        return reply("text/html","UTF-8",new ByteArrayInputStream(html.getBytes(StandardCharsets.UTF_8)));
    }
    private static WebResourceResponse missing(int code,String description){
        return new WebResourceResponse("text/plain","UTF-8",code,description,Collections.emptyMap(),new ByteArrayInputStream(description.getBytes(StandardCharsets.UTF_8)));
    }
    private static WebResourceResponse serveFile(File file,Map<String,String> headers)throws IOException{
        String name=file.getName().toLowerCase(Locale.ROOT);
        String suffix=name.contains(".")?name.substring(name.lastIndexOf('.')+1):"";
        String mime=switch(suffix){
            case "js","mjs"->"text/javascript";case "wasm"->"application/wasm";case "json"->"application/json";
            case "glb"->"model/gltf-binary";case "gltf"->"model/gltf+json";case "ktx2"->"image/ktx2";
            case "hdr","bin","data"->"application/octet-stream";case "ogg"->"audio/ogg";case "wav"->"audio/wav";
            case "webm"->"video/webm";case "woff2"->"font/woff2";case "html"->"text/html";
            default->MimeTypeMap.getSingleton().getMimeTypeFromExtension(suffix);
        };
        if(mime==null)mime="application/octet-stream";
        String charset=mime.startsWith("text/")||mime.equals("application/json")?"UTF-8":null;
        String range=null;
        for(Map.Entry<String,String> e:headers.entrySet())if("range".equalsIgnoreCase(e.getKey()))range=e.getValue();
        long size=file.length(),a=0,b=size-1;
        Map<String,String> out=new HashMap<>();out.put("Accept-Ranges","bytes");out.put("X-Content-Type-Options","nosniff");
        if(range!=null){
            Matcher r=Pattern.compile("bytes=([0-9]{0,19})-([0-9]{0,19})").matcher(range);
            boolean ok=r.matches()&&size>0;
            if(ok){
                try{
                    String left=r.group(1),right=r.group(2);
                    if(left.isEmpty()){long tail=Long.parseLong(right);a=Math.max(0,size-tail);}
                    else{a=Long.parseLong(left);if(!right.isEmpty())b=Math.min(b,Long.parseLong(right));}
                    ok=a<=b&&a<size;
                }catch(NumberFormatException e){ok=false;}
            }
            if(!ok){out.put("Content-Range","bytes */"+size);return new WebResourceResponse("text/plain","UTF-8",416,"Range Not Satisfiable",out,new ByteArrayInputStream(new byte[0]));}
            out.put("Content-Range","bytes "+a+"-"+b+"/"+size);
        }
        long length=b-a+1;out.put("Content-Length",Long.toString(length));
        FileInputStream stream=new FileInputStream(file);
        if(range==null)return new WebResourceResponse(mime,charset,200,"OK",out,stream);
        stream.getChannel().position(a);
        return new WebResourceResponse(mime,charset,206,"Partial Content",out,new FilterInputStream(stream){
            long left=length;
            @Override public int read()throws IOException{if(left<=0)return -1;int v=super.read();if(v>=0)left--;return v;}
            @Override public int read(byte[] b,int off,int len)throws IOException{if(left<=0)return -1;int n=super.read(b,off,(int)Math.min(left,len));if(n>0)left-=n;return n;}
        });
    }

    private final class Bridge {
        private final WebView owner;
        Bridge(WebView view){owner=view;}
        @JavascriptInterface public void exitGame(){runOnUiThread(()->{if(game==owner)home();});}
        @JavascriptInterface public void ready(){runOnUiThread(()->{if(game==owner){ready=true;latest=null;pushPad();}});}
    }
    private void clearGame(){
        Choreographer.getInstance().removeFrameCallback(pump);
        if(game!=null){WebView old=game;game=null;old.removeJavascriptInterface("TVHost");old.stopLoading();if(old.getParent() instanceof ViewGroup p)p.removeView(old);old.destroy();}
        ready=false;latest=null;pad.clear();
    }
    private void pushPad(){
        if(game==null||!ready)return;
        String data=pad.snapshot();
        if(data.equals(latest))return;
        latest=data;game.evaluateJavascript("window.__tvSetPad?.("+data+");",null);
    }
    @Override public boolean dispatchKeyEvent(KeyEvent e){
        if(game!=null&&e.getKeyCode()!=KeyEvent.KEYCODE_BACK&&pad.key(e))return true;
        if(game==null&&PadInput.gameKey(e)){
            int b=PadInput.button(e.getKeyCode());
            if(b==0){if(e.getAction()==KeyEvent.ACTION_DOWN&&e.getRepeatCount()==0&&getCurrentFocus()!=null)getCurrentFocus().performClick();return true;}
            if(b==1)return true;
        }
        return super.dispatchKeyEvent(e);
    }
    private long lastHomeMove;
    @Override public boolean dispatchGenericMotionEvent(MotionEvent e){
        if(game!=null&&pad.motion(e))return true;
        if(game==null&&e.isFromSource(InputDevice.SOURCE_JOYSTICK)&&e.getActionMasked()==MotionEvent.ACTION_MOVE){
            float x=e.getAxisValue(MotionEvent.AXIS_X),y=e.getAxisValue(MotionEvent.AXIS_Y);
            float hx=e.getAxisValue(MotionEvent.AXIS_HAT_X),hy=e.getAxisValue(MotionEvent.AXIS_HAT_Y);
            if(Math.abs(hx)>.5f)x=hx;
            if(Math.abs(hy)>.5f)y=hy;
            if(Math.max(Math.abs(x),Math.abs(y))<.52f){lastHomeMove=0;return true;}
            if(android.os.SystemClock.uptimeMillis()-lastHomeMove>180&&getCurrentFocus()!=null){
                int dir=Math.abs(x)>Math.abs(y)?(x>0?View.FOCUS_RIGHT:View.FOCUS_LEFT):(y>0?View.FOCUS_DOWN:View.FOCUS_UP);
                View next=getCurrentFocus().focusSearch(dir);if(next!=null)next.requestFocus();
                lastHomeMove=android.os.SystemClock.uptimeMillis();
            }
            return true;
        }
        return super.dispatchGenericMotionEvent(e);
    }
    @Override public void onBackPressed(){if(game!=null)home();else if(!importing)super.onBackPressed();}
    @Override public void onInputDeviceAdded(int id){}
    @Override public void onInputDeviceChanged(int id){}
    @Override public void onInputDeviceRemoved(int id){pad.unplug(id);pushPad();}
}
