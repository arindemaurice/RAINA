package com.arindemaurice.raina;

import android.app.ActivityManager;
import android.content.Context;
import android.content.Intent;
import android.content.IntentFilter;
import android.content.pm.PackageManager;
import android.content.pm.ResolveInfo;
import android.media.AudioManager;
import android.net.Uri;
import android.os.BatteryManager;
import android.os.Build;
import android.os.Environment;
import android.os.StatFs;
import android.provider.AlarmClock;
import android.provider.Settings;

import java.io.File;
import java.util.ArrayList;
import java.util.Collections;
import java.util.Comparator;
import java.util.List;
import java.util.Locale;

/**
 * Standalone Android Phone Management System for RAINA.
 * Author: Arinde Maurice
 *
 * Provides 100% real on-device hardware telemetry, app management, phone audio/volume control,
 * storage/folder inspection, memory cache cleanup, and quick Android system panel launchers.
 */
public class PhoneSystemManager {
    private final Context ctx;

    public static class TelemetrySnapshot {
        public final int batteryPct;
        public final boolean charging;
        public final float tempCelsius;
        public final int voltageMv;
        public final double ramUsedGb;
        public final double ramTotalGb;
        public final int ramPercent;
        public final boolean lowMemory;
        public final double storageUsedGb;
        public final double storageFreeGb;
        public final double storageTotalGb;
        public final int storagePercent;
        public final String deviceModel;
        public final String androidVersion;
        public final String wifiIp;

        public TelemetrySnapshot(
                int batteryPct, boolean charging, float tempCelsius, int voltageMv,
                double ramUsedGb, double ramTotalGb, int ramPercent, boolean lowMemory,
                double storageUsedGb, double storageFreeGb, double storageTotalGb, int storagePercent,
                String deviceModel, String androidVersion, String wifiIp
        ) {
            this.batteryPct = batteryPct;
            this.charging = charging;
            this.tempCelsius = tempCelsius;
            this.voltageMv = voltageMv;
            this.ramUsedGb = ramUsedGb;
            this.ramTotalGb = ramTotalGb;
            this.ramPercent = ramPercent;
            this.lowMemory = lowMemory;
            this.storageUsedGb = storageUsedGb;
            this.storageFreeGb = storageFreeGb;
            this.storageTotalGb = storageTotalGb;
            this.storagePercent = storagePercent;
            this.deviceModel = deviceModel;
            this.androidVersion = androidVersion;
            this.wifiIp = wifiIp;
        }
    }

    public static class AppEntry {
        public final String label;
        public final String packageName;

        public AppEntry(String label, String packageName) {
            this.label = label;
            this.packageName = packageName;
        }
    }

    public PhoneSystemManager(Context context) {
        this.ctx = context.getApplicationContext();
    }

    public TelemetrySnapshot sampleTelemetry() {
        Intent bat = ctx.registerReceiver(null, new IntentFilter(Intent.ACTION_BATTERY_CHANGED));
        int pct = -1;
        boolean charging = false;
        float tempC = 0f;
        int volt = 0;
        if (bat != null) {
            int level = bat.getIntExtra(BatteryManager.EXTRA_LEVEL, -1);
            int scale = bat.getIntExtra(BatteryManager.EXTRA_SCALE, -1);
            if (level >= 0 && scale > 0) pct = Math.round(level * 100f / scale);
            int st = bat.getIntExtra(BatteryManager.EXTRA_STATUS, -1);
            charging = (st == BatteryManager.BATTERY_STATUS_CHARGING || st == BatteryManager.BATTERY_STATUS_FULL);
            int rawTemp = bat.getIntExtra(BatteryManager.EXTRA_TEMPERATURE, 0);
            if (rawTemp > 0) tempC = rawTemp / 10.0f;
            volt = bat.getIntExtra(BatteryManager.EXTRA_VOLTAGE, 0);
        }

        ActivityManager am = (ActivityManager) ctx.getSystemService(Context.ACTIVITY_SERVICE);
        ActivityManager.MemoryInfo mi = new ActivityManager.MemoryInfo();
        if (am != null) am.getMemoryInfo(mi);
        double ramTot = mi.totalMem / (1024.0 * 1024.0 * 1024.0);
        double ramUsed = Math.max(0.0, (mi.totalMem - mi.availMem) / (1024.0 * 1024.0 * 1024.0));
        int ramPct = mi.totalMem > 0 ? (int) Math.round(((mi.totalMem - mi.availMem) * 100.0) / mi.totalMem) : 0;

        StatFs stat = new StatFs(Environment.getDataDirectory().getPath());
        double totBytes = (double) stat.getTotalBytes();
        double freeBytes = (double) stat.getAvailableBytes();
        double usedBytes = Math.max(0.0, totBytes - freeBytes);
        double stTot = totBytes / (1024.0 * 1024.0 * 1024.0);
        double stFree = freeBytes / (1024.0 * 1024.0 * 1024.0);
        double stUsed = usedBytes / (1024.0 * 1024.0 * 1024.0);
        int stPct = totBytes > 0 ? (int) Math.round((usedBytes * 100.0) / totBytes) : 0;

        String model = Build.MANUFACTURER + " " + Build.MODEL;
        String ver = "Android " + Build.VERSION.RELEASE + " (SDK " + Build.VERSION.SDK_INT + ")";
        String wifi = WifiPeerDiscovery.getLocalWifiIp();
        return new TelemetrySnapshot(
                pct, charging, tempC, volt,
                ramUsed, ramTot, ramPct, mi.lowMemory,
                stUsed, stFree, stTot, stPct,
                model, ver, wifi
        );
    }

