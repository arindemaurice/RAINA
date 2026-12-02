package com.arindemaurice.raina;

import android.app.ActivityManager;
import android.content.ClipData;
import android.content.ClipboardManager;
import android.content.ContentValues;
import android.content.Context;
import android.content.Intent;
import android.content.IntentFilter;
import android.content.pm.ApplicationInfo;
import android.content.pm.PackageManager;
import android.database.Cursor;
import android.database.sqlite.SQLiteDatabase;
import android.database.sqlite.SQLiteOpenHelper;
import android.net.Uri;
import android.os.BatteryManager;
import android.os.Environment;
import android.os.StatFs;
import android.provider.AlarmClock;
import android.provider.Settings;

import org.json.JSONArray;
import org.json.JSONObject;

import java.io.BufferedReader;
import java.io.InputStreamReader;
import java.io.OutputStream;
import java.net.HttpURLConnection;
import java.net.URL;
import java.nio.charset.StandardCharsets;
import java.text.SimpleDateFormat;
import java.util.ArrayList;
import java.util.Date;
import java.util.List;
import java.util.Locale;
import java.util.regex.Matcher;
import java.util.regex.Pattern;

/**
 * RAINA 100% Standalone On-Device Android Intelligence, Memory & Phone Control Engine.
 * Author: Arinde Maurice
 *
 * Runs completely offline on the Android phone without needing a PC or internet:
 * - Persistent SQLite local memories (with secret redaction), notes/timers & conversation history
 * - All 8 Conversational Response Styles + automatic objective-based style selection
 * - Optional local on-device Llama server support (127.0.0.1:8080 if user runs local GGUF on phone)
 * - Built-in teaching, programming, math, troubleshooting & study reasoning engine
 * - Real Android phone control: launch installed apps, set phone timers, battery/RAM/storage diagnostics,
 *   open phone settings, clipboard, and media search.
 */
public class RainaStandaloneBrain extends SQLiteOpenHelper {
    public static final String[] RESPONSE_STYLES = {
            "Natural Conversation",
            "Teaching Mode",
            "Technical Mode",
            "Professional Mode",
            "Task Execution Mode",
            "Learning Mode",
            "Creative Mode",
            "Brief Mode"
    };

    private static final Pattern SECRET_RE = Pattern.compile(
            "(?i)\\b(password|passwd|secret|api[_\\s-]?key|private[_\\s-]?key)\\s*[:=]\\s*\\S+|sk-[A-Za-z0-9]{16,}"
    );

    private final Context ctx;
    private String lastTopic = "";
    private String activeUserId = "default";
    private String activeUserName = "Guest";

    public interface TimerCallback {
        void onTimerDue(String message);
    }

    public RainaStandaloneBrain(Context context) {
        super(context, "raina_standalone.db", null, 2);
        this.ctx = context.getApplicationContext();
        loadActiveUser();
    }

    @Override
    public void onCreate(SQLiteDatabase db) {
        db.execSQL("CREATE TABLE IF NOT EXISTS user_profiles (user_id TEXT PRIMARY KEY, display_name TEXT, humour_score REAL DEFAULT 0.52, active INTEGER DEFAULT 0)");
        db.execSQL("CREATE TABLE IF NOT EXISTS memories (id INTEGER PRIMARY KEY AUTOINCREMENT, user_id TEXT DEFAULT 'default', content TEXT, created_at INTEGER, UNIQUE(user_id, content))");
        db.execSQL("CREATE TABLE IF NOT EXISTS history (id INTEGER PRIMARY KEY AUTOINCREMENT, user_id TEXT DEFAULT 'default', role TEXT, content TEXT, created_at INTEGER)");
        db.execSQL("INSERT OR IGNORE INTO user_profiles(user_id, display_name, humour_score, active) VALUES ('default', 'Guest', 0.52, 1)");
    }

    @Override
    public void onUpgrade(SQLiteDatabase db, int oldV, int newV) {
        onCreate(db);
        try { db.execSQL("ALTER TABLE memories ADD COLUMN user_id TEXT DEFAULT 'default'"); } catch (Exception ignored) {}
        try { db.execSQL("ALTER TABLE history ADD COLUMN user_id TEXT DEFAULT 'default'"); } catch (Exception ignored) {}
    }

