package org.inzanity.editor;
import android.app.*;
import android.os.*;
import android.content.*;
import android.net.Uri;
import android.webkit.*;
import android.widget.*;
import android.util.Base64;
import androidx.webkit.WebViewAssetLoader;
import androidx.documentfile.provider.DocumentFile;
import java.io.*;
import java.util.*;
import java.util.zip.*;

public class MainActivity extends Activity {
 WebView web; Uri folder; byte[] pending; String pendingName; 
 final Set<String> allowed=new HashSet<>(Arrays.asList("data_assets_39","plant_1"));
 @Override public void onCreate(Bundle state){super.onCreate(state);
 String saved=getPreferences(0).getString("folder",null); if(saved!=null)folder=Uri.parse(saved);
 web=new WebView(this);setContentView(web);web.getSettings().setJavaScriptEnabled(true);web.getSettings().setDomStorageEnabled(true);web.getSettings().setAllowFileAccess(false);web.getSettings().setAllowContentAccess(false);
 WebViewAssetLoader loader=new WebViewAssetLoader.Builder().addPathHandler("/assets/",new WebViewAssetLoader.AssetsPathHandler(this)).build();
 web.setWebViewClient(new WebViewClient(){
 public WebResourceResponse shouldInterceptRequest(WebView v,WebResourceRequest r){return loader.shouldInterceptRequest(r.getUrl());}
 public boolean shouldOverrideUrlLoading(WebView v,WebResourceRequest r){return !"appassets.androidplatform.net".equals(r.getUrl().getHost());}
 });web.addJavascriptInterface(new Bridge(),"AndroidEditor");web.loadUrl("https://appassets.androidplatform.net/assets/index.html");
 }
 void toast(String s){runOnUiThread(()->Toast.makeText(this,s,Toast.LENGTH_LONG).show());}
 void report(String s){runOnUiThread(()->{toast(s);web.evaluateJavascript("window.androidInstallResult&&window.androidInstallResult("+org.json.JSONObject.quote(s)+")",null);});}
 class Bridge {
 @JavascriptInterface public void chooseFolder(){runOnUiThread(()->startActivityForResult(new Intent(Intent.ACTION_OPEN_DOCUMENT_TREE).addFlags(Intent.FLAG_GRANT_READ_URI_PERMISSION|Intent.FLAG_GRANT_WRITE_URI_PERMISSION|Intent.FLAG_GRANT_PERSISTABLE_URI_PERMISSION),10));}
 @JavascriptInterface public void saveZip(String filename,String data){runOnUiThread(()->{pending=Base64.decode(data,Base64.DEFAULT);pendingName=filename;Intent i=new Intent(Intent.ACTION_CREATE_DOCUMENT).setType("application/zip").putExtra(Intent.EXTRA_TITLE,filename).addCategory(Intent.CATEGORY_OPENABLE);startActivityForResult(i,11);});}
 @JavascriptInterface public void installZip(String data){runOnUiThread(()->{if(folder==null){report("Choose a writable game folder first.");return;}new AlertDialog.Builder(MainActivity.this).setTitle("Replace battle files?").setMessage("Close PvZH first. Existing files will be backed up in this app before replacement.").setNegativeButton("Cancel",null).setPositiveButton("Install",(d,w)->new Thread(()->install(Base64.decode(data,Base64.DEFAULT))).start()).show();});}
 }
 byte[] read(InputStream in)throws IOException{try(InputStream src=in;ByteArrayOutputStream out=new ByteArrayOutputStream()){byte[] b=new byte[65536];int n;while((n=src.read(b))!=-1){out.write(b,0,n);if(out.size()>64*1024*1024)throw new IOException("File too large");}return out.toByteArray();}}
 void write(Uri uri,byte[] data)throws IOException{try(OutputStream out=getContentResolver().openOutputStream(uri,"wt")){if(out==null)throw new IOException("Cannot open file");out.write(data);}}
 void install(byte[] zip){Map<String,byte[]> entries=new LinkedHashMap<>(),originals=new LinkedHashMap<>();Map<String,Uri> targets=new LinkedHashMap<>();List<String> touched=new ArrayList<>();try{
 try(ZipInputStream z=new ZipInputStream(new ByteArrayInputStream(zip))){ZipEntry e;while((e=z.getNextEntry())!=null){if(!allowed.contains(e.getName())||entries.containsKey(e.getName()))throw new IOException("Unexpected ZIP entry");ByteArrayOutputStream o=new ByteArrayOutputStream();byte[] b=new byte[65536];int n;while((n=z.read(b))!=-1){o.write(b,0,n);if(o.size()>64*1024*1024)throw new IOException("File too large");}byte[] bytes=o.toByteArray();if(bytes.length<7||!new String(bytes,0,7,java.nio.charset.StandardCharsets.US_ASCII).equals("UnityFS"))throw new IOException("Invalid bundle");entries.put(e.getName(),bytes);}}
 if(!entries.keySet().equals(allowed))throw new IOException("Both battle bundles required");
 DocumentFile root=DocumentFile.fromTreeUri(this,folder);if(root==null||!root.canWrite())throw new IOException("Folder not writable");
 File backup=new File(getFilesDir(),"backup-"+System.currentTimeMillis());if(!backup.mkdirs())throw new IOException("Backup creation failed");
 for(String name:entries.keySet()){DocumentFile f=root.findFile(name);if(f==null||!f.isFile()||!f.canWrite())throw new IOException("Choose folder containing existing "+name);byte[] old=read(getContentResolver().openInputStream(f.getUri()));try(FileOutputStream o=new FileOutputStream(new File(backup,name))){o.write(old);}originals.put(name,old);targets.put(name,f.getUri());}
 for(String name:entries.keySet()){touched.add(name);write(targets.get(name),entries.get(name));if(!Arrays.equals(entries.get(name),read(getContentResolver().openInputStream(targets.get(name)))))throw new IOException("Readback failed");}
 report("Installed both bundles. Backup saved: "+backup.getName());
 }catch(Exception ex){boolean restored=true;for(String name:touched)try{write(targets.get(name),originals.get(name));}catch(Exception err){restored=false;}report("Install failed: "+ex.getMessage()+(touched.isEmpty()?"":restored?" — originals restored":" — rollback failed; backup retained"));}}
 @Override protected void onActivityResult(int req,int result,Intent data){super.onActivityResult(req,result,data);if(result!=RESULT_OK||data==null)return;try{if(req==10){Uri u=data.getData();getContentResolver().takePersistableUriPermission(u,data.getFlags()&(Intent.FLAG_GRANT_READ_URI_PERMISSION|Intent.FLAG_GRANT_WRITE_URI_PERMISSION));folder=u;getPreferences(0).edit().putString("folder",u.toString()).apply();report("Folder selected.");}else if(req==11&&pending!=null){write(data.getData(),pending);pending=null;report("ZIP saved.");}}catch(Exception e){report(e.getMessage());}}
}