    public List<AppEntry> listLaunchableApps(String filterQuery) {
        String q = filterQuery == null ? "" : filterQuery.trim().toLowerCase(Locale.ROOT);
        PackageManager pm = ctx.getPackageManager();
        Intent mainIntent = new Intent(Intent.ACTION_MAIN, null);
        mainIntent.addCategory(Intent.CATEGORY_LAUNCHER);
        List<ResolveInfo> raw = pm.queryIntentActivities(mainIntent, 0);
        List<AppEntry> out = new ArrayList<>();
        List<String> seen = new ArrayList<>();
        for (ResolveInfo ri : raw) {
            if (ri.activityInfo == null) continue;
            String pkg = ri.activityInfo.packageName;
            if (seen.contains(pkg) || ctx.getPackageName().equals(pkg)) continue;
            seen.add(pkg);
            String label = String.valueOf(ri.loadLabel(pm));
            if (q.isEmpty() || label.toLowerCase(Locale.ROOT).contains(q) || pkg.toLowerCase(Locale.ROOT).contains(q)) {
                out.add(new AppEntry(label, pkg));
            }
        }
        Collections.sort(out, new Comparator<AppEntry>() {
            @Override
            public int compare(AppEntry a, AppEntry b) {
                return a.label.compareToIgnoreCase(b.label);
            }
        });
        return out;
    }

    public boolean launchPackage(String packageName) {
        try {
            Intent i = ctx.getPackageManager().getLaunchIntentForPackage(packageName);
            if (i != null) {
                i.addFlags(Intent.FLAG_ACTIVITY_NEW_TASK);
                ctx.startActivity(i);
                return true;
            }
        } catch (Exception ignored) {
        }
        return false;
    }

    public void openAppDetailsSettings(String packageName) {
        try {
            Intent i = new Intent(Settings.ACTION_APPLICATION_DETAILS_SETTINGS);
            i.setData(Uri.parse("package:" + packageName));
            i.addFlags(Intent.FLAG_ACTIVITY_NEW_TASK);
            ctx.startActivity(i);
        } catch (Exception ignored) {
        }
    }

    public String adjustPhoneVolume(String direction) {
        AudioManager am = (AudioManager) ctx.getSystemService(Context.AUDIO_SERVICE);
        if (am == null) return "Audio manager unavailable.";
        String d = direction.toLowerCase(Locale.ROOT);
        if ("mute".equals(d)) {
            if (Build.VERSION.SDK_INT >= 23) {
                am.adjustStreamVolume(AudioManager.STREAM_MUSIC, AudioManager.ADJUST_TOGGLE_MUTE, AudioManager.FLAG_SHOW_UI);
            } else {
                am.setStreamVolume(AudioManager.STREAM_MUSIC, 0, AudioManager.FLAG_SHOW_UI);
            }
            return "Toggled phone media mute.";
        }
        int adj = "up".equals(d) ? AudioManager.ADJUST_RAISE : AudioManager.ADJUST_LOWER;
        am.adjustStreamVolume(AudioManager.STREAM_MUSIC, adj, AudioManager.FLAG_SHOW_UI);
        am.adjustStreamVolume(AudioManager.STREAM_MUSIC, adj, 0);
        int cur = am.getStreamVolume(AudioManager.STREAM_MUSIC);
        int max = am.getStreamMaxVolume(AudioManager.STREAM_MUSIC);
        return "Phone media volume: " + cur + " / " + max + ".";
    }

    public int getStreamPercent(int stream) {
        AudioManager am = (AudioManager) ctx.getSystemService(Context.AUDIO_SERVICE);
        if (am == null) return 50;
        int max = Math.max(1, am.getStreamMaxVolume(stream));
        return Math.round(am.getStreamVolume(stream) * 100f / max);
    }

