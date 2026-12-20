package com.luckyhan.crema;

import android.content.Context;

import java.io.ByteArrayInputStream;
import java.io.ByteArrayOutputStream;
import java.io.InputStream;
import java.security.KeyStore;
import java.security.Provider;
import java.security.cert.Certificate;
import java.security.cert.CertificateException;
import java.security.cert.CertificateFactory;
import java.security.cert.X509Certificate;
import java.util.ArrayList;
import java.util.List;

import javax.net.ssl.SSLContext;
import javax.net.ssl.SSLSocketFactory;
import javax.net.ssl.TrustManager;
import javax.net.ssl.TrustManagerFactory;
import javax.net.ssl.X509TrustManager;

/**
 * 옛 크레마(안드로이드 4.2)에서도 요즘 사이트에 접속할 수 있게 하는 연결 방법들.
 * 앞에서부터 차례로 시도: 1) Conscrypt(최신 TLS) 2) 기기 TLS 1.2 3) 기기 기본
 * 인증서는 기기 목록 + 최신 루트 목록(res/raw/cacert.pem) 중 하나라도 믿으면 통과.
 */
final class Net {
    static final List<String> setupErrors = new ArrayList<String>();
    private static List<SSLSocketFactory> list;
    private static List<String> names;

    static synchronized List<SSLSocketFactory> factories(Context ctx) {
        if (list != null) return list;
        list = new ArrayList<SSLSocketFactory>();
        names = new ArrayList<String>();
        X509TrustManager tm = null;
        try {
            tm = new CombinedTrust(system(), bundled(ctx));
        } catch (Throwable e) {
            setupErrors.add("인증서 목록: " + e);
        }
        TrustManager[] tms = tm == null ? null : new TrustManager[]{tm};
        try {
            Provider p = org.conscrypt.Conscrypt.newProvider();
            SSLContext sc = SSLContext.getInstance("TLS", p);
            sc.init(null, tms, null);
            list.add(new Tls12SocketFactory(sc.getSocketFactory()));
            names.add("conscrypt");
        } catch (Throwable e) {
            setupErrors.add("conscrypt: " + e);
        }
        try {
            SSLContext sc = SSLContext.getInstance("TLSv1.2");
            sc.init(null, tms, null);
            list.add(new Tls12SocketFactory(sc.getSocketFactory()));
            names.add("tls12");
        } catch (Throwable e) {
            setupErrors.add("tls12: " + e);
        }
        list.add(null); // 기기 기본
        names.add("default");
        return list;
    }

    static String name(int i) { return names != null && i < names.size() ? names.get(i) : "?"; }

    private static X509TrustManager system() throws Exception {
        TrustManagerFactory f = TrustManagerFactory.getInstance(TrustManagerFactory.getDefaultAlgorithm());
        f.init((KeyStore) null);
        for (TrustManager t : f.getTrustManagers()) if (t instanceof X509TrustManager) return (X509TrustManager) t;
        return null;
    }

    /** 최신 루트 인증서를 하나씩 읽음 (옛 기기가 못 읽는 인증서는 건너뜀) */
    private static X509TrustManager bundled(Context ctx) throws Exception {
        InputStream in = ctx.getResources().openRawResource(R.raw.cacert);
        ByteArrayOutputStream bo = new ByteArrayOutputStream();
        byte[] buf = new byte[8192];
        int n;
        while ((n = in.read(buf)) > 0) bo.write(buf, 0, n);
        in.close();
        String all = bo.toString("US-ASCII");
        CertificateFactory cf = CertificateFactory.getInstance("X.509");
        KeyStore ks = KeyStore.getInstance(KeyStore.getDefaultType());
        ks.load(null, null);
        int ok = 0, bad = 0, from = 0;
        String B = "-----BEGIN CERTIFICATE-----", E = "-----END CERTIFICATE-----";
        while (true) {
            int a = all.indexOf(B, from);
            if (a < 0) break;
            int b = all.indexOf(E, a);
            if (b < 0) break;
            String pem = all.substring(a, b + E.length());
            from = b + E.length();
            try {
                Certificate c = cf.generateCertificate(new ByteArrayInputStream(pem.getBytes("US-ASCII")));
                ks.setCertificateEntry("ca" + ok, c);
                ok++;
            } catch (Throwable e) {
                bad++;
            }
        }
        if (bad > 0) setupErrors.add("인증서 " + ok + "개 읽음, " + bad + "개 건너뜀");
        TrustManagerFactory f = TrustManagerFactory.getInstance(TrustManagerFactory.getDefaultAlgorithm());
        f.init(ks);
        for (TrustManager t : f.getTrustManagers()) if (t instanceof X509TrustManager) return (X509TrustManager) t;
        return null;
    }

    private static final class CombinedTrust implements X509TrustManager {
        private final X509TrustManager a, b;

        CombinedTrust(X509TrustManager a, X509TrustManager b) { this.a = a; this.b = b; }

        @Override public void checkClientTrusted(X509Certificate[] chain, String authType) throws CertificateException {
            if (a != null) a.checkClientTrusted(chain, authType); else if (b != null) b.checkClientTrusted(chain, authType);
        }

        @Override public void checkServerTrusted(X509Certificate[] chain, String authType) throws CertificateException {
            CertificateException first = null;
            if (b != null) {
                try { b.checkServerTrusted(chain, authType); return; } catch (CertificateException e) { first = e; }
            }
            if (a != null) {
                try { a.checkServerTrusted(chain, authType); return; } catch (CertificateException e) { if (first == null) first = e; }
            }
            throw first != null ? first : new CertificateException("no trust manager");
        }

        @Override public X509Certificate[] getAcceptedIssuers() {
            List<X509Certificate> all = new ArrayList<X509Certificate>();
            if (a != null) for (X509Certificate c : a.getAcceptedIssuers()) all.add(c);
            if (b != null) for (X509Certificate c : b.getAcceptedIssuers()) all.add(c);
            return all.toArray(new X509Certificate[0]);
        }
    }
}
