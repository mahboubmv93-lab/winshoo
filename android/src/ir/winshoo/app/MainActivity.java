package ir.winshoo.app;

import android.Manifest;
import android.app.Activity;
import android.app.AlertDialog;
import android.content.ActivityNotFoundException;
import android.content.Intent;
import android.content.pm.PackageManager;
import android.graphics.Bitmap;
import android.graphics.Color;
import android.net.Uri;
import android.os.Build;
import android.os.Bundle;
import android.view.View;
import android.view.ViewGroup;
import android.webkit.CookieManager;
import android.webkit.PermissionRequest;
import android.webkit.ValueCallback;
import android.webkit.WebChromeClient;
import android.webkit.WebResourceError;
import android.webkit.WebResourceRequest;
import android.webkit.WebSettings;
import android.webkit.WebView;
import android.webkit.WebViewClient;
import android.widget.FrameLayout;
import android.widget.ProgressBar;

/** WinShoo: full-screen WebView wrapper for https://www.winshoo.ir */
public class MainActivity extends Activity {
    static final String HOME = "https://www.winshoo.ir/";
    static final int REQ_FILE = 11, REQ_CAM = 12;
    WebView web;
    ProgressBar bar;
    ValueCallback<Uri[]> fileCb;
    PermissionRequest pendingPerm;
    Bazaar bazaar;

    @Override
    protected void onCreate(Bundle b) {
        super.onCreate(b);
        FrameLayout root = new FrameLayout(this);
        root.setBackgroundColor(Color.parseColor("#0b0708"));
        web = new WebView(this);
        web.setBackgroundColor(Color.parseColor("#0b0708"));
        root.addView(web, new FrameLayout.LayoutParams(ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.MATCH_PARENT));
        bar = new ProgressBar(this, null, android.R.attr.progressBarStyleHorizontal);
        bar.setMax(100);
        FrameLayout.LayoutParams lp = new FrameLayout.LayoutParams(ViewGroup.LayoutParams.MATCH_PARENT, 8);
        root.addView(bar, lp);
        setContentView(root);

        WebSettings s = web.getSettings();
        s.setJavaScriptEnabled(true);
        s.setDomStorageEnabled(true);
        s.setDatabaseEnabled(true);
        s.setMediaPlaybackRequiresUserGesture(false);
        s.setAllowFileAccess(false);
        s.setAllowContentAccess(true);
        s.setSupportZoom(false);
        s.setUserAgentString(s.getUserAgentString() + " WinShooApp/" + BuildConfig.VERSION + (BuildConfig.BAZAAR ? " Bazaar" : ""));
        if (BuildConfig.BAZAAR) { bazaar = new Bazaar(this, web); bazaar.bind(); web.addJavascriptInterface(bazaar, "WinShooBazaar"); }
        if (Build.VERSION.SDK_INT >= 21) s.setMixedContentMode(WebSettings.MIXED_CONTENT_NEVER_ALLOW);
        CookieManager cm = CookieManager.getInstance();
        cm.setAcceptCookie(true);
        if (Build.VERSION.SDK_INT >= 21) cm.setAcceptThirdPartyCookies(web, false);

        web.setWebViewClient(new WebViewClient() {
            @Override
            @SuppressWarnings("deprecation")
            public boolean shouldOverrideUrlLoading(WebView v, String url) {
                return route(Uri.parse(url));
            }
            @Override
            public void onPageStarted(WebView v, String url, Bitmap f) { bar.setVisibility(View.VISIBLE); }
            @Override
            public void onPageFinished(WebView v, String url) {
                bar.setVisibility(View.GONE);
                CookieManager.getInstance().flush();
            }
            @Override
            public void onReceivedError(WebView v, WebResourceRequest r, WebResourceError e) {
                if (r.isForMainFrame()) offline();
            }
            @Override
            @SuppressWarnings("deprecation")
            public void onReceivedError(WebView v, int code, String d, String url) {
                if (url != null && url.equals(v.getUrl())) offline();
            }
        });
        web.setWebChromeClient(new WebChromeClient() {
            @Override
            public void onProgressChanged(WebView v, int p) { bar.setProgress(p); }
            @Override
            public boolean onShowFileChooser(WebView v, ValueCallback<Uri[]> cb, FileChooserParams p) {
                if (fileCb != null) fileCb.onReceiveValue(null);
                fileCb = cb;
                Intent i = new Intent(Intent.ACTION_GET_CONTENT);
                i.addCategory(Intent.CATEGORY_OPENABLE);
                i.setType("image/*");
                try {
                    startActivityForResult(Intent.createChooser(i, "انتخاب عکس"), REQ_FILE);
                } catch (ActivityNotFoundException x) {
                    fileCb = null;
                    return false;
                }
                return true;
            }
            @Override
            public void onPermissionRequest(final PermissionRequest req) {
                runOnUiThread(new Runnable() { public void run() {
                    boolean wantsCam = false;
                    for (String r : req.getResources()) if (PermissionRequest.RESOURCE_VIDEO_CAPTURE.equals(r)) wantsCam = true;
                    if (!wantsCam || !Uri.parse(HOME).getHost().equals(req.getOrigin().getHost())) { req.deny(); return; }
                    if (Build.VERSION.SDK_INT >= 23 && checkSelfPermission(Manifest.permission.CAMERA) != PackageManager.PERMISSION_GRANTED) {
                        pendingPerm = req;
                        requestPermissions(new String[]{Manifest.permission.CAMERA}, REQ_CAM);
                    } else {
                        req.grant(new String[]{PermissionRequest.RESOURCE_VIDEO_CAPTURE});
                    }
                }});
            }
        });

        if (b != null) web.restoreState(b);
        else {
            Uri data = getIntent() != null ? getIntent().getData() : null;
            web.loadUrl(data != null && isOurs(data) ? data.toString() : HOME);
        }
    }