    private void loadActiveUser() {
        try {
            SQLiteDatabase db = getReadableDatabase();
            try (Cursor c = db.rawQuery("SELECT user_id, display_name FROM user_profiles WHERE active = 1 LIMIT 1", null)) {
                if (c.moveToFirst()) {
                    activeUserId = c.getString(0);
                    activeUserName = c.getString(1);
                }
            }
        } catch (Exception ignored) {}
    }

    public String switchOrCreateUser(String rawName) {
        String clean = rawName == null ? "" : rawName.trim().replaceAll("[.,!?\"']+$", "").trim();
        String uid = clean.isEmpty() || clean.equalsIgnoreCase("guest")
                ? "default"
                : clean.toLowerCase(Locale.ROOT).replaceAll("[^a-z0-9]+", "_").replaceAll("^_+|_+$", "");
        if (uid.isEmpty()) uid = "default";
        String disp = uid.equals("default") ? "Guest" : (Character.toUpperCase(clean.charAt(0)) + clean.substring(1));

        SQLiteDatabase db = getWritableDatabase();
        boolean existed = false;
        try (Cursor c = db.rawQuery("SELECT 1 FROM user_profiles WHERE user_id = ?", new String[]{uid})) {
            existed = c.moveToFirst();
        }
        db.execSQL("UPDATE user_profiles SET active = 0");
        ContentValues cv = new ContentValues();
        cv.put("user_id", uid);
        cv.put("display_name", disp);
        cv.put("active", 1);
        db.insertWithOnConflict("user_profiles", null, cv, SQLiteDatabase.CONFLICT_REPLACE);
        activeUserId = uid;
        activeUserName = disp;
        if (uid.equals("default")) {
            return "Switched to an isolated Guest profile! Tell me your name anytime to create your own profile.";
        }
        return existed
                ? ("Welcome back, " + disp + "! Switched to your private profile and memories.")
                : ("Great to meet you, " + disp + "! Created your own independent profile—your memories and chats stay strictly yours.");
    }

    public static String selectAutoStyle(String text, String configured, boolean auto) {
        if (!auto) return configured;
        String low = text.toLowerCase(Locale.ROOT).trim();
        if (low.startsWith("open ") || low.startsWith("launch ") || low.startsWith("set ") || low.startsWith("check ")) {
            return "Task Execution Mode";
        }
        if (low.contains("briefly") || low.contains("one sentence") || low.contains("in short")) {
            return "Brief Mode";
        }
        if (low.contains("help me learn") || low.contains("quiz me") || low.contains("study ")) {
            return "Learning Mode";
        }
        if (low.contains("explain ") || low.contains("teach ") || low.contains("how does ") || low.contains("step by step")) {
            return "Teaching Mode";
        }
        if (low.contains("python") || low.contains("rust") || low.contains("java") || low.contains("code")
                || low.contains("bug") || low.contains("debug") || low.contains("error") || low.contains("algorithm")) {
            return "Technical Mode";
        }
        if (low.contains("brainstorm") || low.contains("ideas") || low.contains("creative") || low.contains("imagine")) {
            return "Creative Mode";
        }
        if (low.contains("formal") || low.contains("proposal") || low.contains("email") || low.contains("professional")) {
            return "Professional Mode";
        }
        return configured;
    }

    // --- Honest Per-User Isolated Local SQLite Memory CRUD ---
    public String saveMemory(String fact) {
        String clean = fact == null ? "" : fact.trim();
        if (clean.isEmpty()) return "Tell me what you'd like me to remember.";
        if (SECRET_RE.matcher(clean).find()) {
            return "For your security, I refuse to store passwords or API keys in memory.";
        }
        SQLiteDatabase db = getWritableDatabase();
        ContentValues cv = new ContentValues();
        cv.put("user_id", activeUserId);
        cv.put("content", clean);
        cv.put("created_at", System.currentTimeMillis());
        long row = db.insertWithOnConflict("memories", null, cv, SQLiteDatabase.CONFLICT_REPLACE);
        return row != -1 ? ("Saved to " + activeUserName + "'s private phone memory: " + clean + ".") : "Couldn't verify saving to phone storage.";
    }

