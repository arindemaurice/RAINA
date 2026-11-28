package com.arindemaurice.raina;

import android.content.Context;
import android.net.ConnectivityManager;
import android.net.Network;
import android.net.NetworkCapabilities;

import org.json.JSONObject;

import java.io.BufferedReader;
import java.io.InputStreamReader;
import java.net.DatagramPacket;
import java.net.DatagramSocket;
import java.net.HttpURLConnection;
import java.net.Inet4Address;
import java.net.InetAddress;
import java.net.InterfaceAddress;
import java.net.NetworkInterface;
import java.net.URL;
import java.util.Collections;

/**
 * Zero-Config Shared-Wi-Fi Peer Discovery for RAINA Android.
 * Author: Arinde Maurice
 *
 * Strict rule: Android runs 100% standalone by default and ONLY connects to RAINA Desktop
 * when the phone and PC share the same Wi-Fi network or local Wi-Fi hotspot!
 */
public class WifiPeerDiscovery {
    public static final int DISCOVERY_PORT = 8767;
    private static final byte[] MAGIC = "RAINA_DISCOVER_V1".getBytes();

    public static class PeerInfo {
        public final String baseUrl;
        public final String hostname;
        public final String model;
        public final String pose;

        public PeerInfo(String baseUrl, String hostname, String model, String pose) {
            this.baseUrl = baseUrl;
            this.hostname = hostname;
            this.model = model;
            this.pose = pose;
        }
    }

    /** Returns true ONLY when the phone is connected to Wi-Fi or hosting a local Wi-Fi hotspot. */
    public static boolean isOnWifiOrHotspot(Context ctx) {
        try {
            ConnectivityManager cm = (ConnectivityManager) ctx.getSystemService(Context.CONNECTIVITY_SERVICE);
            if (cm != null) {
                Network active = cm.getActiveNetwork();
                if (active != null) {
                    NetworkCapabilities caps = cm.getNetworkCapabilities(active);
                    if (caps != null && caps.hasTransport(NetworkCapabilities.TRANSPORT_WIFI)) {
                        return true;
                    }
                }
            }
            for (NetworkInterface nif : Collections.list(NetworkInterface.getNetworkInterfaces())) {
                if (!nif.isUp() || nif.isLoopback()) continue;
                String name = nif.getName().toLowerCase();
                if (name.startsWith("wlan") || name.startsWith("ap") || name.startsWith("swlan") || name.startsWith("rndis")) {
                    for (InetAddress addr : Collections.list(nif.getInetAddresses())) {
                        if (addr instanceof Inet4Address && addr.isSiteLocalAddress()) {
                            return true;
                        }
                    }
                }
            }
        } catch (Exception ignored) {
        }
        return false;
    }

    public static String getLocalWifiIp() {
        try {
            for (NetworkInterface nif : Collections.list(NetworkInterface.getNetworkInterfaces())) {
                if (!nif.isUp() || nif.isLoopback()) continue;
                String name = nif.getName().toLowerCase();
                if (name.startsWith("wlan") || name.startsWith("ap") || name.startsWith("swlan")) {
                    for (InetAddress addr : Collections.list(nif.getInetAddresses())) {
                        if (addr instanceof Inet4Address && addr.isSiteLocalAddress()) {
                            return addr.getHostAddress();
                        }
                    }
                }
            }
        } catch (Exception ignored) {
        }
        return null;
    }

    /**
     * Discovers RAINA Desktop ONLY if the phone is currently sharing Wi-Fi / Hotspot.
     * Never touches cellular data or external servers.
     */
    public static PeerInfo discoverOnSharedWifi(Context ctx, String cachedIp, int cachedPort) {
        if (!isOnWifiOrHotspot(ctx)) {
            return null;
        }

        // 1. Fast check if cached LAN IP is still alive on this same Wi-Fi
        if (cachedIp != null && !cachedIp.trim().isEmpty()) {
            PeerInfo hit = probeStatus("http://" + cachedIp.trim() + ":" + cachedPort);
            if (hit != null) return hit;
        }

        // 2. Zero-config UDP broadcast discovery on local Wi-Fi subnet (port 8767)
        try (DatagramSocket sock = new DatagramSocket()) {
            sock.setBroadcast(true);
            sock.setSoTimeout(550);

            for (NetworkInterface nif : Collections.list(NetworkInterface.getNetworkInterfaces())) {
                if (!nif.isUp() || nif.isLoopback()) continue;
                for (InterfaceAddress ia : nif.getInterfaceAddresses()) {
                    InetAddress bcast = ia.getBroadcast();
                    if (bcast != null) {
                        try {
                            sock.send(new DatagramPacket(MAGIC, MAGIC.length, bcast, DISCOVERY_PORT));
                        } catch (Exception ignored) {
                        }
                    }
                }
            }
            try {
                sock.send(new DatagramPacket(MAGIC, MAGIC.length, InetAddress.getByName("255.255.255.255"), DISCOVERY_PORT));
            } catch (Exception ignored) {
            }

            byte[] buf = new byte[512];
            DatagramPacket resp = new DatagramPacket(buf, buf.length);
            sock.receive(resp);
            String txt = new String(resp.getData(), 0, resp.getLength(), "UTF-8");
            JSONObject j = new JSONObject(txt);
            if ("RAINA_PEER_V1".equals(j.optString("magic"))) {
                String ip = resp.getAddress().getHostAddress();
                int port = j.optInt("port", 8765);
                PeerInfo verified = probeStatus("http://" + ip + ":" + port);
                if (verified != null) return verified;
            }
        } catch (Exception ignored) {
        }
        return null;
    }

    public static PeerInfo probeStatus(String baseUrl) {
        try {
            HttpURLConnection c = (HttpURLConnection) new URL(baseUrl + "/api/status").openConnection();
            c.setConnectTimeout(900);
            c.setReadTimeout(1200);
            c.setRequestMethod("GET");
            if (c.getResponseCode() != 200) return null;
            BufferedReader r = new BufferedReader(new InputStreamReader(c.getInputStream()));
            StringBuilder sb = new StringBuilder();
            String ln;
            while ((ln = r.readLine()) != null) sb.append(ln);
            r.close();
            JSONObject j = new JSONObject(sb.toString());
            if (j.optBoolean("ok", false)) {
                return new PeerInfo(
                        baseUrl,
                        j.optString("hostname", "PC"),
                        j.optString("model", "Local Llama"),
                        j.optString("pose", "ready")
                );
            }
        } catch (Exception ignored) {
        }
        return null;
    }
}
