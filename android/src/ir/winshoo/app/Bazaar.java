package ir.winshoo.app;

import android.app.Activity;
import android.app.PendingIntent;
import android.content.ComponentName;
import android.content.Context;
import android.content.Intent;
import android.content.ServiceConnection;
import android.os.Bundle;
import android.os.IBinder;
import android.os.Parcel;
import android.os.RemoteException;
import android.webkit.JavascriptInterface;
import android.webkit.WebView;
import org.json.JSONArray;
import org.json.JSONObject;
import java.util.ArrayList;

/** Cafe Bazaar in-app billing (v3 AIDL, called through a hand-written binder proxy). Exposed to the page as window.WinShooBazaar. */
public class Bazaar implements ServiceConnection {
    static final String DESCRIPTOR = "com.android.vending.billing.IInAppBillingService";
    static final int REQ_BUY = 21;
    final Activity act;
    final WebView web;
    IBinder svc;

    Bazaar(Activity a, WebView w) { act = a; web = w; }

    void bind() {
        try {
            Intent i = new Intent("ir.cafebazaar.pardakht.InAppBillingService.BIND");
            i.setPackage("com.farsitel.bazaar");
            act.bindService(i, this, Context.BIND_AUTO_CREATE);
        } catch (Exception e) { /* Bazaar not installed */ }
    }
    void unbind() { try { if (svc != null) act.unbindService(this); } catch (Exception e) { } svc = null; }
    @Override public void onServiceConnected(ComponentName n, IBinder b) { svc = b; }
    @Override public void onServiceDisconnected(ComponentName n) { svc = null; }

    // ---- binder proxy: methods in AIDL order (1 isBillingSupported, 2 getSkuDetails, 3 getBuyIntent, 4 getPurchases, 5 consumePurchase)
    Bundle getBuyIntent(String pkg, String sku, String payload) throws RemoteException {
        Parcel d = Parcel.obtain(), r = Parcel.obtain();
        try {
            d.writeInterfaceToken(DESCRIPTOR); d.writeInt(3); d.writeString(pkg); d.writeString(sku); d.writeString("inapp"); d.writeString(payload);
            svc.transact(IBinder.FIRST_CALL_TRANSACTION + 2, d, r, 0); r.readException();
            return r.readInt() != 0 ? Bundle.CREATOR.createFromParcel(r) : null;
        } finally { d.recycle(); r.recycle(); }
    }
    Bundle getPurchases(String pkg) throws RemoteException {
        Parcel d = Parcel.obtain(), r = Parcel.obtain();
        try {
            d.writeInterfaceToken(DESCRIPTOR); d.writeInt(3); d.writeString(pkg); d.writeString("inapp"); d.writeString(null);
            svc.transact(IBinder.FIRST_CALL_TRANSACTION + 3, d, r, 0); r.readException();
            return r.readInt() != 0 ? Bundle.CREATOR.createFromParcel(r) : null;
        } finally { d.recycle(); r.recycle(); }
    }
    int consumePurchase(String pkg, String token) throws RemoteException {
        Parcel d = Parcel.obtain(), r = Parcel.obtain();
        try {
            d.writeInterfaceToken(DESCRIPTOR); d.writeInt(3); d.writeString(pkg); d.writeString(token);
            svc.transact(IBinder.FIRST_CALL_TRANSACTION + 4, d, r, 0); r.readException();
            return r.readInt();
        } finally { d.recycle(); r.recycle(); }
    }

    void js(final String code) { act.runOnUiThread(new Runnable() { public void run() { web.evaluateJavascript(code, null); } }); }
    void fail(String msg) { js("window.onBazaarError&&window.onBazaarError(" + JSONObject.quote(msg) + ")"); }

    // ---- called from the page
    @JavascriptInterface public boolean ready() { return svc != null; }

    @JavascriptInterface public void buy(final String sku, final String payload) {
        act.runOnUiThread(new Runnable() { public void run() {
            if (svc == null) { bind(); fail("برای پرداخت، برنامه‌ی کافه‌بازار را نصب و وارد حساب خود شوید."); return; }
            try {
                Bundle b = getBuyIntent(act.getPackageName(), sku, payload);
                int code = b == null ? 6 : b.getInt("RESPONSE_CODE", 6);
                if (code == 7) { resendOwned(); return; }
                if (code != 0) { fail("پرداخت انجام نشد (کد " + code + ")."); return; }
                PendingIntent pi = b.getParcelable("BUY_INTENT");
                act.startIntentSenderForResult(pi.getIntentSender(), REQ_BUY, new Intent(), 0, 0, 0);
            } catch (Exception e) { fail("ارتباط با کافه‌بازار برقرار نشد."); }
        }});
    }

    void onResult(int res, Intent data) {
        if (data == null) { fail("پرداخت لغو شد."); return; }
        int code = data.getIntExtra("RESPONSE_CODE", res == Activity.RESULT_OK ? 0 : 1);
        String pd = data.getStringExtra("INAPP_PURCHASE_DATA"), sig = data.getStringExtra("INAPP_DATA_SIGNATURE");
        if (res == Activity.RESULT_OK && code == 0 && pd != null && sig != null)
            js("window.onBazaarPurchase&&window.onBazaarPurchase(" + JSONObject.quote(pd) + "," + JSONObject.quote(sig) + ")");
        else fail(code == 1 ? "پرداخت لغو شد." : "پرداخت انجام نشد.");
    }

    void resendOwned() {
        try {
            JSONArray a = new JSONArray(pending());
            for (int i = 0; i < a.length(); i++) {
                JSONObject o = a.getJSONObject(i);
                js("window.onBazaarPurchase&&window.onBazaarPurchase(" + JSONObject.quote(o.getString("data")) + "," + JSONObject.quote(o.getString("sig")) + ")");
            }
        } catch (Exception e) { fail("پرداخت قبلی شما در حال ثبت است. کمی بعد دوباره امتحان کنید."); }
    }

    /** Paid but not consumed purchases, as [{data,sig}], so the site can register them again. */
    @JavascriptInterface public String pending() {
        JSONArray out = new JSONArray();
        if (svc == null) return "[]";
        try {
            Bundle b = getPurchases(act.getPackageName());
            if (b == null || b.getInt("RESPONSE_CODE", 6) != 0) return "[]";
            ArrayList<String> d = b.getStringArrayList("INAPP_PURCHASE_DATA_LIST"), s = b.getStringArrayList("INAPP_DATA_SIGNATURE_LIST");
            if (d != null && s != null) for (int i = 0; i < d.size() && i < s.size(); i++) out.put(new JSONObject().put("data", d.get(i)).put("sig", s.get(i)));
        } catch (Exception e) { }
        return out.toString();
    }

    /** After the server registered the purchase, consume it so the plan can be bought again. */
    @JavascriptInterface public void consume(final String token) {
        new Thread(new Runnable() { public void run() {
            try { if (svc != null) consumePurchase(act.getPackageName(), token); } catch (Exception e) { }
        }}).start();
    }
}