    public List<String> listMemories(int limit) {
        List<String> out = new ArrayList<>();
        SQLiteDatabase db = getReadableDatabase();
        try (Cursor c = db.rawQuery("SELECT content FROM memories WHERE user_id = ? ORDER BY created_at DESC LIMIT ?", new String[]{activeUserId, String.valueOf(limit)})) {
            while (c.moveToNext()) out.add(c.getString(0));
        }
        return out;
    }

    public int clearMemories() {
        return getWritableDatabase().delete("memories", "user_id = ?", new String[]{activeUserId});
    }

    public void recordTurn(String role, String content) {
        SQLiteDatabase db = getWritableDatabase();
        ContentValues cv = new ContentValues();
        cv.put("user_id", activeUserId);
        cv.put("role", role);
        cv.put("content", content);
        cv.put("created_at", System.currentTimeMillis());
        db.insert("history", null, cv);
    }

    public void clearHistory() {
        getWritableDatabase().delete("history", "user_id = ?", new String[]{activeUserId});
    }

    // --- Real Standalone Phone Device Controls ---
    public String phoneHardwareSummary() {
        IntentFilter ifilter = new IntentFilter(Intent.ACTION_BATTERY_CHANGED);
        Intent bat = ctx.registerReceiver(null, ifilter);
        int pct = -1;
        boolean charging = false;
        if (bat != null) {
            int level = bat.getIntExtra(BatteryManager.EXTRA_LEVEL, -1);
            int scale = bat.getIntExtra(BatteryManager.EXTRA_SCALE, -1);
            if (level >= 0 && scale > 0) pct = Math.round(level * 100f / scale);
            int st = bat.getIntExtra(BatteryManager.EXTRA_STATUS, -1);
            charging = (st == BatteryManager.BATTERY_STATUS_CHARGING || st == BatteryManager.BATTERY_STATUS_FULL);
        }

        ActivityManager am = (ActivityManager) ctx.getSystemService(Context.ACTIVITY_SERVICE);
        ActivityManager.MemoryInfo mi = new ActivityManager.MemoryInfo();
        if (am != null) am.getMemoryInfo(mi);
        double ramUsed = (mi.totalMem - mi.availMem) / (1024.0 * 1024.0 * 1024.0);
        double ramTot = mi.totalMem / (1024.0 * 1024.0 * 1024.0);

        StatFs stat = new StatFs(Environment.getDataDirectory().getPath());
        double freeGb = (stat.getAvailableBlocksLong() * stat.getBlockSizeLong()) / (1024.0 * 1024.0 * 1024.0);

        String wifiIp = WifiPeerDiscovery.getLocalWifiIp();
        return String.format(
                Locale.US,
                "Phone Diagnostics: Battery %s%s, RAM %.1f/%.1f GB, Free Storage %.1f GB, Wi-Fi IP: %s.",
                pct >= 0 ? (pct + "%") : "OK",
                charging ? " (charging)" : "",
                ramUsed, ramTot, freeGb,
                wifiIp != null ? wifiIp : "Not on Wi-Fi (Standalone Mode)"
        );
    }

