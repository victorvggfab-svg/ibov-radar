package io.github.victorvggfab.ibovradar;

import android.app.Activity;
import android.content.Intent;
import android.content.ActivityNotFoundException;
import android.net.Uri;
import android.os.Bundle;
import android.view.*;
import android.webkit.*;
import android.widget.*;
import java.io.*;
import java.net.*;
import java.nio.charset.StandardCharsets;
import java.util.*;
import org.json.JSONObject;

public class Radar extends Activity {
    static final String ROOT="https://appassets.androidplatform.net/";
    static final String FEED="https://victorvggfab-svg.github.io/ibov-radar/data/ibov_data.json";
    WebView browser;
    private WebResourceResponse response(String type,InputStream in,boolean saved){
        HashMap<String,String> headers=new HashMap<>();
        headers.put("Cache-Control","no-store");
        headers.put("Content-Security-Policy","default-src 'self'; connect-src 'self'; img-src 'self' data:; style-src 'self' 'unsafe-inline'; script-src 'self' 'unsafe-inline' 'unsafe-eval'; object-src 'none'; frame-src 'none'; base-uri 'none'; form-action 'none'");
        if(saved)headers.put("X-IBOV-Local","1");
        return new WebResourceResponse(type,type.equals("image/png")?null:"UTF-8",200,"OK",headers,in);
    }
    private synchronized WebResourceResponse feed() throws IOException {
        File cache=new File(getFilesDir(),"radar.json");
        HttpURLConnection c=null;
        try {
            c=(HttpURLConnection)new URL(FEED).openConnection();
            c.setConnectTimeout(3500);c.setReadTimeout(9000);
            c.setInstanceFollowRedirects(false);c.setUseCaches(false);
            if(c.getResponseCode()!=200)throw new IOException();
            ByteArrayOutputStream bytes=new ByteArrayOutputStream();
            try(InputStream in=c.getInputStream()){
                byte[] b=new byte[16384];int n;
                while((n=in.read(b))!=-1){bytes.write(b,0,n);if(bytes.size()>20000000)throw new IOException();}
            }
            byte[] data=bytes.toByteArray();
            JSONObject obj=new JSONObject(new String(data,StandardCharsets.UTF_8));
            if(obj.getJSONObject("stocks").length()==0||obj.getJSONObject("market").getJSONObject("close").length()==0||obj.getJSONObject("filings").length()==0)throw new IOException();
            File tmp=new File(getFilesDir(),"radar.tmp");
            try(FileOutputStream out=new FileOutputStream(tmp)){out.write(data);}
            tmp.renameTo(cache);
            return response("application/json",new ByteArrayInputStream(data),false);
        } catch(Exception ignored){
            return response("application/json",cache.isFile()?new FileInputStream(cache):getAssets().open("data/ibov_data.json"),true);
        } finally {if(c!=null)c.disconnect();}
    }
    private void external(Uri u){
        if("https".equals(u.getScheme()))try{startActivity(new Intent(Intent.ACTION_VIEW,u).addCategory(Intent.CATEGORY_BROWSABLE));}catch(Exception e){Toast.makeText(this,"Não foi possível abrir o link",Toast.LENGTH_SHORT).show();}
    }
    private ValueCallback<Uri[]> pendingImport;
    private String pendingExport;
    private void fileDialogs(){
        browser.setWebChromeClient(new WebChromeClient(){
            @Override public boolean onShowFileChooser(WebView v,ValueCallback<Uri[]> callback, FileChooserParams params){
                if(!ROOT.concat("index.html").equals(v.getUrl()))return false;
                if(pendingImport!=null)pendingImport.onReceiveValue(null);
                pendingImport=callback;
                Intent i=new Intent(Intent.ACTION_OPEN_DOCUMENT).addCategory(Intent.CATEGORY_OPENABLE).setType("application/json");
                try{startActivityForResult(i,41);}catch(ActivityNotFoundException ex){pendingImport=null;callback.onReceiveValue(null);}
                return true;
            }
            @Override public boolean onJsConfirm(WebView v,String url,String message,JsResult result){
                if(!url.equals(ROOT+"index.html")||!"save-radar-json".equals(message))return false;
                result.confirm();
                v.post(()->v.evaluateJavascript("isDev()?window.radarDownload:null",value->{
                    if(value==null||!value.startsWith("{"))return;
                    pendingExport=value;
                    Intent i=new Intent(Intent.ACTION_CREATE_DOCUMENT).addCategory(Intent.CATEGORY_OPENABLE)
                        .setType("application/json").putExtra(Intent.EXTRA_TITLE,"ibov_data.json");
                    try{startActivityForResult(i,42);}catch(ActivityNotFoundException ex){pendingExport=null;}
                }));
                return true;
            }
        });
    }
    @Override protected void onActivityResult(int req,int status,Intent data){
        super.onActivityResult(req,status,data);
        Uri u=status==RESULT_OK&&data!=null?data.getData():null;
        if(u!=null&&!"content".equals(u.getScheme()))u=null;
        if(req==41&&pendingImport!=null){
            pendingImport.onReceiveValue(u==null?null:new Uri[]{u});
            pendingImport=null;
        }
        if(req==42&&pendingExport!=null){
            String content=pendingExport;
            pendingExport=null;
            browser.evaluateJavascript("delete window.radarDownload",null);
            if(u==null)return;
            Uri dest=u;
            new Thread(()->{
                try(OutputStream out=getContentResolver().openOutputStream(dest,"wt")){
                    if(out==null)throw new IOException();
                    out.write(content.getBytes(StandardCharsets.UTF_8));
                    runOnUiThread(()->Toast.makeText(this,"JSON salvo",Toast.LENGTH_SHORT).show());
                }catch(IOException|SecurityException e){
                    runOnUiThread(()->Toast.makeText(this,"Falha ao salvar o arquivo",Toast.LENGTH_SHORT).show());
                }
            }).start();
        }
    }
    @Override public void onCreate(Bundle b){
        super.onCreate(b);
        FrameLayout root=new FrameLayout(this);
        root.setBackgroundColor(0xff064e3b);
        root.setOnApplyWindowInsetsListener((v,i)->{
            if(android.os.Build.VERSION.SDK_INT<30){v.setPadding(i.getSystemWindowInsetLeft(),i.getSystemWindowInsetTop(),i.getSystemWindowInsetRight(),i.getSystemWindowInsetBottom());return i.consumeSystemWindowInsets();}
            android.graphics.Insets pad=i.getInsets(WindowInsets.Type.systemBars()|WindowInsets.Type.displayCutout()|WindowInsets.Type.ime());
            v.setPadding(pad.left,pad.top,pad.right,pad.bottom);return WindowInsets.CONSUMED;
        });
        browser=new WebView(this);root.addView(browser);setContentView(root);
        WebSettings settings=browser.getSettings();
        settings.setJavaScriptEnabled(true);settings.setDomStorageEnabled(true);
        settings.setAllowFileAccess(false);settings.setAllowContentAccess(false);
        settings.setMixedContentMode(WebSettings.MIXED_CONTENT_NEVER_ALLOW);
        browser.setWebViewClient(new WebViewClient(){
            @Override public boolean shouldOverrideUrlLoading(WebView view,WebResourceRequest req){
                if(req.isForMainFrame()&&req.hasGesture())external(req.getUrl());return true;
            }
            @Override public WebResourceResponse shouldInterceptRequest(WebView w,WebResourceRequest req){
                Uri uri=req.getUrl();
                if(uri.toString().startsWith(ROOT))try{
                    String path=uri.getPath().substring(1);
                    if(path.equals("data/ibov_data.json"))return feed();
                    if(path.matches("index[.]html|[a-z]+[.]js|icon-[0-9]+[.]png|manifest[.]webmanifest")){
                        String type=path.endsWith(".html")?"text/html":path.endsWith(".js")?"application/javascript":path.endsWith(".png")?"image/png":"application/manifest+json";
                        return response(type,getAssets().open(path),false);
                    }
                }catch(Exception ignored){}
                return new WebResourceResponse("text/plain","UTF-8",403,"Blocked",Collections.emptyMap(),new ByteArrayInputStream(new byte[0]));
            }
        });
        fileDialogs();
        browser.loadUrl(ROOT+"index.html");
    }
    @Override public void onResume(){super.onResume();if(browser!=null)browser.onResume();}
    @Override public void onPause(){if(browser!=null)browser.onPause();super.onPause();}
    @Override public void onDestroy(){browser.destroy();super.onDestroy();}
}
