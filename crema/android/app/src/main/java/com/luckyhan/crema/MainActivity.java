package com.luckyhan.crema;

import android.annotation.SuppressLint;
import android.app.Activity;
import android.content.SharedPreferences;
import android.content.pm.ActivityInfo;
import android.os.Build;
import android.os.Bundle;
import android.view.KeyEvent;
import android.view.View;
import android.view.WindowManager;
import android.webkit.JavascriptInterface;
import android.webkit.WebChromeClient;
import android.webkit.WebSettings;
import android.webkit.WebView;
import android.webkit.WebViewClient;

import org.json.JSONObject;

import java.io.ByteArrayOutputStream;
import java.io.InputStream;
import java.net.HttpURLConnection;
import java.net.URL;
import java.util.Iterator;
import java.util.List;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;

import javax.net.ssl.HttpsURLConnection;
import javax.net.ssl.SSLSocketFactory;

/**
 * 크레마용 주식 실황판.
 * 화면은 assets/index.html 이 그리고, 시세는 이 앱이 직접 받아서(브라우저 제한 없이) 화면에 넘겨줌.
 */
public class MainActivity extends Activity {
    private static final String UA =
            "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0 Safari/537.36";

    private WebView web;
    private SharedPreferences prefs;
    private final ExecutorService pool = Executors.newFixedThreadPool(4);
    private volatile int preferred = 0;

    @SuppressLint({"SetJavaScriptEnabled", "AddJavascriptInterface"})
    @Override
    protected void onCreate(Bundle savedInstanceState) {
        super.onCreate(savedInstanceState);
        prefs = getSharedPreferences("crema", MODE_PRIVATE);
        getWindow().addFlags(WindowManager.LayoutParams.FLAG_FULLSCREEN);
        applyKeepOn(prefs.getBoolean("keepOn", true));
        applyOrientation(prefs.getString("orient", "landscape"));

        web = new WebView(this);
        web.setBackgroundColor(0xFFFFFFFF);
        web.setVerticalScrollBarEnabled(false);
        web.setHorizontalScrollBarEnabled(false);
        WebSettings s = web.getSettings();
        s.setJavaScriptEnabled(true);
        s.setDomStorageEnabled(true);
        s.setAllowFileAccess(true);
        s.setAllowUniversalAccessFromFileURLs(true); // 앱이 못 받을 때 화면이 직접 받는 예비 통로
        s.setSupportZoom(false);
        s.setCacheMode(WebSettings.LOAD_NO_CACHE);
        if (Build.VERSION.SDK_INT >= 14) s.setTextZoom(100);
        web.setWebViewClient(new WebViewClient());
        web.setWebChromeClient(new WebChromeClient());
        web.addJavascriptInterface(new Bridge(), "Native");
        setContentView(web);
        hideBars();
        web.loadUrl("file:///android_asset/index.html");
    }

    @Override
    protected void onResume() {
        super.onResume();
        hideBars();
        if (web != null) web.loadUrl("javascript:window.onAppResume&&onAppResume()");
    }

    @Override
    public void onWindowFocusChanged(boolean hasFocus) {
        super.onWindowFocusChanged(hasFocus);
        if (hasFocus) hideBars();
    }

    @Override
    public boolean onKeyDown(int keyCode, KeyEvent event) {
        // 크레마 옆 페이지 버튼(볼륨키·페이지키)으로 새로고침
        if (keyCode == KeyEvent.KEYCODE_PAGE_DOWN || keyCode == KeyEvent.KEYCODE_PAGE_UP
                || keyCode == KeyEvent.KEYCODE_VOLUME_DOWN || keyCode == KeyEvent.KEYCODE_VOLUME_UP) {
            web.loadUrl("javascript:window.refreshAll&&refreshAll(true)");
            return true;
        }
        return super.onKeyDown(keyCode, event);
    }

    @Override
    protected void onDestroy() {
        pool.shutdownNow();
        super.onDestroy();
    }

    private void hideBars() {
        if (Build.VERSION.SDK_INT >= 19 && web != null) {
            web.setSystemUiVisibility(View.SYSTEM_UI_FLAG_FULLSCREEN
                    | View.SYSTEM_UI_FLAG_HIDE_NAVIGATION
                    | View.SYSTEM_UI_FLAG_IMMERSIVE_STICKY
                    | View.SYSTEM_UI_FLAG_LAYOUT_STABLE);
        }
    }

    private void applyKeepOn(boolean on) {
        if (on) getWindow().addFlags(WindowManager.LayoutParams.FLAG_KEEP_SCREEN_ON);
        else getWindow().clearFlags(WindowManager.LayoutParams.FLAG_KEEP_SCREEN_ON);
    }

    private void applyOrientation(String o) {
        int v = ActivityInfo.SCREEN_ORIENTATION_UNSPECIFIED;
        if ("landscape".equals(o)) v = ActivityInfo.SCREEN_ORIENTATION_LANDSCAPE;
        else if ("portrait".equals(o)) v = ActivityInfo.SCREEN_ORIENTATION_PORTRAIT;
        else if ("landscape2".equals(o)) v = ActivityInfo.SCREEN_ORIENTATION_REVERSE_LANDSCAPE;
        setRequestedOrientation(v);
    }