    public String launchPhoneApp(String rawName) {
        String q = rawName.trim().toLowerCase(Locale.ROOT);
        try {
            if (q.contains("wifi setting") || q.contains("wi-fi setting")) {
                Intent i = new Intent(Settings.ACTION_WIFI_SETTINGS).addFlags(Intent.FLAG_ACTIVITY_NEW_TASK);
                ctx.startActivity(i);
                return "Opened Android Wi-Fi Settings.";
            }
            if (q.contains("bluetooth setting")) {
                Intent i = new Intent(Settings.ACTION_BLUETOOTH_SETTINGS).addFlags(Intent.FLAG_ACTIVITY_NEW_TASK);
                ctx.startActivity(i);
                return "Opened Android Bluetooth Settings.";
            }
            if (q.equals("settings") || q.equals("phone settings")) {
                Intent i = new Intent(Settings.ACTION_SETTINGS).addFlags(Intent.FLAG_ACTIVITY_NEW_TASK);
                ctx.startActivity(i);
                return "Opened Android Settings.";
            }
            if (q.equals("browser") || q.equals("google")) {
                Intent i = new Intent(Intent.ACTION_VIEW, Uri.parse("https://www.google.com")).addFlags(Intent.FLAG_ACTIVITY_NEW_TASK);
                ctx.startActivity(i);
                return "Opened your phone browser.";
            }

            PackageManager pm = ctx.getPackageManager();
            List<ApplicationInfo> apps = pm.getInstalledApplications(0);
            for (ApplicationInfo ai : apps) {
                String label = String.valueOf(pm.getApplicationLabel(ai)).toLowerCase(Locale.ROOT);
                if (label.equals(q) || label.contains(q) || ai.packageName.toLowerCase(Locale.ROOT).contains(q)) {
                    Intent launch = pm.getLaunchIntentForPackage(ai.packageName);
                    if (launch != null) {
                        launch.addFlags(Intent.FLAG_ACTIVITY_NEW_TASK);
                        ctx.startActivity(launch);
                        return "Opening " + pm.getApplicationLabel(ai) + " on your phone.";
                    }
                }
            }
        } catch (Exception e) {
            return "Couldn't open " + rawName + " automatically (" + e.getMessage() + ").";
        }
        return "I couldn't find an installed app named '" + rawName + "' on your phone.";
    }

    public String setPhoneTimer(int seconds, String label) {
        try {
            Intent i = new Intent(AlarmClock.ACTION_SET_TIMER)
                    .putExtra(AlarmClock.EXTRA_LENGTH, seconds)
                    .putExtra(AlarmClock.EXTRA_MESSAGE, label)
                    .putExtra(AlarmClock.EXTRA_SKIP_UI, true)
                    .addFlags(Intent.FLAG_ACTIVITY_NEW_TASK);
            ctx.startActivity(i);
        } catch (Exception ignored) {
        }
        if (seconds >= 60 && seconds % 60 == 0) {
            return "Timer set on your phone for " + (seconds / 60) + " minute(s).";
        }
        return "Timer set on your phone for " + seconds + " second(s).";
    }

    // --- Safe Recursive-Descent Math Evaluator ---
    public static Double tryMath(String expr) {
        String s = expr.replaceAll("(?i)^(calculate|compute|what is|what's)\\s+", "").trim();
        if (!s.matches(".*[+\\-*/^%].*") || !s.matches("[0-9+\\-*/^%().\\s]+")) return null;
        try {
            return new MathParser(s).parse();
        } catch (Exception e) {
            return null;
        }
    }

    private static class MathParser {
        final String str;
        int pos = -1, ch;
        MathParser(String str) { this.str = str; nextChar(); }
        void nextChar() { ch = (++pos < str.length()) ? str.charAt(pos) : -1; }
        boolean eat(int c) { while (ch == ' ') nextChar(); if (ch == c) { nextChar(); return true; } return false; }
        double parse() { double x = parseExpr(); if (pos < str.length()) throw new RuntimeException(); return x; }
        double parseExpr() {
            double x = parseTerm();
            for (;;) {
                if (eat('+')) x += parseTerm();
                else if (eat('-')) x -= parseTerm();
                else return x;
            }
        }
        double parseTerm() {
            double x = parseFactor();
            for (;;) {
                if (eat('*')) x *= parseFactor();
                else if (eat('/')) x /= parseFactor();
                else if (eat('%')) x %= parseFactor();
                else return x;
            }
        }
        double parseFactor() {
            if (eat('+')) return parseFactor();
            if (eat('-')) return -parseFactor();
            double x;
            int start = this.pos;
            if (eat('(')) { x = parseExpr(); eat(')'); }
            else if ((ch >= '0' && ch <= '9') || ch == '.') {
                while ((ch >= '0' && ch <= '9') || ch == '.') nextChar();
                x = Double.parseDouble(str.substring(start, this.pos));
            } else throw new RuntimeException();
            if (eat('^')) x = Math.pow(x, parseFactor());
            return x;
        }
    }

