package com.arindemaurice.raina;

import android.app.Activity;
import android.app.AlertDialog;
import android.content.Intent;
import android.content.pm.PackageInfo;
import android.net.Uri;
import android.os.Build;
import android.os.Environment;
import android.os.Handler;
import android.os.Looper;
import android.provider.Settings;
import android.widget.Toast;

import org.json.JSONArray;
import org.json.JSONObject;

import java.io.BufferedReader;
import java.io.File;
import java.io.FileOutputStream;
import java.io.InputStream;
import java.io.InputStreamReader;
import java.net.HttpURLConnection;
import java.net.URL;
import java.nio.charset.StandardCharsets;

/**
 * In-Place GitHub Release APK Update Checker & Installer for RAINA Android.
 * Author: Arinde Maurice
 *
 * Uses the same package ID (com.arindemaurice.raina) and Arinde Maurice signing key
 * so older installed phones update directly in place without losing local memories or settings.
 */
public class AppUpdateChecker {
    private static final String LATEST_RELEASE_API = "https://api.github.com/repos/arindemaurice/RAINA/releases/latest";

    public static class ReleaseInfo {
        public final String tag;
        public final String version;
        public final String apkUrl;
        public final String apkName;
        public final String notes;

        public ReleaseInfo(String tag, String version, String apkUrl, String apkName, String notes) {
            this.tag = tag;
            this.version = version;
            this.apkUrl = apkUrl;
            this.apkName = apkName;
            this.notes = notes;
        }
    }

    public static String getInstalledVersion(Activity act) {
        try {
            PackageInfo pi = act.getPackageManager().getPackageInfo(act.getPackageName(), 0);
            return pi.versionName != null ? pi.versionName : "1.1.0";
        } catch (Exception ignored) {
            return "1.1.0";
        }
    }

    public static int getInstalledVersionCode(Activity act) {
        try {
            PackageInfo pi = act.getPackageManager().getPackageInfo(act.getPackageName(), 0);
            if (Build.VERSION.SDK_INT >= 28) {
                return (int) pi.getLongVersionCode();
            }
            return pi.versionCode;
        } catch (Exception ignored) {
            return 8;
        }
    }

    public static int compareSemver(String a, String b) {
        String ca = a.replaceAll("[^0-9.]", "");
        String cb = b.replaceAll("[^0-9.]", "");
        String[] pa = ca.split("\\.");
        String[] pb = cb.split("\\.");
        int len = Math.max(pa.length, pb.length);
        for (int i = 0; i < len; i++) {
            int va = (i < pa.length && !pa[i].isEmpty()) ? parseSafe(pa[i]) : 0;
            int vb = (i < pb.length && !pb[i].isEmpty()) ? parseSafe(pb[i]) : 0;
            if (va != vb) return Integer.compare(va, vb);
        }
        return 0;
    }

    private static int parseSafe(String s) {
        try { return Integer.parseInt(s); } catch (Exception e) { return 0; }
    }

    public static void checkAndPromptUpdate(final Activity act, final boolean silentIfCurrent) {
        final Handler ui = new Handler(Looper.getMainLooper());
        if (!OnlineLlamaClient.isOnline(act)) {
            if (!silentIfCurrent) {
                Toast.makeText(act, "You're offline — connect to Wi-Fi or mobile data to check for RAINA updates.", Toast.LENGTH_SHORT).show();
            }
            return;
        }
        final String currentVer = getInstalledVersion(act);
        if (!silentIfCurrent) {
            Toast.makeText(act, "Checking GitHub for RAINA updates...", Toast.LENGTH_SHORT).show();
        }
        new Thread(() -> {
            final ReleaseInfo info = fetchLatestApkRelease();
            ui.post(() -> {
                if (act.isFinishing()) return;
                if (info == null) {
                    if (!silentIfCurrent) {
                        Toast.makeText(act, "Could not reach GitHub Releases right now. Current version: v" + currentVer, Toast.LENGTH_SHORT).show();
                    }
                    return;
                }
                boolean newer = compareSemver(info.version, currentVer) > 0;
                if (!newer) {
                    if (!silentIfCurrent) {
                        new AlertDialog.Builder(act, android.R.style.Theme_Material_Dialog_Alert)
                                .setTitle("RAINA is Up to Date")
                                .setMessage("Installed: v" + currentVer + " (build " + getInstalledVersionCode(act) + ")\nLatest GitHub release: " + info.tag + "\n\nAll existing memories and profiles are preserved.")
                                .setPositiveButton("OK", null)
                                .setNeutralButton("Reinstall APK", (d, w) -> downloadAndInstallApk(act, info))
                                .show();
                    }
                    return;
                }
                new AlertDialog.Builder(act, android.R.style.Theme_Material_Dialog_Alert)
                        .setTitle("RAINA Update Available: " + info.tag)
                        .setMessage("Current: v" + currentVer + " \u2192 New: v" + info.version + "\n\nInstalls directly over your existing app—all memories, profiles, and settings stay intact.\n\n" + info.notes)
                        .setPositiveButton("Download & Update", (d, w) -> downloadAndInstallApk(act, info))
                        .setNegativeButton("Later", null)
                        .show();
            });
        }).start();
    }

