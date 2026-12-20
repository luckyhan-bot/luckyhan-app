package com.luckyhan.crema;

import java.io.IOException;
import java.net.InetAddress;
import java.net.Socket;

import javax.net.ssl.SSLSocket;
import javax.net.ssl.SSLSocketFactory;

/** 안드로이드 4.4 에서 꺼져 있는 TLS 1.2 를 켜 주는 포장 (요즘 사이트 접속용) */
class Tls12SocketFactory extends SSLSocketFactory {
    private final SSLSocketFactory base;

    Tls12SocketFactory(SSLSocketFactory base) { this.base = base; }

    private Socket patch(Socket s) {
        if (s instanceof SSLSocket) {
            SSLSocket ss = (SSLSocket) s;
            java.util.List<String> ok = new java.util.ArrayList<String>();
            for (String p : ss.getSupportedProtocols()) if (p.startsWith("TLS")) ok.add(p);
            if (!ok.isEmpty()) ss.setEnabledProtocols(ok.toArray(new String[0]));
        }
        return s;
    }

    @Override public String[] getDefaultCipherSuites() { return base.getDefaultCipherSuites(); }
    @Override public String[] getSupportedCipherSuites() { return base.getSupportedCipherSuites(); }
    @Override public Socket createSocket(Socket s, String host, int port, boolean autoClose) throws IOException {
        return patch(base.createSocket(s, host, port, autoClose));
    }
    @Override public Socket createSocket(String host, int port) throws IOException { return patch(base.createSocket(host, port)); }
    @Override public Socket createSocket(String host, int port, InetAddress lh, int lp) throws IOException {
        return patch(base.createSocket(host, port, lh, lp));
    }
    @Override public Socket createSocket(InetAddress host, int port) throws IOException { return patch(base.createSocket(host, port)); }
    @Override public Socket createSocket(InetAddress a, int port, InetAddress la, int lp) throws IOException {
        return patch(base.createSocket(a, port, la, lp));
    }
}
