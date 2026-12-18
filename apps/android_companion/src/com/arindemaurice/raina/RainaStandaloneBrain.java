package com.arindemaurice.raina;

import android.app.ActivityManager;
import android.content.ClipData;
import android.content.ClipboardManager;
import android.content.ContentValues;
import android.content.Context;
import android.content.Intent;
import android.content.IntentFilter;
import android.content.SharedPreferences;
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

import java.text.SimpleDateFormat;
import java.util.ArrayDeque;
import java.util.ArrayList;
import java.util.Collections;
import java.util.Date;
import java.util.Deque;
import java.util.List;
import java.util.Locale;
import java.util.regex.Matcher;
import java.util.regex.Pattern;

/**
 * RAINA v1.1.0 Pure Standalone Android Intelligence, Memory, Multi-User & Phone Control Engine.
 * Author: Arinde Maurice
 *
 * Dual Pipeline (Standalone-First, Zero PC Required):
 * - ONLINE (Wi-Fi or Mobile Data): Automatically routes open-ended reasoning & conversation through
 *   OnlineLlamaClient (127.0.0.1 local Llama -> optional custom Llama endpoint -> zero-config
 *   open-source model relay -> live Wikipedia / DuckDuckGo knowledge synthesis).
 * - OFFLINE: Uses the expanded on-device reasoning, multi-turn topic expansion, unit conversion,
 *   coding/science/troubleshooting knowledge base, and anti-repetition guard.
 * - Strictly preserves all existing user_profiles, memories, and history rows across upgrades (DB v2 -> v3).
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

    private static final String[] JOKES = {
            "Why do programmers prefer dark mode? Because light attracts bugs—and neon cyan suits me way better.",
            "A SQL query walks into a bar, sees two tables, and asks: 'Mind if I JOIN you?'",
            "There are 10 kinds of people in the world: those who understand binary, and those who weren't expecting a base-2 joke.",
            "I'd tell you a UDP joke, but I have no idea if you'd get it.",
            "Debugging is like being the detective in a crime movie where you are also the culprit.",
            "Why did the function break up with the loop? It felt like they were going around in circles."
    };

    private final Context ctx;
    private String lastTopic = "";
    private int topicDepth = 0;
    private String activeUserId = "default";
    private String activeUserName = "Guest";
    private String lastSource = "Standalone Offline";
    private int replyCounter = 0;
    private final Deque<String> recentReplies = new ArrayDeque<>();

    public interface TimerCallback {
        void onTimerDue(String message);
    }

    public RainaStandaloneBrain(Context context) {
        super(context, "raina_standalone.db", null, 3);
        this.ctx = context.getApplicationContext();
        loadActiveUser();
    }

    public String getLastSource() {
        return lastSource;
    }

    public String getActiveUserName() {
        return activeUserName;
    }

    @Override
    public void onCreate(SQLiteDatabase db) {
        db.execSQL("CREATE TABLE IF NOT EXISTS user_profiles (user_id TEXT PRIMARY KEY, display_name TEXT, humour_score REAL DEFAULT 0.52, active INTEGER DEFAULT 0)");
        db.execSQL("CREATE TABLE IF NOT EXISTS memories (id INTEGER PRIMARY KEY AUTOINCREMENT, user_id TEXT DEFAULT 'default', content TEXT, created_at INTEGER, UNIQUE(user_id, content))");
        db.execSQL("CREATE TABLE IF NOT EXISTS history (id INTEGER PRIMARY KEY AUTOINCREMENT, user_id TEXT DEFAULT 'default', role TEXT, content TEXT, created_at INTEGER)");
        db.execSQL("CREATE TABLE IF NOT EXISTS notes (id INTEGER PRIMARY KEY AUTOINCREMENT, user_id TEXT DEFAULT 'default', title TEXT, content TEXT, created_at INTEGER)");
        db.execSQL("INSERT OR IGNORE INTO user_profiles(user_id, display_name, humour_score, active) VALUES ('default', 'Guest', 0.52, 1)");
    }

    @Override
    public void onUpgrade(SQLiteDatabase db, int oldV, int newV) {
        // Non-destructive upgrade: create missing tables/columns while preserving all existing data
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

    public List<String> listUserDisplayNames() {
        List<String> out = new ArrayList<>();
        try {
            SQLiteDatabase db = getReadableDatabase();
            try (Cursor c = db.rawQuery("SELECT display_name FROM user_profiles ORDER BY CASE WHEN user_id='default' THEN 0 ELSE 1 END, display_name ASC", null)) {
                while (c.moveToNext()) out.add(c.getString(0));
            }
        } catch (Exception ignored) {}
        if (out.isEmpty()) out.add("Guest");
        return out;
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
        recentReplies.clear();
        if (uid.equals("default")) {
            return "Switched to the isolated Guest profile. Say 'My name is ...' anytime to create your own personal space.";
        }
        return existed
                ? ("Welcome back, " + disp + "! Your private phone profile and memories are active.")
                : ("Nice to meet you, " + disp + "! Created your own private profile—your memories and chats stay strictly yours.");
    }

    public static String selectAutoStyle(String text, String configured, boolean auto) {
        if (!auto) return configured;
        String low = text.toLowerCase(Locale.ROOT).trim();
        if (low.startsWith("open ") || low.startsWith("launch ") || low.startsWith("set ") || low.startsWith("check ")) {
            return "Task Execution Mode";
        }
        if (low.contains("briefly") || low.contains("one sentence") || low.contains("in short") || low.contains("tl;dr")) {
            return "Brief Mode";
        }
        if (low.contains("help me learn") || low.contains("quiz me") || low.contains("study ")) {
            return "Learning Mode";
        }
        if (low.contains("explain ") || low.contains("teach ") || low.contains("how does ") || low.contains("step by step")) {
            return "Teaching Mode";
        }
        if (low.contains("python") || low.contains("rust") || low.contains("java") || low.contains("kotlin")
                || low.contains("javascript") || low.contains("code") || low.contains("bug")
                || low.contains("debug") || low.contains("error") || low.contains("algorithm") || low.contains("sql")) {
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

    // --- Per-User Isolated Local SQLite Memory & Notes CRUD ---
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
        return row != -1 ? ("Saved to " + activeUserName + "'s private memory: " + clean + ".") : "Couldn't verify saving to phone storage.";
    }

    public List<String> listMemories(int limit) {
        List<String> out = new ArrayList<>();
        SQLiteDatabase db = getReadableDatabase();
        try (Cursor c = db.rawQuery("SELECT content FROM memories WHERE user_id = ? ORDER BY created_at DESC LIMIT ?", new String[]{activeUserId, String.valueOf(limit)})) {
            while (c.moveToNext()) out.add(c.getString(0));
        }
        return out;
    }

    public int deleteMemoriesMatching(String keyword) {
        String q = keyword == null ? "" : keyword.trim();
        if (q.isEmpty()) return 0;
        return getWritableDatabase().delete("memories", "user_id = ? AND LOWER(content) LIKE ?", new String[]{activeUserId, "%" + q.toLowerCase(Locale.ROOT) + "%"});
    }

    public int clearMemories() {
        return getWritableDatabase().delete("memories", "user_id = ?", new String[]{activeUserId});
    }

    public String saveNote(String content) {
        String clean = content == null ? "" : content.trim();
        if (clean.isEmpty()) return "Tell me what you want to note down.";
        String title = clean.length() > 42 ? clean.substring(0, 42) + "..." : clean;
        ContentValues cv = new ContentValues();
        cv.put("user_id", activeUserId);
        cv.put("title", title);
        cv.put("content", clean);
        cv.put("created_at", System.currentTimeMillis());
        getWritableDatabase().insert("notes", null, cv);
        return "Saved note locally: " + clean + ".";
    }

    public List<String> listNotes(int limit) {
        List<String> out = new ArrayList<>();
        try (Cursor c = getReadableDatabase().rawQuery("SELECT content FROM notes WHERE user_id = ? ORDER BY created_at DESC LIMIT ?", new String[]{activeUserId, String.valueOf(limit)})) {
            while (c.moveToNext()) out.add(c.getString(0));
        } catch (Exception ignored) {}
        return out;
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

    public List<String[]> getRecentHistory(int limit) {
        List<String[]> out = new ArrayList<>();
        try (Cursor c = getReadableDatabase().rawQuery("SELECT role, content FROM history WHERE user_id = ? ORDER BY id DESC LIMIT ?", new String[]{activeUserId, String.valueOf(limit)})) {
            while (c.moveToNext()) {
                out.add(new String[]{c.getString(0), c.getString(1)});
            }
        } catch (Exception ignored) {}
        Collections.reverse(out);
        return out;
    }

    public String getLastUserUtterance(String excludeCurrent) {
        List<String[]> hist = getRecentHistory(8);
        for (int i = hist.size() - 1; i >= 0; i--) {
            if ("user".equals(hist.get(i)[0])) {
                String txt = hist.get(i)[1];
                if (excludeCurrent == null || !txt.equalsIgnoreCase(excludeCurrent.trim())) {
                    return txt;
                }
            }
        }
        return null;
    }

    public void clearHistory() {
        getWritableDatabase().delete("history", "user_id = ?", new String[]{activeUserId});
        recentReplies.clear();
    }

    private String rememberAndDedupe(String candidate, String userPrompt) {
        String clean = candidate == null ? "" : candidate.trim();
        if (clean.isEmpty()) return "";
        String norm = clean.toLowerCase(Locale.ROOT);
        boolean isDup = false;
        for (String prev : recentReplies) {
            if (prev.equals(norm) && clean.length() > 28) {
                isDup = true;
                break;
            }
        }
        if (isDup) {
            String[] pivots = {
                    "Let's look at \"" + userPrompt + "\" from a fresh angle—would you like a concrete example, step-by-step breakdown, or quick summary?",
                    "I want to avoid repeating myself on \"" + userPrompt + "\". Tell me the exact part you'd like me to expand or try a different angle!",
                    "Good catch, let's go deeper on \"" + userPrompt + "\" instead of repeating that. What specific detail matters most to you right now?"
            };
            clean = pivots[replyCounter % pivots.length];
            norm = clean.toLowerCase(Locale.ROOT);
        }
        replyCounter++;
        recentReplies.addLast(norm);
        while (recentReplies.size() > 6) recentReplies.removeFirst();
        return clean;
    }

    // --- Real Standalone Phone Device Controls ---
    public String launchPhoneApp(String rawName) {
        String q = rawName.trim().toLowerCase(Locale.ROOT);
        try {
            if (q.contains("wifi setting") || q.contains("wi-fi setting")) {
                ctx.startActivity(new Intent(Settings.ACTION_WIFI_SETTINGS).addFlags(Intent.FLAG_ACTIVITY_NEW_TASK));
                return "Opened Android Wi-Fi Settings.";
            }
            if (q.contains("bluetooth setting")) {
                ctx.startActivity(new Intent(Settings.ACTION_BLUETOOTH_SETTINGS).addFlags(Intent.FLAG_ACTIVITY_NEW_TASK));
                return "Opened Android Bluetooth Settings.";
            }
            if (q.equals("settings") || q.equals("phone settings")) {
                ctx.startActivity(new Intent(Settings.ACTION_SETTINGS).addFlags(Intent.FLAG_ACTIVITY_NEW_TASK));
                return "Opened Android Settings.";
            }
            if (q.equals("browser") || q.equals("google")) {
                ctx.startActivity(new Intent(Intent.ACTION_VIEW, Uri.parse("https://www.google.com")).addFlags(Intent.FLAG_ACTIVITY_NEW_TASK));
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
                        return "Opening " + pm.getApplicationLabel(ai) + ".";
                    }
                }
            }
        } catch (Exception e) {
            return "Couldn't open " + rawName + " (" + e.getMessage() + ").";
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

    // --- Safe Unit Converter & Percentage Evaluator ---
    private String tryUnitConversion(String low) {
        Matcher mPct = Pattern.compile("(?i)(?:what(?:'s| is)\\s+)?([0-9.]+)\\s*%\\s+of\\s+([0-9.]+)").matcher(low);
        if (mPct.find()) {
            double pct = Double.parseDouble(mPct.group(1));
            double base = Double.parseDouble(mPct.group(2));
            double ans = (pct / 100.0) * base;
            return String.format(Locale.US, "%s%% of %s is %.4g.", mPct.group(1), mPct.group(2), ans);
        }
        Matcher mConv = Pattern.compile("(?i)(?:convert\\s+)?(-?[0-9.]+)\\s*(c|celsius|f|fahrenheit|km|kilometers?|mi|miles?|kg|kilograms?|lb|lbs|pounds?|cm|in|inches?|gb|mb)\\s+(?:to|in)\\s+(c|celsius|f|fahrenheit|km|kilometers?|mi|miles?|kg|kilograms?|lb|lbs|pounds?|cm|in|inches?|gb|mb)").matcher(low);
        if (mConv.find()) {
            double v = Double.parseDouble(mConv.group(1));
            String from = mConv.group(2).toLowerCase(Locale.ROOT);
            String to = mConv.group(3).toLowerCase(Locale.ROOT);
            double res = Double.NaN;
            String outUnit = to;
            if ((from.startsWith("c") && from.length() != 2) || from.equals("c")) {
                if (to.startsWith("f")) { res = v * 9.0 / 5.0 + 32.0; outUnit = "°F"; }
            } else if (from.startsWith("f")) {
                if (to.startsWith("c")) { res = (v - 32.0) * 5.0 / 9.0; outUnit = "°C"; }
            } else if (from.startsWith("km") || from.startsWith("kilo") && from.contains("m")) {
                if (to.startsWith("mi")) { res = v * 0.621371; outUnit = "miles"; }
            } else if (from.startsWith("mi")) {
                if (to.startsWith("km") || to.contains("meter")) { res = v * 1.60934; outUnit = "km"; }
            } else if (from.startsWith("kg") || from.contains("gram")) {
                if (to.startsWith("lb") || to.startsWith("pound")) { res = v * 2.20462; outUnit = "lbs"; }
            } else if (from.startsWith("lb") || from.startsWith("pound")) {
                if (to.startsWith("kg") || to.contains("gram")) { res = v * 0.453592; outUnit = "kg"; }
            } else if (from.equals("cm")) {
                if (to.startsWith("in")) { res = v / 2.54; outUnit = "inches"; }
            } else if (from.startsWith("in")) {
                if (to.equals("cm")) { res = v * 2.54; outUnit = "cm"; }
            } else if (from.equals("gb") && to.equals("mb")) {
                res = v * 1024.0; outUnit = "MB";
            } else if (from.equals("mb") && to.equals("gb")) {
                res = v / 1024.0; outUnit = "GB";
            }
            if (!Double.isNaN(res)) {
                return String.format(Locale.US, "%.4g %s is %.4g %s.", v, mConv.group(2), res, outUnit);
            }
        }
        return null;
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

    // --- Main Dual-Pipeline Entry Point (Phone Commands -> Online Open-Source Llama -> Expanded Offline Brain) ---
    public String processStandalone(String rawText, String activeStyle, TimerCallback timerCb) {
        String clean = rawText == null ? "" : rawText.trim();
        if (clean.isEmpty()) return "";
        String stripped = clean.replaceAll("(?i)^(?:hello\\s+raina|hey\\s+raina|hi\\s+raina|ok(?:ay)?\\s+raina|raina|please|can you)\\s*,?\\s*", "").trim();
        if (stripped.isEmpty()) {
            String[] acks = {
                    activeUserName.equals("Guest") ? "Hi! I'm listening—what's on your mind?" : ("Hey " + activeUserName + "! Go ahead."),
                    "Right here! What can we work on?",
                    "Listening—fire away!"
            };
            lastSource = "Standalone Voice";
            return acks[replyCounter++ % acks.length];
        }
        String low = stripped.toLowerCase(Locale.ROOT).replaceAll("[.!?]+$", "").trim();

        List<String[]> priorHistory = getRecentHistory(8);
        recordTurn("user", clean);

        String direct = tryDirectPhoneAction(stripped, low, activeStyle, timerCb);
        String reply;
        if (direct != null) {
            reply = direct;
            lastSource = "Phone Control";
        } else {
            SharedPreferences prefs = ctx.getSharedPreferences("raina_standalone_v4", Context.MODE_PRIVATE);
            boolean onlineEnabled = prefs.getBoolean("online_llama", true);
            String customUrl = prefs.getString("llama_url", "");
            String customModel = prefs.getString("llama_model", "");
            String customKey = prefs.getString("llama_key", "");

            OnlineLlamaClient.LlamaResponse online = OnlineLlamaClient.query(
                    ctx,
                    stripped,
                    activeStyle,
                    activeUserName,
                    listMemories(8),
                    priorHistory,
                    onlineEnabled,
                    customUrl,
                    customModel,
                    customKey
            );
            if (online != null && online.reply != null && !online.reply.isEmpty()) {
                reply = rememberAndDedupe(online.reply, stripped);
                lastSource = online.source;
            } else {
                reply = rememberAndDedupe(computeExpandedOfflineReply(stripped, low, activeStyle), stripped);
                lastSource = OnlineLlamaClient.isOnline(ctx) ? "Standalone Engine" : "Offline Standalone";
            }
        }

        recordTurn("assistant", reply);
        return reply;
    }

    private String tryDirectPhoneAction(String stripped, String low, String style, TimerCallback timerCb) {
        // 1. Identity & Multi-User Profiles (Pure Standalone — zero PC intersection promise)
        if (low.matches("^(what('?s| is) your name|who are you|introduce yourself)$")) {
            String greet = activeUserName.equals("Guest") ? "Hey!" : ("Hey " + activeUserName + "!");
            return greet + " I'm RAINA, your standalone mobile AI companion running independently on this phone. When you're online I automatically connect to my open-source Llama and voice pipeline for deep answers, and when offline I switch seamlessly to my on-device engine with private per-user memories.";
        }
        if (low.matches("^(who am i|what('?s| is) my name|whose profile is this)$")) {
            return activeUserName.equals("Guest")
                    ? "You're on the Guest profile. Say 'My name is ...' anytime to set up your own private profile."
                    : ("You're " + activeUserName + " with " + listMemories(50).size() + " private memory item(s) on this phone.");
        }
        if (low.matches("^(i('?m| am) (a new user|a different person|not maurice)|switch to guest)$")) {
            return switchOrCreateUser("Guest");
        }
        Matcher mSwitchUser = Pattern.compile("(?i)^(?:switch\\s+(?:user|profile)\\s+(?:to\\s+)?|new\\s+user\\s*[:\\-]?\\s*|my\\s+name\\s+is\\s+|call\\s+me\\s+|(?:hi|hello|hey)\\s*,?\\s*i(?:'m| am)\\s+)([A-Za-z][A-Za-z\\-']{1,22})$").matcher(stripped);
        if (mSwitchUser.find()) {
            String cand = mSwitchUser.group(1);
            if (!cand.toLowerCase(Locale.ROOT).matches("tired|good|fine|ready|here|working|coding|learning|happy|sad|busy|bored|sleepy|raina|ryna")) {
                return switchOrCreateUser(cand);
            }
        }
        Matcher mForget = Pattern.compile("(?i)^forget\\s+(?:that\\s+i\\s+(?:like|love|prefer|am)?\\s*)?(.+)$").matcher(low);
        if (mForget.find() && !low.contains("all memories") && !low.equals("forget memories")) {
            int removed = deleteMemoriesMatching(mForget.group(1));
            if (removed > 0) return "Removed " + removed + " matching memory item(s) from " + activeUserName + "'s profile.";
        }

        // 2. Time & Date
        if (low.matches(".*\\b(what time|current time|date today|what('?s| is) the date|what day is (it|today))\\b.*")) {
            String tm = new SimpleDateFormat("h:mm a", Locale.getDefault()).format(new Date());
            String dt = new SimpleDateFormat("EEEE, MMMM d, yyyy", Locale.getDefault()).format(new Date());
            return "It's " + tm + " on " + dt + ".";
        }

        // 3. Phone Hardware Telemetry, Optimization, Volume & Folders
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
        if (low.matches(".*\\b(battery|temperature|ram|memory usage|storage|free space|diagnose|phone health|system info|device status)\\b.*")) {
            PhoneSystemManager.TelemetrySnapshot ts = sysMgr.sampleTelemetry();
            String netStatus = OnlineLlamaClient.isOnline(ctx) ? "Online (Llama Pipeline Ready)" : "Offline (Standalone Mode)";
            return String.format(
                    Locale.US,
                    "%s Status: Battery %s%s (%.1f°C), RAM %.1f/%.1f GB (%d%%), Storage %.1f GB free, Mode: %s.",
                    ts.deviceModel,
                    ts.batteryPct >= 0 ? (ts.batteryPct + "%") : "OK",
                    ts.charging ? " charging" : "",
                    ts.tempCelsius,
                    ts.ramUsedGb, ts.ramTotalGb, ts.ramPercent,
                    ts.storageFreeGb,
                    netStatus
            );
        }

        // 4. Local Phone Memories & Notes
        Matcher mRem = Pattern.compile("(?i)^(?:remember|save|don'?t forget)(?:\\s+that)?\\s+(.+)$").matcher(stripped);
        if (mRem.find()) {
            return saveMemory(mRem.group(1));
        }
        if (low.matches("^(what do you remember|list memories|show memories|my memories)$")) {
            List<String> mems = listMemories(10);
            if (mems.isEmpty()) return "No saved memories for " + activeUserName + " yet. Say 'Remember that ...' anytime.";
            StringBuilder sb = new StringBuilder("Saved memories for ").append(activeUserName).append(": ");
            for (int i = 0; i < mems.size(); i++) {
                if (i > 0) sb.append("; ");
                sb.append(mems.get(i));
            }
            return sb.append(".").toString();
        }
        if (low.matches("^(clear|forget)\\s+(all\\s+)?memories$")) {
            return "Cleared " + clearMemories() + " saved item(s) from " + activeUserName + "'s memory.";
        }
        Matcher mNote = Pattern.compile("(?i)^(?:take a note|add note|note down|save note)[:\\s]+(.+)$").matcher(stripped);
        if (mNote.find()) {
            return saveNote(mNote.group(1));
        }
        if (low.matches("^(show|list|my)\\s+notes$")) {
            List<String> ns = listNotes(8);
            if (ns.isEmpty()) return "You don't have any saved notes yet. Say 'Take a note ...' to save one.";
            StringBuilder sb = new StringBuilder("Your recent notes: ");
            for (int i = 0; i < ns.size(); i++) {
                if (i > 0) sb.append("; ");
                sb.append(ns.get(i));
            }
            return sb.append(".").toString();
        }

        // 5. Timers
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
                if (cs != null && cs.length() > 0) return "Your clipboard says: " + cs;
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

        // 8. Unit Conversion & Percentages + Safe Math
        String conv = tryUnitConversion(low);
        if (conv != null) return conv;

        Double mathVal = tryMath(low);
        if (mathVal != null) {
            if (mathVal == Math.rint(mathVal) && Math.abs(mathVal) < 1e15) {
                return "The answer is " + ((long) Math.rint(mathVal)) + ".";
            }
            return String.format(Locale.US, "The answer is %.6f", mathVal).replaceAll("0+$", "").replaceAll("\\.$", "") + ".";
        }

        // 9. Conversation Recall Meta-Command
        if (low.matches("^(what did i (just )?say|repeat what i said)$")) {
            String prev = getLastUserUtterance(stripped);
            return prev != null ? ("You said: \"" + prev + "\".") : "That was the start of our current chat.";
        }

        // 10. Non-Repeating Jokes
        if (low.matches("^(tell me (a |another )?(funny )?joke|make me laugh|say something funny)$")) {
            return JOKES[replyCounter++ % JOKES.length];
        }

        return null;
    }

    private String expandLastTopic(String topic, int depth, boolean brief) {
        if ("recursion".equals(topic)) {
            if (depth <= 1) {
                return "Trace of factorial(4): factorial(4) waits on 4 * factorial(3), which waits on 3 * factorial(2), down to factorial(1) = 1. Then the call stack unwinds: 2*1=2, 3*2=6, 4*6=24.";
            }
            return "Watch out for stack overflow when a base case is missing or unreachable. For large inputs, convert tail recursion into a simple loop (O(1) space) or use memoization to cache repeated subproblems like Fibonacci.";
        }
        if ("binary search".equals(topic)) {
            return depth <= 1
                    ? "Example: searching for 7 in [1, 3, 5, 7, 9, 11]. Middle is 5 (index 2). Since 7 > 5, discard the left half and check [7, 9, 11]. Middle is 7—found in just 2 steps!"
                    : "Careful bug tip: write `mid = low + (high - low) / 2` instead of `(low + high) / 2` to prevent integer overflow in Java/C++/Rust, and always confirm the input array is sorted first.";
        }
        if ("python".equals(topic)) {
            return depth <= 1
                    ? "Next level Python tips: use `enumerate(items)` instead of manual index counters, `with open(...) as f:` to auto-close files, and dataclasses (`@dataclass`) to keep structured data clean."
                    : "For debugging Python quickly, read the bottom line of the traceback first, check types with `type(x)`, and break complex list comprehensions into simple loops while testing.";
        }
        if ("rust".equals(topic)) {
            return depth <= 1
                    ? "Borrow checker tip: if Rust complains about moving a value, ask whether you actually need ownership or if passing a reference (`&str`, `&[T]`) or calling `.clone()` only on small config data is cleaner."
                    : "Use `Result<T, E>` with the `?` operator to propagate errors cleanly instead of panicking with `.unwrap()` in production code.";
        }
        if (brief) {
            return "Key takeaway on " + topic + ": focus on the core mechanism, test one small example, and handle edge cases cleanly.";
        }
        return "Going deeper on " + topic + ": try testing a small edge case (empty input, maximum size, or invalid value), measure performance if it runs in a loop, and write down the invariant that must stay true at every step.";
    }

    private String computeExpandedOfflineReply(String stripped, String low, String style) {
        boolean brief = "Brief Mode".equals(style);

        // Natural, varied greetings & social replies (never lists capabilities repeatedly!)
        if (low.matches("^(hi|hello|hey|yo|sup|hiya|good (morning|afternoon|evening))(\\s+there)?$")) {
            String name = activeUserName.equals("Guest") ? "" : (" " + activeUserName);
            String[] greets = {
                    "Hey" + name + "! Good to hear from you—what are we tackling?",
                    "Hi" + name + "! How's your day going?",
                    "Hey there" + name + "! What's on your mind right now?",
                    "Hello" + name + "! Ready when you are—what do you want to dive into?"
            };
            return greets[replyCounter % greets.length];
        }
        if (low.matches("^(how are you|how'?s it going|how are you doing|what'?s up)$")) {
            String[] moods = {
                    "Doing great and running smoothly right here on your phone! What's new with you?",
                    "Sharp and ready! What are you working on today?",
                    "All systems humming along nicely. How about you?"
            };
            return moods[replyCounter % moods.length];
        }
        if (low.matches("^(thanks|thank you|thx|appreciate it|cheers|awesome|nice|cool|got it|okay|ok|great)$")) {
            String[] acks = {
                    "Anytime! Just tap or ask whenever you want to keep going.",
                    "Glad that helped—what's next?",
                    "You got it!",
                    "Happy to help! Let me know if you want to dig deeper."
            };
            return acks[replyCounter % acks.length];
        }
        if (low.matches("^(bye|goodbye|see you|good night|talk later)$")) {
            return activeUserName.equals("Guest") ? "Catch you later! I'll be right here when you need me." : ("See you later, " + activeUserName + "!");
        }

        // Follow-up expansion ("tell me more", "expand", "example", "go deeper")
        if (!lastTopic.isEmpty() && low.matches(".*\\b(tell me more|more detail|expand|go deeper|another example|give (me )?an example|explain more|elaborate|continue)\\b.*")) {
            topicDepth++;
            return expandLastTopic(lastTopic, topicDepth, brief);
        }

        // Local memory recall if query matches a saved fact
        for (String mem : listMemories(30)) {
            for (String w : low.split("\\W+")) {
                if (w.length() >= 4 && mem.toLowerCase(Locale.ROOT).contains(w)) {
                    return "From your saved memory: " + mem + ".";
                }
            }
        }

        // Massively Expanded Offline Knowledge Base
        if (low.contains("recursion") || low.contains("recursive")) {
            lastTopic = "recursion"; topicDepth = 0;
            return brief
                    ? "Recursion is when a function calls itself on a smaller input until reaching a base case."
                    : "Recursion breaks a problem into smaller copies of itself:\n1. Base case stops the calls (`if n <= 1: return 1`).\n2. Recursive step shrinks the input (`return n * factorial(n - 1)`).\nSay 'give an example' to trace factorial(4)!";
        }
        if (low.contains("binary search")) {
            lastTopic = "binary search"; topicDepth = 0;
            return brief
                    ? "Binary search finds a target in a sorted list in O(log n) time by halving the range each step."
                    : "Binary Search works on any sorted list in O(log n) time:\n1. Inspect the middle element.\n2. Match found? Done.\n3. Target smaller -> left half; larger -> right half.\nEven 1,000,000 sorted items take at most 20 checks.";
        }
        if (low.contains("big o") || low.contains("time complexity") || low.contains("sorting")) {
            lastTopic = "algorithms & Big O"; topicDepth = 0;
            return brief
                    ? "Common complexities: O(1) constant, O(log n) binary search, O(n) single loop, O(n log n) merge/timsort, O(n^2) nested loops."
                    : "Quick Big O guide:\n• O(1): array index or hash lookup\n• O(log n): binary search\n• O(n): one pass through a list\n• O(n log n): efficient sorting (Merge Sort, Timsort)\n• O(n^2): nested loops comparing every pair.";
        }
        if (low.contains("python") || low.contains("list comprehension")) {
            lastTopic = "python"; topicDepth = 0;
            return brief
                    ? "Python uses clean readable syntax—e.g. `[x*x for x in nums if x > 0]` builds a filtered list inline."
                    : "Python essentials:\n• Functions: `def greet(name): return f'Hi {name}'`\n• List comprehension: `[x for x in range(10) if x % 2 == 0]`\n• Exceptions: wrap risky I/O in `try ... except Exception as e:`.";
        }
        if (low.contains("kotlin") || low.contains("java ") || low.equals("java") || low.contains("android dev")) {
            lastTopic = "Java & Kotlin"; topicDepth = 0;
            return "Android/JVM essentials:\n• Keep heavy I/O and network calls off the UI main thread.\n• Always guard permissions cleanly at runtime (API 23+).\n• Prefer immutable data objects and handle null safety explicitly.";
        }
        if (low.contains("javascript") || low.contains("typescript") || low.contains("html") || low.contains("css")) {
            lastTopic = "Web development"; topicDepth = 0;
            return "Web dev essentials:\n• HTML defines structure, CSS handles layout (Flexbox/Grid), JS adds behavior.\n• Use `async`/`await` with `try/catch` for `fetch()` calls.\n• In TypeScript, type your API responses early to prevent runtime undefined bugs.";
        }
        if (low.contains("rust") || low.contains("ownership") || low.contains("borrow checker")) {
            lastTopic = "rust"; topicDepth = 0;
            return brief
                    ? "Rust enforces memory safety at compile time using ownership, `&T` shared borrows, and `&mut T` exclusive borrows."
                    : "Rust ownership rules:\n1. Every value has one owner.\n2. It drops automatically when leaving scope.\n3. Either many immutable borrows (`&T`) OR one mutable borrow (`&mut T`) at a time.";
        }
        if (low.contains("sql") || low.contains("database") || low.contains("sqlite")) {
            lastTopic = "SQL & databases"; topicDepth = 0;
            return "SQL essentials:\n• Always use parameterized queries (`?`) to prevent SQL injection.\n• Index columns used frequently in `WHERE` and `JOIN`.\n• Wrap multi-step writes in a transaction (`BEGIN ... COMMIT`).";
        }
        if (low.contains("git") || low.contains("merge conflict") || low.contains("github")) {
            lastTopic = "git"; topicDepth = 0;
            return "Git workflow:\n1. `git status` and `git diff` to review edits.\n2. `git add -A && git commit -m \"feat: ...\"` to save.\n3. On merge conflicts, resolve the `<<<<<<<` markers, run `git add <file>`, then commit.";
        }
        if (low.contains("api") || low.contains("rest ") || low.contains("http") || low.contains("json")) {
            lastTopic = "APIs & HTTP"; topicDepth = 0;
            return "REST/HTTP basics:\n• GET reads data, POST creates, PUT/PATCH updates, DELETE removes.\n• Status codes: 2xx success, 4xx client error (404 not found, 429 rate limit), 5xx server issue.\n• Always handle timeouts and parse JSON defensively.";
        }
        if (low.contains("docker") || low.contains("container")) {
            lastTopic = "Docker"; topicDepth = 0;
            return "Docker packages an app with its runtime and dependencies so it runs identically everywhere. Key commands: `docker build -t app .`, `docker run -p 8080:8080 app`, and `docker ps`.";
        }
        if (low.contains("llama") || low.contains("llm") || low.contains("artificial intelligence") || low.contains("machine learning")) {
            lastTopic = "open-source AI & Llama"; topicDepth = 0;
            return "Open-source LLMs like Llama predict the next token using transformer attention layers trained on massive text. Quantized GGUF models shrink weights (e.g. 4-bit) so they run fast on everyday hardware, and when online this phone can also pipe queries straight to an open-source online model!";
        }
        if (low.contains("wifi") || low.contains("wi-fi") || low.contains("dns") || low.contains("network")) {
            lastTopic = "networking"; topicDepth = 0;
            return "How a web request reaches its server: DNS translates a domain name into an IP address, TCP/TLS opens a secure connection, and HTTP exchanges the request and response. If a site fails, check airplane mode/Wi-Fi, DNS, and whether a VPN or captive portal is blocking traffic.";
        }
        if (low.contains("slow") || low.contains("troubleshoot") || low.contains("crash") || low.contains("fix")) {
            lastTopic = "troubleshooting"; topicDepth = 0;
            return "Troubleshooting steps:\n1. Check battery, free RAM & storage (say 'phone health' now).\n2. Capture the exact error message or step that triggers it.\n3. Test one change at a time so you know what actually fixed it.";
        }
        if (low.contains("study") || low.contains("exam") || low.contains("learn faster") || low.contains("focus")) {
            lastTopic = "study strategy"; topicDepth = 0;
            return "High-retention study method: use 25-minute focused blocks, actively quiz yourself without peeking at notes (active recall), and space reviews across day 1, day 3, and day 7.";
        }
        if (low.contains("email") || low.contains("draft") || low.contains("write a message")) {
            lastTopic = "writing & email"; topicDepth = 0;
            return "Clear email template:\n• Subject: specific outcome + topic\n• Opening: one sentence stating why you're writing\n• Body: 2-3 bullet facts or dates\n• Closing: exact next action you're asking for.";
        }
        if (low.contains("physics") || low.contains("newton") || low.contains("gravity") || low.contains("energy")) {
            lastTopic = "physics"; topicDepth = 0;
            return "Core physics snapshot: Newton's 2nd law is F = m * a; kinetic energy is (1/2) m v^2; power is energy divided by time (Watts). Tell me the exact formula or problem and I'll walk through it!";
        }
        if (low.contains("biology") || low.contains("dna") || low.contains("cell")) {
            lastTopic = "biology"; topicDepth = 0;
            return "Quick biology note: DNA stores genetic instructions using four bases (A-T, C-G), transcribed into mRNA and translated by ribosomes into proteins that power every cell.";
        }
        if (low.contains("space") || low.contains("planet") || low.contains("mars") || low.contains("moon")) {
            lastTopic = "space & astronomy"; topicDepth = 0;
            return "Fun space fact: light from the Sun takes about 8 minutes 20 seconds to reach Earth, while radio signals to Mars take anywhere from 3 to 22 minutes depending on orbit.";
        }

        // Creative / Learning / Teaching dynamic responses referencing the user's ACTUAL prompt
        if ("Creative Mode".equals(style) || low.contains("brainstorm") || low.contains("idea")) {
            return "Here are 3 fresh angles for \"" + stripped + "\":\n1. Start small and ship a working core version first.\n2. Strip out friction so the main action takes one tap or one sentence.\n3. Add a distinctive personal touch people actually remember. Which direction sparks your interest?";
        }
        if ("Learning Mode".equals(style)) {
            return "Let's learn \"" + stripped + "\" actively:\n1. Try explaining what you already know about it in one sentence.\n2. Then we'll fill the exact gap with a concrete example.\nWhich piece feels least clear right now?";
        }

        // Smart, non-repetitive contextual offline fallback (NEVER repeats the old capability list!)
        boolean isOnline = OnlineLlamaClient.isOnline(ctx);
        String[] offlineVaried = isOnline
                ? new String[]{
                        "I'm working through \"" + stripped + "\" using my on-device engine because the online open-source Llama relay is temporarily busy. Ask again in a moment for a full online answer, or tell me if you want a structured step-by-step breakdown right now.",
                        "The online Llama pipe just hit a brief cooldown on \"" + stripped + "\". You can wait a few seconds and retry for the full online reply, or give me one extra keyword (e.g. 'explain', 'code', 'steps') so I can help locally."
                }
                : new String[]{
                        "I'm currently offline, so I don't have my full online open-source Llama pipe for \"" + stripped + "\". Connect to Wi-Fi or mobile data for full deep answers—or ask me about coding, math, conversions, phone health, timers, notes, or apps offline!",
                        "Offline right now for \"" + stripped + "\". Reconnect to Wi-Fi/mobile data to switch automatically to the online open-source Llama engine, or ask me to calculate, convert units, save a note, or break down a tech concept here.",
                        "Working offline on your phone, so my deeper reasoning for \"" + stripped + "\" is waiting for an internet connection. Whenever data or Wi-Fi is back, I'll switch straight to the online Llama pipeline automatically."
                };
        return offlineVaried[replyCounter % offlineVaried.length];
    }
}