    private static ReleaseInfo fetchLatestApkRelease() {
        HttpURLConnection conn = null;
        try {
            conn = (HttpURLConnection) new URL(LATEST_RELEASE_API).openConnection();
            conn.setConnectTimeout(5000);
            conn.setReadTimeout(8000);
            conn.setRequestProperty("Accept", "application/vnd.github+json");
            conn.setRequestProperty("User-Agent", "RAINA-Android-Updater/1.1.0");
            if (conn.getResponseCode() != 200) return null;

            StringBuilder sb = new StringBuilder();
            try (BufferedReader br = new BufferedReader(new InputStreamReader(conn.getInputStream(), StandardCharsets.UTF_8))) {
                String ln;
                while ((ln = br.readLine()) != null) sb.append(ln);
            }
            JSONObject rel = new JSONObject(sb.toString());
            String tag = rel.optString("tag_name", "v1.1.0");
            String ver = tag.replaceFirst("^[vV]", "");
            String rawNotes = rel.optString("body", "Bug fixes and improvements.").trim();
            if (rawNotes.length() > 280) rawNotes = rawNotes.substring(0, 277) + "...";

            JSONArray assets = rel.optJSONArray("assets");
            String bestUrl = null;
            String bestName = null;
            if (assets != null) {
                for (int i = 0; i < assets.length(); i++) {
                    JSONObject a = assets.getJSONObject(i);
                    String name = a.optString("name", "");
                    String url = a.optString("browser_download_url", "");
                    if (name.toLowerCase().endsWith(".apk") && url.startsWith("https://")) {
                        if (name.contains("1.1") || name.contains(ver) || bestUrl == null) {
                            bestUrl = url;
                            bestName = name;
                        }
                    }
                }
            }
            if (bestUrl == null) return null;
            return new ReleaseInfo(tag, ver, bestUrl, bestName, rawNotes);
        } catch (Exception ignored) {
            return null;
        } finally {
            if (conn != null) conn.disconnect();
        }
    }

    public static void downloadAndInstallApk(final Activity act, final ReleaseInfo info) {
        if (Build.VERSION.SDK_INT >= 26 && !act.getPackageManager().canRequestPackageInstalls()) {
            new AlertDialog.Builder(act, android.R.style.Theme_Material_Dialog_Alert)
                    .setTitle("Allow In-App RAINA Updates")
                    .setMessage("Enable 'Install unknown apps' once for RAINA so future updates install smoothly over your current version.")
                    .setPositiveButton("Open Setting", (d, w) -> {
                        Intent i = new Intent(Settings.ACTION_MANAGE_UNKNOWN_APP_SOURCES, Uri.parse("package:" + act.getPackageName()));
                        act.startActivity(i);
                    })
                    .setNegativeButton("Cancel", null)
                    .show();
            return;
        }

        final Handler ui = new Handler(Looper.getMainLooper());
        Toast.makeText(act, "Downloading " + info.apkName + "...", Toast.LENGTH_LONG).show();

        new Thread(() -> {
            HttpURLConnection conn = null;
            try {
                File dir = act.getExternalFilesDir(Environment.DIRECTORY_DOWNLOADS);
                if (dir == null) dir = new File(act.getCacheDir(), "updates");
                if (!dir.exists()) dir.mkdirs();
                final File outApk = new File(dir, "RAINA-Update.apk");

                conn = (HttpURLConnection) new URL(info.apkUrl).openConnection();
                conn.setInstanceFollowRedirects(true);
                conn.setConnectTimeout(8000);
                conn.setReadTimeout(30000);
                conn.setRequestProperty("User-Agent", "RAINA-Android-Updater/1.1.0");
                if (conn.getResponseCode() != 200) {
                    throw new RuntimeException("HTTP " + conn.getResponseCode());
                }

                try (InputStream is = conn.getInputStream(); FileOutputStream fos = new FileOutputStream(outApk)) {
                    byte[] buf = new byte[16384];
                    int n;
                    while ((n = is.read(buf)) != -1) {
                        fos.write(buf, 0, n);
                    }
                }

                ui.post(() -> {
                    if (act.isFinishing()) return;
                    try {
                        Uri apkUri = RainaApkFileProvider.uriForApk(outApk);
                        Intent install = new Intent(Intent.ACTION_VIEW);
                        install.setDataAndType(apkUri, "application/vnd.android.package-archive");
                        install.addFlags(Intent.FLAG_GRANT_READ_URI_PERMISSION | Intent.FLAG_ACTIVITY_NEW_TASK);
                        act.startActivity(install);
                    } catch (Exception e) {
                        Toast.makeText(act, "Couldn't launch installer: " + e.getMessage(), Toast.LENGTH_LONG).show();
                    }
                });
            } catch (Exception e) {
                ui.post(() -> Toast.makeText(act, "Update download failed: " + e.getMessage(), Toast.LENGTH_LONG).show());
            } finally {
                if (conn != null) conn.disconnect();
            }
        }).start();
    }
}