    /** Optional hook: if user runs a local GGUF Llama server on the phone itself (127.0.0.1:8080), use it! */
    private String tryOnDeviceLocalLlama(String text, String style) {
        try {
            HttpURLConnection c = (HttpURLConnection) new URL("http://127.0.0.1:8080/v1/chat/completions").openConnection();
            c.setConnectTimeout(350);
            c.setReadTimeout(12000);
            c.setRequestMethod("POST");
            c.setRequestProperty("Content-Type", "application/json; charset=utf-8");
            c.setDoOutput(true);
            JSONObject body = new JSONObject();
            JSONArray msgs = new JSONArray();
            msgs.put(new JSONObject().put("role", "system").put("content",
                    "Your name is RAINA, an offline mobile AI assistant. Answer directly in " + style + " without repeating introductions."));
            msgs.put(new JSONObject().put("role", "user").put("content", text));
            body.put("messages", msgs);
            body.put("max_tokens", 240);
            OutputStream os = c.getOutputStream();
            os.write(body.toString().getBytes(StandardCharsets.UTF_8));
            os.close();
            if (c.getResponseCode() == 200) {
                BufferedReader r = new BufferedReader(new InputStreamReader(c.getInputStream()));
                StringBuilder sb = new StringBuilder();
                String ln;
                while ((ln = r.readLine()) != null) sb.append(ln);
                r.close();
                JSONObject j = new JSONObject(sb.toString());
                return j.getJSONArray("choices").getJSONObject(0).getJSONObject("message").getString("content").trim();
            }
        } catch (Exception ignored) {
        }
        return null;
    }

    // --- Main Standalone Reasoning & Phone Action Entry Point ---
    public String processStandalone(String rawText, String activeStyle, TimerCallback timerCb) {
        String clean = rawText == null ? "" : rawText.trim();
        if (clean.isEmpty()) return "";
        String stripped = clean.replaceAll("(?i)^(?:hello\\s+raina|hey\\s+raina|hi\\s+raina|raina|please|can you)\\s*,?\\s*", "").trim();
        if (stripped.isEmpty()) {
            return activeUserName.equals("Guest") ? "Hi! I'm listening—what can I help you with?" : ("Hi " + activeUserName + "! I'm listening—go ahead.");
        }
        String low = stripped.toLowerCase(Locale.ROOT).replaceAll("[.!?]+$", "");

        recordTurn("user", clean);
        String reply = computeReply(stripped, low, activeStyle, timerCb);
        recordTurn("assistant", reply);
        return reply;
    }