    boolean isOurs(Uri u) {
        String h = u.getHost();
        return "https".equals(u.getScheme()) && h != null && (h.equals("www.winshoo.ir") || h.equals("winshoo.ir"));
    }

    /** Our site stays in the app; everything else (tel:, aparat, instagram...) opens outside. */
    boolean route(Uri u) {
        if (isOurs(u)) return false;
        try { startActivity(new Intent(Intent.ACTION_VIEW, u)); } catch (Exception x) { /* no app for it */ }
        return true;
    }

    void offline() {
        web.loadDataWithBaseURL(null,
            "<html dir='rtl'><body style='background:#0b0708;color:#f5eeee;font-family:sans-serif;text-align:center;padding-top:30vh'>"
            + "<h2 style='color:#e5192b'>وین‌شو</h2><p>اتصال اینترنت برقرار نیست.</p>"
            + "<p><a href='" + HOME + "' style='color:#fff;background:#e5192b;padding:10px 24px;border-radius:10px;text-decoration:none'>تلاش دوباره</a></p></body></html>",
            "text/html", "utf-8", null);
    }

    @Override
    protected void onNewIntent(Intent i) {
        super.onNewIntent(i);
        if (i.getData() != null && isOurs(i.getData())) web.loadUrl(i.getData().toString());
    }

    @Override
    protected void onActivityResult(int req, int res, Intent data) {
        if (req == Bazaar.REQ_BUY && bazaar != null) { bazaar.onResult(res, data); return; }
        if (req == REQ_FILE) {
            if (fileCb != null) {
                Uri[] r = null;
                if (res == RESULT_OK && data != null && data.getData() != null) r = new Uri[]{data.getData()};
                fileCb.onReceiveValue(r);
                fileCb = null;
            }
            return;
        }
        super.onActivityResult(req, res, data);
    }

    @Override
    public void onRequestPermissionsResult(int req, String[] p, int[] g) {
        if (req == REQ_CAM && pendingPerm != null) {
            if (g.length > 0 && g[0] == PackageManager.PERMISSION_GRANTED)
                pendingPerm.grant(new String[]{PermissionRequest.RESOURCE_VIDEO_CAPTURE});
            else pendingPerm.deny();
            pendingPerm = null;
        }
    }

    @Override
    public void onBackPressed() {
        if (web.canGoBack()) web.goBack();
        else new AlertDialog.Builder(this).setMessage("از وین‌شو خارج می‌شوید؟")
            .setPositiveButton("خروج", new android.content.DialogInterface.OnClickListener() { public void onClick(android.content.DialogInterface d, int w) { finish(); } })
            .setNegativeButton("ماندن", null).show();
    }

    @Override protected void onSaveInstanceState(Bundle o) { super.onSaveInstanceState(o); web.saveState(o); }
    @Override protected void onPause() { super.onPause(); web.onPause(); CookieManager.getInstance().flush(); }
    @Override protected void onResume() { super.onResume(); web.onResume(); }
    @Override protected void onDestroy() { if (bazaar != null) bazaar.unbind(); if (web != null) web.destroy(); super.onDestroy(); }
}