    public void setStreamPercent(int stream, int pct) {
        AudioManager am = (AudioManager) ctx.getSystemService(Context.AUDIO_SERVICE);
        if (am == null) return;
        int max = am.getStreamMaxVolume(stream);
        int vol = Math.max(0, Math.min(max, Math.round((pct / 100f) * max)));
        try {
            am.setStreamVolume(stream, vol, 0);
        } catch (SecurityException ignored) {
        }
    }

    public String cleanAppCacheAndOptimize() {
        long freedBytes = clearDir(ctx.getCacheDir()) + clearDir(ctx.getExternalCacheDir());
        Runtime.getRuntime().gc();
        TelemetrySnapshot snap = sampleTelemetry();
        return String.format(
                Locale.US,
                "Cleaned %.1f KB of temporary cache & ran GC. Available phone RAM: %.2f GB free (%d%% used).",
                freedBytes / 1024.0,
                Math.max(0.0, snap.ramTotalGb - snap.ramUsedGb),
                snap.ramPercent
        );
    }

    private long clearDir(File dir) {
        if (dir == null || !dir.isDirectory()) return 0;
        long bytes = 0;
        File[] children = dir.listFiles();
        if (children != null) {
            for (File f : children) {
                if (f.isDirectory()) {
                    bytes += clearDir(f);
                } else {
                    long len = f.length();
                    if (f.delete()) bytes += len;
                }
            }
        }
        return bytes;
    }

    public String inspectPhoneFolder(String folderType) {
        File dir;
        String t = folderType == null ? "" : folderType.toLowerCase(Locale.ROOT);
        if (t.contains("download")) {
            dir = Environment.getExternalStoragePublicDirectory(Environment.DIRECTORY_DOWNLOADS);
        } else if (t.contains("doc")) {
            dir = Environment.getExternalStoragePublicDirectory(Environment.DIRECTORY_DOCUMENTS);
        } else if (t.contains("pic") || t.contains("photo") || t.contains("dcim")) {
            dir = Environment.getExternalStoragePublicDirectory(Environment.DIRECTORY_DCIM);
        } else {
            dir = ctx.getExternalFilesDir(null);
            if (dir == null) dir = ctx.getFilesDir();
        }
        if (dir == null || !dir.exists()) {
            return "Folder is empty or requires storage access.";
        }
        File[] files = dir.listFiles();
        if (files == null || files.length == 0) {
            return dir.getName() + " (" + dir.getAbsolutePath() + ") — 0 accessible items.";
        }
        StringBuilder sb = new StringBuilder();
        sb.append(dir.getName()).append(" (").append(files.length).append(" items): ");
        int shown = Math.min(files.length, 10);
        for (int i = 0; i < shown; i++) {
            if (i > 0) sb.append(", ");
            sb.append(files[i].getName());
        }
        if (files.length > shown) sb.append(" ...");
        return sb.toString();
    }

    public void openSystemPanel(String which) {
        String action;
        String w = which.toLowerCase(Locale.ROOT);
        if ("wifi".equals(w)) {
            action = Build.VERSION.SDK_INT >= 29 ? "android.settings.panel.action.WIFI" : Settings.ACTION_WIFI_SETTINGS;
        } else if ("bluetooth".equals(w)) {
            action = Settings.ACTION_BLUETOOTH_SETTINGS;
        } else if ("display".equals(w)) {
            action = Settings.ACTION_DISPLAY_SETTINGS;
        } else if ("battery".equals(w)) {
            action = Settings.ACTION_BATTERY_SAVER_SETTINGS;
        } else if ("storage".equals(w)) {
            action = Settings.ACTION_INTERNAL_STORAGE_SETTINGS;
        } else if ("sound".equals(w)) {
            action = Settings.ACTION_SOUND_SETTINGS;
        } else if ("apps".equals(w)) {
            action = Settings.ACTION_APPLICATION_SETTINGS;
        } else if ("alarms".equals(w)) {
            action = AlarmClock.ACTION_SHOW_ALARMS;
        } else {
            action = Settings.ACTION_SETTINGS;
        }
        try {
            Intent i = new Intent(action).addFlags(Intent.FLAG_ACTIVITY_NEW_TASK);
            ctx.startActivity(i);
        } catch (Exception e) {
            try {
                ctx.startActivity(new Intent(Settings.ACTION_SETTINGS).addFlags(Intent.FLAG_ACTIVITY_NEW_TASK));
            } catch (Exception ignored) {
            }
        }
    }
}