    private String computeReply(String stripped, String low, String style, TimerCallback timerCb) {
        // 1. Identity & Independent Multi-User Profiles (Never assumes Maurice!)
        if (low.matches("^(what('?s| is) your name|who are you|introduce yourself)$")) {
            String greet = activeUserName.equals("Guest") ? "Hey!" : ("Hey " + activeUserName + "!");
            return greet + " I'm RAINA—your standalone offline mobile AI companion. I keep separate profiles and memories for everyone who uses me, control phone apps, and link with your PC whenever we share Wi-Fi.";
        }
        if (low.matches("^(who am i|what('?s| is) my name|whose profile is this)$")) {
            return activeUserName.equals("Guest")
                    ? "You're currently on the Guest profile—I never assume everyone is Maurice! Say 'My name is ...' to create your own personal profile."
                    : ("You're " + activeUserName + "! Your profile currently has " + listMemories(50).size() + " private memory item(s).");
        }
        if (low.matches("^(i('?m| am) (a new user|a different person|not maurice)|switch to guest)$")) {
            return switchOrCreateUser("Guest");
        }
        Matcher mSwitchUser = Pattern.compile("(?i)^(?:switch\\s+(?:user|profile)\\s+(?:to\\s+)?|new\\s+user\\s*[:\\-]?\\s*|my\\s+name\\s+is\\s+|call\\s+me\\s+|(?:hi|hello|hey)\\s*,?\\s*i(?:'m| am)\\s+)([A-Za-z][A-Za-z\\-']{1,22})$").matcher(stripped);
        if (mSwitchUser.find()) {
            String cand = mSwitchUser.group(1);
            if (!cand.toLowerCase(Locale.ROOT).matches("tired|good|fine|ready|here|working|coding|learning|raina|ryna")) {
                return switchOrCreateUser(cand);
            }
        }
        if (low.matches("^(tell me a joke|make me laugh|say something funny)$")) {
            return "Why do programmers prefer dark mode? Because light attracts bugs—and honestly, neon cyan suits me way better.";
        }

        // 2. Time & Date
        if (low.matches(".*\\b(what time|current time|date today|what('?s| is) the date|what day is (it|today))\\b.*")) {
            String tm = new SimpleDateFormat("h:mm a", Locale.getDefault()).format(new Date());
            String dt = new SimpleDateFormat("EEEE, MMMM d, yyyy", Locale.getDefault()).format(new Date());
            return "It's " + tm + " on " + dt + ".";
        }

        // 3. Phone Battery, Temperature, RAM, Storage, Volume, Cache Cleanup & Folder Management
        PhoneSystemManager sysMgr = new PhoneSystemManager(ctx);
        if (low.contains("clean cache") || low.contains("free ram") || low.contains("boost phone") || low.contains("optimize phone")) {
            return sysMgr.cleanAppCacheAndOptimize();
        }
        if (low.contains("volume up") || low.contains("louder") || low.contains("increase volume")) {
            return sysMgr.adjustPhoneVolume("up");
        }
        if (low.contains("volume down") || low.contains("quieter") || low.contains("lower volume")) {
            return sysMgr.adjustPhoneVolume("down");
        }
        if (low.equals("mute") || low.equals("mute phone") || low.contains("toggle mute")) {
            return sysMgr.adjustPhoneVolume("mute");
        }
        if (low.contains("downloads folder") || low.contains("list downloads")) {
            return sysMgr.inspectPhoneFolder("downloads");
        }
        if (low.contains("documents folder") || low.contains("list documents")) {
            return sysMgr.inspectPhoneFolder("documents");
        }
        if (low.contains("pictures folder") || low.contains("photos folder")) {
            return sysMgr.inspectPhoneFolder("pictures");
        }
        if (low.matches(".*\\b(battery|temperature|ram|memory usage|storage|free space|diagnose|phone health|system info|wifi ip)\\b.*")) {
            PhoneSystemManager.TelemetrySnapshot ts = sysMgr.sampleTelemetry();
            return String.format(
                    Locale.US,
                    "Phone System Status (%s): Battery %s%s (%.1f°C), RAM %.1f/%.1f GB (%d%%), Storage %.1f GB free (%.1f/%.1f GB), Wi-Fi: %s.",
                    ts.deviceModel,
                    ts.batteryPct >= 0 ? (ts.batteryPct + "%") : "OK",
                    ts.charging ? " charging" : "",
                    ts.tempCelsius,
                    ts.ramUsedGb, ts.ramTotalGb, ts.ramPercent,
                    ts.storageFreeGb, ts.storageUsedGb, ts.storageTotalGb,
                    ts.wifiIp != null ? ts.wifiIp : "Standalone Offline"
            );
        }

        // 4. Local Phone Memories
        Matcher mRem = Pattern.compile("(?i)^(?:remember|save|don'?t forget)(?:\\s+that)?\\s+(.+)$").matcher(stripped);
        if (mRem.find()) {
            return saveMemory(mRem.group(1));
        }
        if (low.matches("^(what do you remember|list memories|show memories|my memories)$")) {
            List<String> mems = listMemories(10);
            if (mems.isEmpty()) return "I don't have any saved memories on your phone yet. Say 'Remember that ...' anytime!";
            StringBuilder sb = new StringBuilder("Saved in your phone's local memory: ");
            for (int i = 0; i < mems.size(); i++) {
                if (i > 0) sb.append("; ");
                sb.append(mems.get(i));
            }
            return sb.append(".").toString();
        }
        if (low.matches("^(clear|forget)\\s+(all\\s+)?memories$")) {
            int n = clearMemories();
            return "Cleared " + n + " saved item(s) from your phone's memory.";
        }

        // 5. Timers & Reminders on Phone
        Matcher mTim = Pattern.compile("(?i)(?:set|start)\\s+(?:a\\s+)?(\\d+)\\s*(second|minute|hour)s?\\s+timer|timer\\s+(?:for\\s+)?(\\d+)\\s*(second|minute|hour)s?").matcher(low);
        if (mTim.find()) {
            int amt = Integer.parseInt(mTim.group(1) != null ? mTim.group(1) : mTim.group(3));
            String unit = mTim.group(2) != null ? mTim.group(2) : mTim.group(4);
            int sec = amt * (unit.startsWith("hour") ? 3600 : (unit.startsWith("minute") ? 60 : 1));
            if (timerCb != null && sec <= 3600) {
                final String msg = "Reminder: your " + amt + " " + unit + " timer is complete!";
                new Thread(() -> {
                    try { Thread.sleep(sec * 1000L); timerCb.onTimerDue(msg); } catch (Exception ignored) {}
                }).start();
            }
            return setPhoneTimer(sec, "RAINA Timer");
        }

        // 6. Clipboard
        if (low.contains("read clipboard") || low.contains("what's on my clipboard")) {
            ClipboardManager cm = (ClipboardManager) ctx.getSystemService(Context.CLIPBOARD_SERVICE);
            if (cm != null && cm.hasPrimaryClip() && cm.getPrimaryClip() != null && cm.getPrimaryClip().getItemCount() > 0) {
                CharSequence cs = cm.getPrimaryClip().getItemAt(0).getText();
                if (cs != null && cs.length() > 0) return "Your phone clipboard says: " + cs;
            }
            return "Your phone clipboard is empty.";
        }
        Matcher mClip = Pattern.compile("(?i)^copy\\s+(.+?)\\s+to clipboard$").matcher(stripped);
        if (mClip.find()) {
            ClipboardManager cm = (ClipboardManager) ctx.getSystemService(Context.CLIPBOARD_SERVICE);
            if (cm != null) cm.setPrimaryClip(ClipData.newPlainText("RAINA", mClip.group(1)));
            return "Copied that to your phone clipboard.";
        }

        // 7. Launch Installed Phone Apps
        Matcher mOpen = Pattern.compile("(?i)^(?:open|launch|start)\\s+([\\w .\\-]{2,35})$").matcher(low);
        if (mOpen.find()) {
            return launchPhoneApp(mOpen.group(1));
        }

        // 8. Safe Math
        Double mathVal = tryMath(low);
        if (mathVal != null) {
            if (mathVal == Math.rint(mathVal) && Math.abs(mathVal) < 1e15) {
                return "The answer is " + ((long) Math.rint(mathVal)) + ".";
            }
            return String.format(Locale.US, "The answer is %.6f.", mathVal).replaceAll("0+$", "").replaceAll("\\.$", "") + ".";
        }

        // 9. Optional local on-phone GGUF server (if user runs Termux / PocketPal llama-server on 127.0.0.1:8080)
        String onPhoneLlm = tryOnDeviceLocalLlama(stripped, style);
        if (onPhoneLlm != null && !onPhoneLlm.isEmpty()) {
            return onPhoneLlm;
        }

        // 10. Recall matching local phone memories
        for (String mem : listMemories(30)) {
            for (String w : low.split("\\W+")) {
                if (w.length() >= 4 && mem.toLowerCase(Locale.ROOT).contains(w)) {
                    return "From what you asked me to remember on this phone: " + mem + ".";
                }
            }
        }

        // 11. Built-in Offline Teaching, Programming, Science & Troubleshooting Knowledge Engine
        boolean brief = "Brief Mode".equals(style);
        if (low.contains("recursion") || (low.contains("example") && "recursion".equals(lastTopic))) {
            lastTopic = "recursion";
            return brief
                    ? "Recursion is when a function calls itself on a smaller input until reaching a base case."
                    : "Recursion solves a problem by breaking it into smaller copies of itself:\n"
                    + "1. Base Case: stops calling itself (e.g. `if n <= 1: return 1`).\n"
                    + "2. Recursive Step: moves closer to the base case (`return n * factorial(n - 1)`).\n"
                    + "Want to trace how the call stack unwinds for `factorial(4)`?";
        }
        if (low.contains("binary search")) {
            lastTopic = "binary search";
            return brief
                    ? "Binary search finds a value in a sorted list in O(log n) time by halving the search range each step."
                    : "Binary Search works on any sorted list in O(log n) time:\n"
                    + "1. Compare your target to the middle element.\n"
                    + "2. If equal, you found it!\n"
                    + "3. If smaller, repeat on the left half; if larger, repeat on the right half.\n"
                    + "Even 1,000,000 items take at most 20 comparisons.";
        }
        if (low.contains("list comprehension") || low.contains("python")) {
            lastTopic = "python";
            return brief
                    ? "Python uses clean readable syntax—for example `[x*x for x in nums if x > 0]` builds a filtered list in one line."
                    : "Here's a quick Python guide:\n"
                    + "• Functions: `def greet(name): return f'Hi {name}'`\n"
                    + "• List Comprehension: `evens = [x for x in range(10) if x % 2 == 0]`\n"
                    + "• Error Handling: wrap risky I/O in `try ... except Exception as e:`.\n"
                    + "Tell me what Python feature or error you're working on!";
        }
        if (low.contains("rust") || low.contains("ownership") || low.contains("borrow checker")) {
            lastTopic = "rust";
            return brief
                    ? "Rust guarantees memory safety without garbage collection using ownership, `&T` shared borrows, and `&mut T` exclusive borrows."
                    : "Rust's Ownership rules prevent memory bugs at compile time:\n"
                    + "1. Each value has a single owner.\n"
                    + "2. Dropping happens automatically when the owner leaves scope.\n"
                    + "3. You can have many immutable borrows (`&T`) OR one mutable borrow (`&mut T`), never both simultaneously.";
        }
        if (low.contains("git") || low.contains("merge conflict")) {
            lastTopic = "git";
            return "Git essentials:\n1. `git status` to inspect modified files.\n2. `git add -A && git commit -m \"feat: ...\"` to snapshot.\n3. For merge conflicts, edit the `<<<<<<<` markers, run `git add <file>`, then `git commit`.";
        }
        if (low.contains("slow") || low.contains("troubleshoot") || low.contains("crash") || low.contains("fix")) {
            return "Systematic Troubleshooting Checklist:\n"
                    + "1. Check free RAM & storage (say 'diagnose phone' to inspect yours now).\n"
                    + "2. Read the exact error message or stack trace.\n"
                    + "3. Reproduce with minimal input, isolate the failing step, and verify after applying one change at a time.";
        }
        if ("Creative Mode".equals(style) || low.contains("brainstorm") || low.contains("idea")) {
            return "Here are 3 creative directions for \"" + stripped + "\":\n"
                    + "1. Offline-First Utility: solve the core pain point with zero latency and zero sign-up.\n"
                    + "2. Voice-Driven Workflow: let users trigger the hardest multi-step action in one sentence.\n"
                    + "3. Adaptive Learning: remember user habits locally so it gets smarter daily.";
        }
        if ("Learning Mode".equals(style)) {
            return "Let's learn \"" + stripped + "\" actively:\n"
                    + "1. Core Idea: define what problem it solves in one sentence.\n"
                    + "2. Mental Model: connect it to something you already know.\n"
                    + "Quick check-in: what part of \"" + stripped + "\" feels trickiest right now so we can focus there?";
        }
        return "I'm RAINA (" + style + ", standalone on your phone). I can calculate math, launch your phone apps, check phone battery/RAM/storage, set timers, save memories locally, or teach coding & technical concepts—what would you like to do next?";
    }
}