    // 받은 내용은 여기 두고, 화면이 Native.take(id) 로 가져감 (옛 안드로이드에서 긴 글을 넘길 때 깨지지 않게)
    private final java.util.concurrent.ConcurrentHashMap<String, String> bodies =
            new java.util.concurrent.ConcurrentHashMap<String, String>();

    private void deliver(final String id, final int status, final String body) {
        bodies.put(id, body == null ? "" : body);
        runOnUiThread(new Runnable() {
            @Override public void run() {
                if (web == null) return;
                String js = "window.__nativeDone&&__nativeDone(" + JSONObject.quote(id) + "," + status + ",null)";
                if (Build.VERSION.SDK_INT >= 19) web.evaluateJavascript(js, null);
                else web.loadUrl("javascript:" + js);
            }
        });
    }

    private static String readAll(InputStream in) throws Exception {
        if (in == null) return "";
        ByteArrayOutputStream out = new ByteArrayOutputStream();
        byte[] buf = new byte[8192];
        int n;
        while ((n = in.read(buf)) > 0) out.write(buf, 0, n);
        in.close();
        return out.toString("UTF-8");
    }

    /** 화면(index.html)에서 부르는 기능들 */
    private class Bridge {
        @JavascriptInterface
        public void fetch(final String id, final String url, final String headersJson) {
            pool.execute(new Runnable() {
                @Override public void run() {
                    List<SSLSocketFactory> fs = Net.factories(MainActivity.this);
                    StringBuilder errs = new StringBuilder();
                    int start = preferred;
                    for (int k = 0; k < fs.size(); k++) {
                        int i = (start + k) % fs.size();
                        HttpURLConnection c = null;
                        try {
                            c = (HttpURLConnection) new URL(url).openConnection();
                            if (c instanceof HttpsURLConnection && fs.get(i) != null)
                                ((HttpsURLConnection) c).setSSLSocketFactory(fs.get(i));
                            c.setConnectTimeout(15000);
                            c.setReadTimeout(20000);
                            c.setRequestProperty("User-Agent", UA);
                            c.setRequestProperty("Accept", "application/json,text/plain,*/*");
                            c.setRequestProperty("Accept-Encoding", "identity");
                            if (headersJson != null && headersJson.length() > 2) {
                                JSONObject h = new JSONObject(headersJson);
                                Iterator<String> it = h.keys();
                                while (it.hasNext()) {
                                    String key = it.next();
                                    c.setRequestProperty(key, h.getString(key));
                                }
                            }
                            int code = c.getResponseCode();
                            String body = readAll(code >= 400 ? c.getErrorStream() : c.getInputStream());
                            preferred = i;
                            android.util.Log.i("crema", "OK " + Net.name(i) + " " + code + " " + url);
                            deliver(id, code, body);
                            return;
                        } catch (Throwable e) {
                            if (errs.length() > 0) errs.append(" | ");
                            errs.append(Net.name(i)).append(": ").append(e.toString());
                        } finally {
                            if (c != null) c.disconnect();
                        }
                    }
                    android.util.Log.w("crema", "FAIL " + url + " " + errs);
                    deliver(id, 0, errs.toString());
                }
            });
        }

        @JavascriptInterface
        public String netInfo() {
            Net.factories(MainActivity.this);
            StringBuilder b = new StringBuilder("안드로이드 " + Build.VERSION.RELEASE + " (API " + Build.VERSION.SDK_INT + ")");
            for (String e : Net.setupErrors) b.append(" · ").append(e);
            return b.toString();
        }

        @JavascriptInterface
        public void log(String m) { android.util.Log.i("crema", "JS " + m); }

        @JavascriptInterface
        public String take(String id) {
            String b = bodies.remove(id);
            return b == null ? "" : b;
        }

        @JavascriptInterface
        public String load(String key) { return prefs.getString("js_" + key, null); }

        @JavascriptInterface
        public void save(String key, String value) { prefs.edit().putString("js_" + key, value).apply(); }

        @JavascriptInterface
        public void setKeepOn(final boolean on) {
            prefs.edit().putBoolean("keepOn", on).apply();
            runOnUiThread(new Runnable() { @Override public void run() { applyKeepOn(on); } });
        }

        @JavascriptInterface
        public boolean getKeepOn() { return prefs.getBoolean("keepOn", true); }

        @JavascriptInterface
        public void setOrientation(final String o) {
            prefs.edit().putString("orient", o).apply();
            runOnUiThread(new Runnable() { @Override public void run() { applyOrientation(o); } });
        }

        @JavascriptInterface
        public String getOrientation() { return prefs.getString("orient", "landscape"); }

        @JavascriptInterface
        public int battery() {
            try {
                android.content.Intent b = registerReceiver(null,
                        new android.content.IntentFilter(android.content.Intent.ACTION_BATTERY_CHANGED));
                if (b == null) return -1;
                int lv = b.getIntExtra(android.os.BatteryManager.EXTRA_LEVEL, -1);
                int sc = b.getIntExtra(android.os.BatteryManager.EXTRA_SCALE, 100);
                return lv < 0 ? -1 : Math.round(lv * 100f / sc);
            } catch (Throwable e) { return -1; }
        }
    }
}
