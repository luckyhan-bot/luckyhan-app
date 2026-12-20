package com.luckyhan.crema;

import android.content.Context;

import java.io.InputStream;
import java.security.KeyStore;
import java.security.Provider;
import java.security.cert.CertificateException;
import java.security.cert.CertificateFactory;
import java.security.cert.X509Certificate;
import java.util.ArrayList;
import java.util.Collection;
import java.util.List;

import javax.net.ssl.SSLContext;
import javax.net.ssl.SSLSocketFactory;
import javax.net.ssl.TrustManager;
import javax.net.ssl.TrustManagerFactory;
import javax.net.ssl.X509TrustManager;

/**
 * 옛 크레마(안드로이드 4.2)에서도 요즘 사이트에 접속할 수 있게:
 * 1) Conscrypt 로 TLS 1.2/1.3 과 새 암호 방식을 쓰고
 * 2) 기기 인증서 목록이 낡았으니 최신 루트 인증서 목록(res/raw/cacert.pem)도 함께 믿음.
 */
final class Net {
    private static SSLSocketFactory cached;

    static synchronized SSLSocketFactory factory(Context ctx) {
        if (cached != null) return cached;
        try {
            X509TrustManager tm = new CombinedTrust(system(), bundled(ctx));
            SSLContext sc;
            Provider p = conscrypt();
            if (p != null) sc = SSLContext.getInstance("TLS", p);
            else sc = SSLContext.getInstance("TLSv1.2");
            sc.init(null, new TrustManager[]{tm}, null);
            cached = new Tls12SocketFactory(sc.getSocketFactory());
        } catch (Throwable e) {
            cached = null;
        }
        return cached;
    }

    private static Provider conscrypt() {
        try {
            return org.conscrypt.Conscrypt.newProvider();
        } catch (Throwable e) {
            return null;
        }
    }

    private static X509TrustManager system() throws Exception {
        TrustManagerFactory f = TrustManagerFactory.getInstance(TrustManagerFactory.getDefaultAlgorithm());
        f.init((KeyStore) null);
        for (TrustManager t : f.getTrustManagers()) if (t instanceof X509TrustManager) return (X509TrustManager) t;
        return null;
    }

    private static X509TrustManager bundled(Context ctx) throws Exception {
        InputStream in = ctx.getResources().openRawResource(R.raw.cacert);
        Collection<? extends java.security.cert.Certificate> certs = CertificateFactory.getInstance("X.509").generateCertificates(in);
        in.close();
        KeyStore ks = KeyStore.getInstance(KeyStore.getDefaultType());
        ks.load(null, null);
        int i = 0;
        for (java.security.cert.Certificate c : certs) ks.setCertificateEntry("ca" + (i++), c);
        TrustManagerFactory f = TrustManagerFactory.getInstance(TrustManagerFactory.getDefaultAlgorithm());
        f.init(ks);
        for (TrustManager t : f.getTrustManagers()) if (t instanceof X509TrustManager) return (X509TrustManager) t;
        return null;
    }

    /** 기기 목록이나 최신 목록 중 하나라도 믿으면 통과 */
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
