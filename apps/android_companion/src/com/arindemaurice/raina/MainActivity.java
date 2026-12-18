package com.arindemaurice.raina;

import android.Manifest;
import android.app.Activity;
import android.app.AlertDialog;
import android.content.Intent;
import android.content.SharedPreferences;
import android.content.pm.PackageManager;
import android.graphics.Bitmap;
import android.graphics.Color;
import android.graphics.Typeface;
import android.graphics.drawable.GradientDrawable;
import android.media.AudioManager;
import android.net.Uri;
import android.os.Build;
import android.os.Bundle;
import android.os.Handler;
import android.os.Looper;
import android.provider.Settings;
import android.speech.RecognitionListener;
import android.speech.RecognizerIntent;
import android.speech.SpeechRecognizer;
import android.speech.tts.TextToSpeech;
import android.speech.tts.UtteranceProgressListener;
import android.text.Editable;
import android.text.InputType;
import android.text.TextWatcher;
import android.view.Gravity;
import android.view.View;
import android.widget.AdapterView;
import android.widget.ArrayAdapter;
import android.widget.Button;
import android.widget.CheckBox;
import android.widget.EditText;
import android.widget.HorizontalScrollView;
import android.widget.ImageView;
import android.widget.LinearLayout;
import android.widget.ScrollView;
import android.widget.SeekBar;
import android.widget.Spinner;
import android.widget.TextView;
import android.widget.Toast;

import java.util.ArrayList;
import java.util.List;
import java.util.Locale;

/**
 * RAINA v1.1.0 — Pure Standalone Android AI Companion & Phone Management System.
 * Author: Arinde Maurice
 *
 * Key Upgrades in v1.1.0:
 * 1. Pure Standalone Mobile App (cross-device PC/Mobile intersection is deferred to a future release).
 * 2. Automatic Online/Offline Adaptive Pipeline:
 *    - When ONLINE (Wi-Fi or 4G/5G): Automatically switches voice input to the high-accuracy online
 *      audio pipe (`SpeechRecognizer`, `EXTRA_PREFER_OFFLINE=false`) and routes reasoning to the
 *      multi-tier open-source Llama client (`OnlineLlamaClient`) so replies are rich, non-repetitive,
 *      and expanded across turns!
 *    - When OFFLINE: Seamlessly uses on-device speech recognition & the expanded standalone brain.
 * 3. Zero Repeat-Wording / Anti-Duplicate Audio Guard:
 *    - Deduplicates duplicate Android `SpeechRecognizer` callbacks within 1.5s and tracks spoken
 *      utterances so RAINA never loops or replays the same intro text.
 * 4. Seamless In-Place APK Updates (`AppUpdateChecker`):
 *    - Same package ID & Arinde Maurice signing key so phones with older versions simply update
 *      without uninstalling or losing local SQLite memories, profiles, or settings!
 */
public class MainActivity extends Activity {
    static final int BG = Color.parseColor("#060D19");
    static final int CARD = Color.parseColor("#0B1629");
    static final int INPUT = Color.parseColor("#10203A");
    static final int BORDER = Color.parseColor("#1E3A5F");
    static final int CYAN = Color.parseColor("#22D3EE");
    static final int GREEN = Color.parseColor("#34D399");
    static final int AMBER = Color.parseColor("#FBBF24");
    static final int TEXT = Color.parseColor("#EEF5FF");
    static final int MUTED = Color.parseColor("#94A3B8");

    static final String[] ROBOT_NAMES = {
            "RAINA Classic",
            "RAINA Hover-Pod",
            "RAINA Bipedal",
            "RAINA Analyst",
            "Vector Pod",
            "Vector Bipedal",
            "Vector Analyst"
    };

    static final String[][] PRESETS = {
            {"Original", "#F6F9FF", "#1A2352", "#4DF7FF", "#7B61FF"},
            {"Cyan",     "#E6EDF5", "#1A2352", "#00E5FF", "#00D9F5"},
            {"Blue",     "#E6EDF5", "#1E3A8A", "#2979FF", "#3B82F6"},
            {"Green",    "#1E2623", "#344E41", "#00E676", "#10B981"},
            {"Gold",     "#F5E6C8", "#1F242D", "#FFAB00", "#FB8500"},
            {"Red",      "#F8FAFC", "#D90429", "#FF1744", "#EF233C"},
            {"Violet",   "#241B35", "#3C2A5C", "#D500F9", "#9D4EDD"},
            {"Pink",     "#FFF0F5", "#590D22", "#FF4081", "#FF758F"},
    };

    private static final int REQ_RECORD_AUDIO = 91;
    private static final int REQ_SPEECH_FALLBACK = 77;
    private static final int REQ_OVERLAY = 88;

    SharedPreferences prefs;
    RainaStandaloneBrain brain;
    PhoneSystemManager phoneMgr;
    RobotView robot;
    LinearLayout robotStageHolder;
    LinearLayout switcherRow;
    Button modeBadgeBtn;
    Button updateBtn;
    TextView batMetric, ramMetric, storageMetric;
    TextView replyView, statusView, activeBotLabel;
    EditText input;
    TextToSpeech tts;
    boolean ttsReady = false;
    SpeechRecognizer speechRec;
    volatile boolean isListeningInline = false;
    final Handler ui = new Handler(Looper.getMainLooper());
    volatile boolean active = true;

    // Anti-duplicate guard for Android OEM SpeechRecognizer double-callbacks
    private String lastHeardText = "";
    private long lastHeardTs = 0L;
    private volatile boolean pendingListenAfterPerm = false;
    private volatile long activeUtteranceSeq = 0L;

    @Override
    protected void onCreate(Bundle b) {
        super.onCreate(b);
        stopService(new Intent(this, FloatingRobotService.class));
        prefs = getSharedPreferences("raina_standalone_v4", MODE_PRIVATE);
        brain = new RainaStandaloneBrain(this);
        phoneMgr = new PhoneSystemManager(this);
        tts = new TextToSpeech(this, st -> {
            if (st == TextToSpeech.SUCCESS) {
                tts.setLanguage(Locale.getDefault());
                tts.setOnUtteranceProgressListener(new UtteranceProgressListener() {
                    @Override public void onStart(String id) { ui.post(() -> setVisualState("speaking")); }
                    @Override public void onDone(String id) {
                        ui.post(() -> {
                            robot.talking = false;
                            setVisualState("idle");
                            // Optional continuous hands-free follow-up turn
                            if (active && prefs.getBoolean("continuous_mode", false)
                                    && id != null && id.equals("raina_utt_" + activeUtteranceSeq)) {
                                ui.postDelayed(() -> listen(), 250);
                            }
                        });
                    }
                    @Override public void onError(String id) { ui.post(() -> setVisualState("idle")); }
                });
                ttsReady = true;
            }
        });
        buildUi();
        loadAppearance();
        refreshSwitcherStrip();
        refreshModeBadge();
        startPhoneTelemetryTicker();
        autoRemoveLegacyRynaIfInstalled();
        if (getIntent() != null && getIntent().getBooleanExtra("auto_listen", false)) {
            ui.postDelayed(this::listen, 350);
        } else {
            // Silent check for newer APK release when online (non-intrusive)
            ui.postDelayed(() -> AppUpdateChecker.checkAndPromptUpdate(MainActivity.this, true), 4500);
        }
    }

    /** Automatically detects any legacy out-of-production RYNA Android app and prompts removal cleanly. */
    void autoRemoveLegacyRynaIfInstalled() {
        try {
            PackageManager pm = getPackageManager();
            String[] knownLegacyPkgs = {"com.arindemaurice.ryna", "com.ryna.assistant", "com.ryna.mobile", "com.example.ryna"};
            for (String lpkg : knownLegacyPkgs) {
                try {
                    pm.getPackageInfo(lpkg, 0);
                    promptUninstallLegacyRyna(lpkg);
                    return;
                } catch (Exception ignored) {
                }
            }
            for (PhoneSystemManager.AppEntry app : phoneMgr.listLaunchableApps("")) {
                String lbl = app.label == null ? "" : app.label.trim();
                String pkg = app.packageName == null ? "" : app.packageName.toLowerCase(Locale.ROOT);
                if (!getPackageName().equals(app.packageName)
                        && (lbl.equalsIgnoreCase("RYNA") || pkg.endsWith(".ryna") || pkg.contains(".ryna."))) {
                    promptUninstallLegacyRyna(app.packageName);
                    return;
                }
            }
        } catch (Exception ignored) {
        }
    }

    void promptUninstallLegacyRyna(final String legacyPkg) {
        Toast.makeText(this, "Legacy RYNA detected — removing RYNA so RAINA replaces it cleanly.", Toast.LENGTH_LONG).show();
        try {
            startActivity(new Intent(Intent.ACTION_DELETE, Uri.parse("package:" + legacyPkg)));
        } catch (Exception ignored) {
        }
    }

    @Override
    protected void onNewIntent(Intent intent) {
        super.onNewIntent(intent);
        stopService(new Intent(this, FloatingRobotService.class));
        if (intent != null && intent.getBooleanExtra("auto_listen", false)) {
            ui.postDelayed(this::listen, 250);
        }
    }

    void setVisualState(String st) {
        robot.visualState = st;
        robot.thinking = "thinking".equals(st);
        robot.talking = "speaking".equals(st);
        if (!"listening".equals(st)) {
            robot.micLevel = 0f;
        }
        robot.invalidate();
    }

    int dp(int v) {
        return Math.round(v * getResources().getDisplayMetrics().density);
    }

    GradientDrawable rounded(int fill, int stroke, int radDp) {
        GradientDrawable d = new GradientDrawable();
        d.setColor(fill);
        d.setCornerRadius(dp(radDp));
        d.setStroke(dp(1), stroke);
        return d;
    }

    void buildUi() {
        LinearLayout root = new LinearLayout(this);
        root.setOrientation(LinearLayout.VERTICAL);
        root.setBackgroundColor(BG);
        root.setPadding(dp(12), dp(24), dp(12), dp(10));

        // --- 1. Top Header: Standalone Brand + Floating Mini + Online/Offline Pipeline Pill + Update + Settings ---
        LinearLayout hdr = new LinearLayout(this);
        hdr.setOrientation(LinearLayout.HORIZONTAL);
        hdr.setGravity(Gravity.CENTER_VERTICAL);

        LinearLayout titles = new LinearLayout(this);
        titles.setOrientation(LinearLayout.VERTICAL);
        TextView title = new TextView(this);
        title.setText("RAINA");
        title.setTextColor(TEXT);
        title.setTypeface(Typeface.DEFAULT_BOLD);
        title.setTextSize(17);
        titles.addView(title);

        TextView sub = new TextView(this);
        sub.setText("Standalone v" + AppUpdateChecker.getInstalledVersion(this) + " \u00B7 Tap Icon = Talk");
        sub.setTextColor(MUTED);
        sub.setTextSize(10f);
        titles.addView(sub);
        hdr.addView(titles, new LinearLayout.LayoutParams(0, -2, 1f));

        Button miniBtn = smallIconBtn("\u25C9 Mini", INPUT, CYAN);
        miniBtn.setOnClickListener(v -> launchFloatingMiniIcon());
        hdr.addView(miniBtn);

        modeBadgeBtn = smallIconBtn("\u26A1 Offline", INPUT, CYAN);
        modeBadgeBtn.setOnClickListener(v -> showPipelineStatusDialog());
        hdr.addView(modeBadgeBtn);

        updateBtn = smallIconBtn("\u2B07", INPUT, GREEN);
        updateBtn.setOnClickListener(v -> AppUpdateChecker.checkAndPromptUpdate(MainActivity.this, false));
        hdr.addView(updateBtn);

        Button gear = smallIconBtn("\u2699", INPUT, CYAN);
        gear.setOnClickListener(v -> showSettings());
        hdr.addView(gear);
        root.addView(hdr);

        // --- 2. Compact Robot Icon Card + Real-Time Phone Telemetry Dashboard ---
        LinearLayout heroCard = new LinearLayout(this);
        heroCard.setOrientation(LinearLayout.HORIZONTAL);
        heroCard.setGravity(Gravity.CENTER_VERTICAL);
        heroCard.setBackground(rounded(CARD, BORDER, 14));
        heroCard.setPadding(dp(10), dp(8), dp(10), dp(8));
        LinearLayout.LayoutParams heroLp = new LinearLayout.LayoutParams(-1, -2);
        heroLp.topMargin = dp(8);

        int iconDp = prefs.getInt("icon_dp", 86);
        robotStageHolder = new LinearLayout(this);
        robotStageHolder.setGravity(Gravity.CENTER);
        robot = new RobotView(this);
        robot.setOnClickListener(v -> listen());
        robot.setOnLongClickListener(v -> {
            showSettings();
            return true;
        });
        robotStageHolder.addView(robot, new LinearLayout.LayoutParams(dp(iconDp), dp(iconDp)));
        heroCard.addView(robotStageHolder);

        LinearLayout metricsCol = new LinearLayout(this);
        metricsCol.setOrientation(LinearLayout.VERTICAL);
        metricsCol.setPadding(dp(10), 0, 0, 0);

        activeBotLabel = new TextView(this);
        activeBotLabel.setTextColor(CYAN);
        activeBotLabel.setTypeface(Typeface.DEFAULT_BOLD);
        activeBotLabel.setTextSize(11.5f);
        metricsCol.addView(activeBotLabel);

        batMetric = metricLine("\uD83D\uDD0B Battery: probing...");
        ramMetric = metricLine("\uD83E\uDDE0 RAM: probing...");
        storageMetric = metricLine("\uD83D\uDCBE Storage: probing...");
        metricsCol.addView(batMetric);
        metricsCol.addView(ramMetric);
        metricsCol.addView(storageMetric);

        heroCard.addView(metricsCol, new LinearLayout.LayoutParams(0, -2, 1f));
        root.addView(heroCard, heroLp);

        // --- 3. One-Tap Robot Avatar Switcher ---
        HorizontalScrollView hsv = new HorizontalScrollView(this);
        hsv.setHorizontalScrollBarEnabled(false);
        LinearLayout.LayoutParams hsvLp = new LinearLayout.LayoutParams(-1, -2);
        hsvLp.topMargin = dp(6);
        switcherRow = new LinearLayout(this);
        switcherRow.setOrientation(LinearLayout.HORIZONTAL);
        hsv.addView(switcherRow);
        root.addView(hsv, hsvLp);

        // --- 4. Android Phone Management System Controls ---
        TextView mgrHdr = new TextView(this);
        mgrHdr.setText("PHONE MANAGEMENT SYSTEM");
        mgrHdr.setTextColor(CYAN);
        mgrHdr.setTypeface(Typeface.DEFAULT_BOLD);
        mgrHdr.setTextSize(10.5f);
        mgrHdr.setPadding(dp(2), dp(6), 0, dp(3));
        root.addView(mgrHdr);

        HorizontalScrollView sysStrip1 = new HorizontalScrollView(this);
        sysStrip1.setHorizontalScrollBarEnabled(false);
        LinearLayout sysRow1 = new LinearLayout(this);
        sysRow1.setOrientation(LinearLayout.HORIZONTAL);

        Button appsBtn = chipBtn("\uD83D\uDCF1 Apps Manager", INPUT, CYAN);
        appsBtn.setOnClickListener(v -> showInstalledAppsManager());
        sysRow1.addView(appsBtn);

        Button boostBtn = chipBtn("\uD83E\uDDF9 Clean RAM/Cache", INPUT, GREEN);
        boostBtn.setOnClickListener(v -> {
            String res = phoneMgr.cleanAppCacheAndOptimize();
            refreshPhoneTelemetry();
            setReply(res);
            if (prefs.getBoolean("speak", true)) speak(res);
        });
        sysRow1.addView(boostBtn);

        Button filesBtn = chipBtn("\uD83D\uDCC2 Phone Files", INPUT, CYAN);
        filesBtn.setOnClickListener(v -> showPhoneFilesDialog());
        sysRow1.addView(filesBtn);

        Button audioBtn = chipBtn("\uD83D\uDD0A Phone Audio", INPUT, CYAN);
        audioBtn.setOnClickListener(v -> showPhoneAudioDialog());
        sysRow1.addView(audioBtn);

        Button memBtn = chipBtn("\uD83E\uDDE0 Memories", INPUT, AMBER);
        memBtn.setOnClickListener(v -> showMemoriesManagerDialog());
        sysRow1.addView(memBtn);

        sysStrip1.addView(sysRow1);
        root.addView(sysStrip1);

        HorizontalScrollView sysStrip2 = new HorizontalScrollView(this);
        sysStrip2.setHorizontalScrollBarEnabled(false);
        LinearLayout.LayoutParams s2Lp = new LinearLayout.LayoutParams(-1, -2);
        s2Lp.topMargin = dp(4);
        LinearLayout sysRow2 = new LinearLayout(this);
        sysRow2.setOrientation(LinearLayout.HORIZONTAL);

        String[][] sysPanels = {
                {"\uD83D\uDCF6 Wi-Fi", "wifi"},
                {"\uD83E\uDDB7 Bluetooth", "bluetooth"},
                {"\uD83D\uDD06 Display", "display"},
                {"\uD83D\uDD0B Battery Saver", "battery"},
                {"\uD83D\uDCBE Storage", "storage"},
                {"\u23F0 Alarms", "alarms"}
        };
        for (final String[] sp : sysPanels) {
            Button b = chipBtn(sp[0], CARD, TEXT);
            b.setOnClickListener(v -> phoneMgr.openSystemPanel(sp[1]));
            sysRow2.addView(b);
        }
        sysStrip2.addView(sysRow2);
        root.addView(sysStrip2, s2Lp);

        // --- 5. Status + Conversation Output Box ---
        statusView = new TextView(this);
        statusView.setTextColor(CYAN);
        statusView.setTextSize(10.5f);
        statusView.setPadding(0, dp(5), 0, 0);
        statusView.setText("\u25CF Standalone Android Mode Ready");
        root.addView(statusView);

        ScrollView replyScroll = new ScrollView(this);
        replyScroll.setBackground(rounded(CARD, BORDER, 12));
        replyScroll.setPadding(dp(10), dp(8), dp(10), dp(8));
        replyView = new TextView(this);
        replyView.setTextColor(TEXT);
        replyView.setTextSize(13.5f);
        boolean onlineNow = OnlineLlamaClient.isOnline(this);
        String startUser = brain.getActiveUserName();
        String hiName = "Guest".equals(startUser) ? "" : (" " + startUser);
        replyView.setText(onlineNow
                ? ("Hey" + hiName + "! Online Open-Source Llama & Voice Pipe is active—ask me anything, talk naturally, or manage your phone right here.")
                : ("Hey" + hiName + "! Running smoothly in standalone offline mode—tap my icon to talk or manage your phone, and I'll switch to online Llama automatically whenever you reconnect."));
        replyScroll.addView(replyView);
        LinearLayout.LayoutParams rl = new LinearLayout.LayoutParams(-1, 0, 1f);
        rl.topMargin = dp(4);
        root.addView(replyScroll, rl);

        // --- 6. Bottom Voice & Text Command Bar ---
        LinearLayout row = new LinearLayout(this);
        row.setOrientation(LinearLayout.HORIZONTAL);
        row.setGravity(Gravity.CENTER_VERTICAL);
        input = new EditText(this);
        input.setHint("Ask RAINA anything or control phone...");
        input.setHintTextColor(MUTED);
        input.setTextColor(TEXT);
        input.setBackground(rounded(INPUT, BORDER, 10));
        input.setSingleLine(true);
        input.setPadding(dp(10), dp(8), dp(10), dp(8));
        row.addView(input, new LinearLayout.LayoutParams(0, -2, 1f));

        Button send = smallIconBtn("Send", CYAN, Color.BLACK);
        send.setOnClickListener(v -> sendCommand(input.getText().toString().trim()));
        row.addView(send);

        Button mic = smallIconBtn("\uD83C\uDFA4", INPUT, GREEN);
        mic.setOnClickListener(v -> listen());
        row.addView(mic);

        Button stop = smallIconBtn("\u25A0", Color.parseColor("#3B1D28"), Color.parseColor("#F87171"));
        stop.setOnClickListener(v -> interruptNow());
        row.addView(stop);

        LinearLayout.LayoutParams rp = new LinearLayout.LayoutParams(-1, -2);
        rp.topMargin = dp(6);
        root.addView(row, rp);
        setContentView(root);
    }

    TextView metricLine(String initial) {
        TextView t = new TextView(this);
        t.setText(initial);
        t.setTextColor(TEXT);
        t.setTextSize(11f);
        t.setPadding(0, dp(2), 0, 0);
        return t;
    }

    Button smallIconBtn(String label, int bg, int fg) {
        Button bt = new Button(this);
        bt.setText(label);
        bt.setTextColor(fg);
        bt.setTextSize(11f);
        bt.setTypeface(Typeface.DEFAULT_BOLD);
        bt.setBackground(rounded(bg, BORDER, 9));
        bt.setAllCaps(false);
        bt.setMinWidth(0);
        bt.setMinimumWidth(0);
        bt.setMinHeight(0);
        bt.setMinimumHeight(0);
        bt.setPadding(dp(8), dp(6), dp(8), dp(6));
        LinearLayout.LayoutParams lp = new LinearLayout.LayoutParams(-2, -2);
        lp.leftMargin = dp(4);
        bt.setLayoutParams(lp);
        return bt;
    }

    Button chipBtn(String label, int bg, int fg) {
        Button bt = smallIconBtn(label, bg, fg);
        LinearLayout.LayoutParams lp = new LinearLayout.LayoutParams(-2, -2);
        lp.rightMargin = dp(5);
        bt.setLayoutParams(lp);
        return bt;
    }

    void refreshModeBadge() {
        boolean online = OnlineLlamaClient.isOnline(this) && prefs.getBoolean("online_llama", true);
        if (online) {
            modeBadgeBtn.setText("\uD83C\uDF10 Online");
            modeBadgeBtn.setTextColor(Color.BLACK);
            modeBadgeBtn.setBackground(rounded(GREEN, GREEN, 9));
            statusView.setTextColor(GREEN);
            statusView.setText("\u25CF Online Pipe Active (Open-Source Llama + Online Audio Voice)");
        } else {
            modeBadgeBtn.setText("\u26A1 Offline");
            modeBadgeBtn.setTextColor(CYAN);
            modeBadgeBtn.setBackground(rounded(INPUT, BORDER, 9));
            statusView.setTextColor(CYAN);
            statusView.setText("\u25CF Standalone Offline Mode (Expanded On-Device Brain)");
        }
    }

    void showPipelineStatusDialog() {
        boolean online = OnlineLlamaClient.isOnline(this);
        boolean enabled = prefs.getBoolean("online_llama", true);
        LinearLayout box = new LinearLayout(this);
        box.setOrientation(LinearLayout.VERTICAL);
        box.setBackgroundColor(BG);
        box.setPadding(dp(16), dp(12), dp(16), dp(12));

        TextView msg = new TextView(this);
        msg.setTextColor(TEXT);
        msg.setTextSize(12.5f);
        msg.setText("RAINA runs 100% standalone on this phone.\n\n"
                + "• Network: " + (online ? "Online (Wi-Fi / Mobile Data)" : "Offline") + "\n"
                + "• AI & Voice Pipeline: " + (enabled && online ? "Online Open-Source Llama + High-Accuracy Voice Pipe" : "Expanded On-Device Offline Brain + Local Voice") + "\n"
                + "• Last Reply Source: " + brain.getLastSource() + "\n"
                + "• Active User Profile: " + brain.getActiveUserName() + "\n\n"
                + "Cross-device PC/Mobile joining is planned for a future release.");
        box.addView(msg);

        CheckBox toggleOnline = new CheckBox(this);
        toggleOnline.setText("Use Online Open-Source Llama & Voice Pipe when online");
        toggleOnline.setTextColor(TEXT);
        toggleOnline.setChecked(enabled);
        toggleOnline.setOnCheckedChangeListener((btn, checked) -> {
            prefs.edit().putBoolean("online_llama", checked).apply();
            refreshModeBadge();
        });
        box.addView(toggleOnline);

        new AlertDialog.Builder(this, android.R.style.Theme_Material_Dialog_Alert)
                .setTitle("\uD83C\uDF10 Mobile Standalone Pipeline")
                .setView(box)
                .setPositiveButton("Done", null)
                .setNeutralButton("Check Update", (d, w) -> AppUpdateChecker.checkAndPromptUpdate(MainActivity.this, false))
                .show();
    }

    // --- Floating Mini-Robot Icon Over Phone Apps ---
    void launchFloatingMiniIcon() {
        if (Build.VERSION.SDK_INT >= 23 && !Settings.canDrawOverlays(this)) {
            new AlertDialog.Builder(this, android.R.style.Theme_Material_Dialog_Alert)
                    .setTitle("Enable Small Floating RAINA Icon")
                    .setMessage("Allow 'Display over other apps' once so RAINA can sit as a small draggable mini-icon on your phone screen while you use other apps.")
                    .setPositiveButton("Grant Permission", (d, w) -> {
                        Intent i = new Intent(Settings.ACTION_MANAGE_OVERLAY_PERMISSION, Uri.parse("package:" + getPackageName()));
                        startActivityForResult(i, REQ_OVERLAY);
                    })
                    .setNegativeButton("Cancel", null)
                    .show();
            return;
        }
        startService(new Intent(this, FloatingRobotService.class));
        Toast.makeText(this, "RAINA Mini Icon active! Tap icon to talk, long-press to close.", Toast.LENGTH_SHORT).show();
        moveTaskToBack(true);
    }

    // --- Android Phone Management Dialogs (Apps, Files, Audio, Memories) ---
    void showInstalledAppsManager() {
        LinearLayout wrap = new LinearLayout(this);
        wrap.setOrientation(LinearLayout.VERTICAL);
        wrap.setBackgroundColor(BG);
        wrap.setPadding(dp(14), dp(10), dp(14), dp(10));

        EditText search = field("Search installed phone apps...", "", InputType.TYPE_CLASS_TEXT);
        wrap.addView(search);

        ScrollView sv = new ScrollView(this);
        final LinearLayout listCol = new LinearLayout(this);
        listCol.setOrientation(LinearLayout.VERTICAL);
        sv.addView(listCol);
        wrap.addView(sv, new LinearLayout.LayoutParams(-1, dp(360)));

        final AlertDialog dlg = new AlertDialog.Builder(this, android.R.style.Theme_Material_Dialog_Alert)
                .setTitle("\uD83D\uDCF1 Installed Phone Apps Manager")
                .setView(wrap)
                .setPositiveButton("Close", null)
                .create();

        final Runnable populate = () -> {
            listCol.removeAllViews();
            List<PhoneSystemManager.AppEntry> apps = phoneMgr.listLaunchableApps(search.getText().toString());
            int cap = Math.min(apps.size(), 80);
            for (int i = 0; i < cap; i++) {
                final PhoneSystemManager.AppEntry app = apps.get(i);
                LinearLayout row = new LinearLayout(MainActivity.this);
                row.setOrientation(LinearLayout.HORIZONTAL);
                row.setGravity(Gravity.CENTER_VERTICAL);
                row.setPadding(dp(6), dp(6), dp(6), dp(6));

                TextView nm = new TextView(MainActivity.this);
                nm.setText(app.label);
                nm.setTextColor(TEXT);
                nm.setTextSize(13f);
                row.addView(nm, new LinearLayout.LayoutParams(0, -2, 1f));

                Button openBtn = smallIconBtn("Open", INPUT, GREEN);
                openBtn.setOnClickListener(v -> {
                    phoneMgr.launchPackage(app.packageName);
                    dlg.dismiss();
                });
                row.addView(openBtn);

                Button infoBtn = smallIconBtn("Manage", CARD, CYAN);
                infoBtn.setOnClickListener(v -> phoneMgr.openAppDetailsSettings(app.packageName));
                row.addView(infoBtn);

                listCol.addView(row);
            }
        };
        populate.run();
        search.addTextChangedListener(new TextWatcher() {
            public void beforeTextChanged(CharSequence s, int st, int c, int a) {}
            public void onTextChanged(CharSequence s, int st, int b, int c) { populate.run(); }
            public void afterTextChanged(Editable s) {}
        });
        dlg.show();
    }

    void showPhoneFilesDialog() {
        LinearLayout box = new LinearLayout(this);
        box.setOrientation(LinearLayout.VERTICAL);
        box.setBackgroundColor(BG);
        box.setPadding(dp(16), dp(12), dp(16), dp(12));

        PhoneSystemManager.TelemetrySnapshot ts = phoneMgr.sampleTelemetry();
        TextView stSummary = new TextView(this);
        stSummary.setTextColor(TEXT);
        stSummary.setTextSize(12.5f);
        stSummary.setText(String.format(Locale.US, "Internal Storage: %.1f GB used / %.1f GB total (%.1f GB free)\n\n• %s\n\n• %s\n\n• %s",
                ts.storageUsedGb, ts.storageTotalGb, ts.storageFreeGb,
                phoneMgr.inspectPhoneFolder("downloads"),
                phoneMgr.inspectPhoneFolder("documents"),
                phoneMgr.inspectPhoneFolder("pictures")));
        box.addView(stSummary);

        Button openSysStorage = chipBtn("Open Android Storage Manager", CYAN, Color.BLACK);
        openSysStorage.setOnClickListener(v -> phoneMgr.openSystemPanel("storage"));
        LinearLayout.LayoutParams lp = new LinearLayout.LayoutParams(-2, -2);
        lp.topMargin = dp(10);
        box.addView(openSysStorage, lp);

        new AlertDialog.Builder(this, android.R.style.Theme_Material_Dialog_Alert)
                .setTitle("\uD83D\uDCC2 Phone Storage & Folders")
                .setView(box)
                .setPositiveButton("Done", null)
                .show();
    }

    void showPhoneAudioDialog() {
        LinearLayout box = new LinearLayout(this);
        box.setOrientation(LinearLayout.VERTICAL);
        box.setBackgroundColor(BG);
        box.setPadding(dp(16), dp(12), dp(16), dp(12));

        final TextView mediaLbl = label("Media Volume: " + phoneMgr.getStreamPercent(AudioManager.STREAM_MUSIC) + "%");
        box.addView(mediaLbl);
        box.addView(seek(100, phoneMgr.getStreamPercent(AudioManager.STREAM_MUSIC), new Chg() {
            public void onProgressChanged(SeekBar s, int p, boolean u) {
                if (u) phoneMgr.setStreamPercent(AudioManager.STREAM_MUSIC, p);
                mediaLbl.setText("Media Volume: " + p + "%");
            }
        }));

        final TextView ringLbl = label("Ring & Notification Volume: " + phoneMgr.getStreamPercent(AudioManager.STREAM_RING) + "%");
        box.addView(ringLbl);
        box.addView(seek(100, phoneMgr.getStreamPercent(AudioManager.STREAM_RING), new Chg() {
            public void onProgressChanged(SeekBar s, int p, boolean u) {
                if (u) phoneMgr.setStreamPercent(AudioManager.STREAM_RING, p);
                ringLbl.setText("Ring & Notification Volume: " + p + "%");
            }
        }));

        final TextView alarmLbl = label("Alarm Volume: " + phoneMgr.getStreamPercent(AudioManager.STREAM_ALARM) + "%");
        box.addView(alarmLbl);
        box.addView(seek(100, phoneMgr.getStreamPercent(AudioManager.STREAM_ALARM), new Chg() {
            public void onProgressChanged(SeekBar s, int p, boolean u) {
                if (u) phoneMgr.setStreamPercent(AudioManager.STREAM_ALARM, p);
                alarmLbl.setText("Alarm Volume: " + p + "%");
            }
        }));

        new AlertDialog.Builder(this, android.R.style.Theme_Material_Dialog_Alert)
                .setTitle("\uD83D\uDD0A Phone Audio Controller")
                .setView(box)
                .setPositiveButton("Done", null)
                .show();
    }

    void showMemoriesManagerDialog() {
        LinearLayout box = new LinearLayout(this);
        box.setOrientation(LinearLayout.VERTICAL);
        box.setBackgroundColor(BG);
        box.setPadding(dp(16), dp(12), dp(16), dp(12));

        final EditText newMem = field("Add a note or preference for " + brain.getActiveUserName() + "...", "", InputType.TYPE_CLASS_TEXT);
        box.addView(newMem);

        final TextView listTv = new TextView(this);
        listTv.setTextColor(TEXT);
        listTv.setTextSize(12.5f);
        listTv.setPadding(0, dp(8), 0, dp(8));
        Runnable refreshList = () -> {
            List<String> m = brain.listMemories(25);
            if (m.isEmpty()) {
                listTv.setText("No saved memories yet.");
            } else {
                StringBuilder sb = new StringBuilder();
                for (String item : m) sb.append("• ").append(item).append("\n");
                listTv.setText(sb.toString());
            }
        };
        refreshList.run();

        Button addBtn = chipBtn("Save Memory Locally", CYAN, Color.BLACK);
        addBtn.setOnClickListener(v -> {
            String txt = newMem.getText().toString().trim();
            if (!txt.isEmpty()) {
                Toast.makeText(this, brain.saveMemory(txt), Toast.LENGTH_SHORT).show();
                newMem.setText("");
                refreshList.run();
            }
        });
        box.addView(addBtn);

        ScrollView sv = new ScrollView(this);
        sv.addView(listTv);
        box.addView(sv, new LinearLayout.LayoutParams(-1, dp(220)));

        new AlertDialog.Builder(this, android.R.style.Theme_Material_Dialog_Alert)
                .setTitle("\uD83E\uDDE0 Local Phone Memory (" + brain.getActiveUserName() + ")")
                .setView(box)
                .setNeutralButton("Clear All", (d, w) -> {
                    brain.clearMemories();
                    Toast.makeText(this, "Cleared local phone memories.", Toast.LENGTH_SHORT).show();
                })
                .setPositiveButton("Done", null)
                .show();
    }

    // --- Periodic Phone Hardware Telemetry Ticker ---
    void refreshPhoneTelemetry() {
        PhoneSystemManager.TelemetrySnapshot ts = phoneMgr.sampleTelemetry();
        batMetric.setText("\uD83D\uDD0B Battery: " + (ts.batteryPct >= 0 ? ts.batteryPct + "%" : "OK")
                + (ts.charging ? " \u26A1" : "")
                + (ts.tempCelsius > 0 ? String.format(Locale.US, " \u00B7 %.1f\u00B0C", ts.tempCelsius) : ""));
        ramMetric.setText(String.format(Locale.US, "\uD83E\uDDE0 RAM: %.1f / %.1f GB (%d%%)", ts.ramUsedGb, ts.ramTotalGb, ts.ramPercent));
        storageMetric.setText(String.format(Locale.US, "\uD83D\uDCBE Storage: %.1f GB free (%d%% used)", ts.storageFreeGb, ts.storagePercent));
        refreshModeBadge();
    }

    void startPhoneTelemetryTicker() {
        new Thread(() -> {
            while (active) {
                try {
                    ui.post(this::refreshPhoneTelemetry);
                    Thread.sleep(4000);
                } catch (Exception ignored) {
                }
            }
        }).start();
    }

    void stopInlineRecognizer() {
        if (speechRec != null) {
            try {
                speechRec.cancel();
                speechRec.destroy();
            } catch (Exception ignored) {
            }
            speechRec = null;
        }
        isListeningInline = false;
    }

    void interruptNow() {
        activeUtteranceSeq++;
        if (tts != null) tts.stop();
        stopInlineRecognizer();
        setVisualState("interrupted");
        setReply("Stopped. Tap my icon or type anytime to continue.");
    }

    void refreshSwitcherStrip() {
        switcherRow.removeAllViews();
        for (int i = 0; i < ROBOT_NAMES.length; i++) {
            final int idx = i;
            boolean sel = (robot.format == idx);
            LinearLayout chip = new LinearLayout(this);
            chip.setOrientation(LinearLayout.HORIZONTAL);
            chip.setGravity(Gravity.CENTER_VERTICAL);
            chip.setPadding(dp(7), dp(4), dp(9), dp(4));
            chip.setBackground(rounded(sel ? CYAN : CARD, sel ? CYAN : BORDER, 14));

            Bitmap thumb = robot.getThumbnail(idx, dp(20));
            if (thumb != null) {
                ImageView iv = new ImageView(this);
                iv.setImageBitmap(thumb);
                LinearLayout.LayoutParams ilp = new LinearLayout.LayoutParams(dp(18), dp(18));
                ilp.rightMargin = dp(4);
                chip.addView(iv, ilp);
            }

            TextView tv = new TextView(this);
            tv.setText(ROBOT_NAMES[idx]);
            tv.setTextSize(10.5f);
            tv.setTypeface(Typeface.DEFAULT_BOLD);
            tv.setTextColor(sel ? Color.parseColor("#04101F") : TEXT);
            chip.addView(tv);

            chip.setOnClickListener(v -> selectRobotFormat(idx));
            LinearLayout.LayoutParams clp = new LinearLayout.LayoutParams(-2, -2);
            clp.rightMargin = dp(5);
            switcherRow.addView(chip, clp);
        }
        String style = prefs.getString("style", "Natural Conversation");
        activeBotLabel.setText(ROBOT_NAMES[Math.max(0, Math.min(robot.format, ROBOT_NAMES.length - 1))] + " \u00B7 " + brain.getActiveUserName() + " \u00B7 " + style);
    }

    void selectRobotFormat(int fmt) {
        robot.format = fmt;
        saveColors();
        refreshSwitcherStrip();
        robot.invalidate();
    }

    void loadAppearance() {
        robot.shell = col("shell", "#F6F9FF");
        robot.trim = col("trim", "#1A2352");
        robot.eyes = col("eyes", "#4DF7FF");
        robot.core = col("core", "#7B61FF");
        robot.format = prefs.getInt("format", 0);
        robot.walking = prefs.getBoolean("walk", true);
    }

    int col(String k, String def) {
        try {
            return Color.parseColor(prefs.getString(k, def));
        } catch (Exception e) {
            return Color.parseColor(def);
        }
    }

    String hex(int c) {
        return String.format("#%06X", c & 0xFFFFFF);
    }

    void saveColors() {
        prefs.edit()
                .putString("shell", hex(robot.shell))
                .putString("trim", hex(robot.trim))
                .putString("eyes", hex(robot.eyes))
                .putString("core", hex(robot.core))
                .putInt("format", robot.format)
                .putBoolean("walk", robot.walking)
                .apply();
    }

    void handleHeardTranscript(String raw) {
        if (raw == null) return;
        String cleaned = raw.trim().replaceAll("(?i)\\b(Rayna|Reina|Ryna|Rainha)\\b", "RAINA");
        cleaned = cleaned.replaceAll("(?i)\\b(hello|hey|hi|okay|ok)\\s+(Reno|Rainer|Trainer|Rena|Rina)\\b", "$1 RAINA");
        if (cleaned.isEmpty()) return;

        // Deduplicate rapid duplicate callbacks from OEM SpeechRecognizer implementations
        long now = System.currentTimeMillis();
        if (cleaned.equalsIgnoreCase(lastHeardText) && (now - lastHeardTs) < 1600L) {
            return;
        }
        lastHeardText = cleaned;
        lastHeardTs = now;
        sendCommand(cleaned);
    }

    void sendCommand(String text) {
        if (text == null || text.trim().isEmpty()) return;
        String trimmed = text.trim();
        input.setText("");

        // Stop any previous speech immediately to prevent audio overlap/replay
        activeUtteranceSeq++;
        if (tts != null) tts.stop();
        stopInlineRecognizer();

        String cfgStyle = prefs.getString("style", "Natural Conversation");
        boolean autoStyle = prefs.getBoolean("auto_style", true);
        final String effStyle = RainaStandaloneBrain.selectAutoStyle(trimmed, cfgStyle, autoStyle);
        String low = trimmed.toLowerCase(Locale.ROOT).trim();

        if (low.contains("mini icon") || low.contains("float icon") || low.equals("minimize")) {
            launchFloatingMiniIcon();
            return;
        }
        if (low.equals("check update") || low.equals("update app") || low.equals("update raina")) {
            AppUpdateChecker.checkAndPromptUpdate(this, false);
            return;
        }
        for (String sName : RainaStandaloneBrain.RESPONSE_STYLES) {
            if (low.contains(sName.toLowerCase(Locale.ROOT))) {
                prefs.edit().putString("style", sName).putBoolean("auto_style", false).apply();
                refreshSwitcherStrip();
                String msg = "Switched response style to " + sName + ".";
                setReply(msg);
                if (prefs.getBoolean("speak", true)) speak(msg);
                return;
            }
        }

        boolean onlinePipe = OnlineLlamaClient.isOnline(this) && prefs.getBoolean("online_llama", true);
        setVisualState("thinking");
        statusView.setTextColor(onlinePipe ? GREEN : CYAN);
        statusView.setText(onlinePipe ? "\u25CF Thinking via Online Open-Source Llama..." : "\u25CF Thinking locally (Offline Standalone)...");

        new Thread(() -> {
            String rep = brain.processStandalone(trimmed, effStyle, dueMsg -> ui.post(() -> {
                setReply("\u23F0 " + dueMsg);
                if (prefs.getBoolean("speak", true)) speak(dueMsg);
            }));
            String src = brain.getLastSource();
            ui.post(() -> {
                setVisualState("idle");
                refreshPhoneTelemetry();
                refreshSwitcherStrip();
                statusView.setText("\u25CF " + src);
                setReply(rep);
                if (prefs.getBoolean("speak", true)) speak(rep);
            });
        }).start();
    }

    void setReply(String s) {
        replyView.setText(s);
    }

    void speak(String text) {
        if (!ttsReady || text == null || text.isEmpty()) return;
        String clean = text
                .replaceAll("```[\\s\\S]*?```", " Here is the code example. ")
                .replaceAll("[`*_#]", "")
                .replace("RAINA", "Rayna");
        float pitch = 1f + prefs.getInt("pitch", 0) * 0.05f;
        float rate = prefs.getInt("speed10", 10) / 10f;
        tts.setPitch(Math.max(0.5f, pitch));
        tts.setSpeechRate(Math.max(0.5f, rate));
        Bundle p = new Bundle();
        p.putFloat(TextToSpeech.Engine.KEY_PARAM_VOLUME, prefs.getInt("volume", 95) / 100f);
        if (OnlineLlamaClient.isOnline(this) && prefs.getBoolean("online_llama", true)) {
            p.putString(TextToSpeech.Engine.KEY_FEATURE_NETWORK_SYNTHESIS, "true");
        }
        String uttId = "raina_utt_" + (++activeUtteranceSeq);
        setVisualState("speaking");
        tts.speak(clean, TextToSpeech.QUEUE_FLUSH, p, uttId);
    }

    void listen() {
        // Barge-in immediately if speaking
        activeUtteranceSeq++;
        if (tts != null && tts.isSpeaking()) {
            tts.stop();
        }
        if (isListeningInline) {
            stopInlineRecognizer();
            setVisualState("idle");
            return;
        }
        if (Build.VERSION.SDK_INT >= 23 && checkSelfPermission(Manifest.permission.RECORD_AUDIO) != PackageManager.PERMISSION_GRANTED) {
            pendingListenAfterPerm = true;
            requestPermissions(new String[]{Manifest.permission.RECORD_AUDIO}, REQ_RECORD_AUDIO);
            return;
        }

        final boolean useOnlinePipe = OnlineLlamaClient.isOnline(this) && prefs.getBoolean("online_llama", true);

        // Primary: Inline adaptive SpeechRecognizer (Online Audio Pipe when online, Offline when offline!)
        if (SpeechRecognizer.isRecognitionAvailable(this)) {
            try {
                stopInlineRecognizer();
                speechRec = SpeechRecognizer.createSpeechRecognizer(this);
                speechRec.setRecognitionListener(new RecognitionListener() {
                    @Override public void onReadyForSpeech(Bundle params) {
                        ui.post(() -> {
                            setVisualState("listening");
                            statusView.setTextColor(useOnlinePipe ? GREEN : CYAN);
                            statusView.setText(useOnlinePipe ? "\u25C9 Listening (Online Audio Pipe)..." : "\u25C9 Listening (Offline On-Device)...");
                        });
                    }
                    @Override public void onBeginningOfSpeech() {}
                    @Override public void onRmsChanged(float rmsdB) {
                        float lvl = Math.max(0f, Math.min(1f, (rmsdB + 2f) / 10f));
                        robot.micLevel = lvl;
                    }
                    @Override public void onBufferReceived(byte[] buffer) {}
                    @Override public void onEndOfSpeech() {
                        ui.post(() -> setVisualState("thinking"));
                    }
                    @Override public void onError(int error) {
                        ui.post(() -> {
                            stopInlineRecognizer();
                            setVisualState("idle");
                            // If inline service fails with client/network/server error, seamlessly open fallback dialog once
                            if (error == SpeechRecognizer.ERROR_SERVER || error == SpeechRecognizer.ERROR_AUDIO
                                    || error == SpeechRecognizer.ERROR_RECOGNIZER_BUSY) {
                                launchFallbackSpeechDialog(useOnlinePipe);
                            } else {
                                refreshModeBadge();
                            }
                        });
                    }
                    @Override public void onResults(Bundle results) {
                        ArrayList<String> matches = results != null ? results.getStringArrayList(SpeechRecognizer.RESULTS_RECOGNITION) : null;
                        ui.post(() -> {
                            stopInlineRecognizer();
                            setVisualState("idle");
                            if (matches != null && !matches.isEmpty()) {
                                handleHeardTranscript(matches.get(0));
                            }
                        });
                    }
                    @Override public void onPartialResults(Bundle partialResults) {
                        ArrayList<String> parts = partialResults != null ? partialResults.getStringArrayList(SpeechRecognizer.RESULTS_RECOGNITION) : null;
                        if (parts != null && !parts.isEmpty()) {
                            String p = parts.get(0);
                            ui.post(() -> statusView.setText("\u25C9 " + p));
                        }
                    }
                    @Override public void onEvent(int eventType, Bundle params) {}
                });

                Intent ri = new Intent(RecognizerIntent.ACTION_RECOGNIZE_SPEECH);
                ri.putExtra(RecognizerIntent.EXTRA_LANGUAGE_MODEL, RecognizerIntent.LANGUAGE_MODEL_FREE_FORM);
                ri.putExtra(RecognizerIntent.EXTRA_LANGUAGE, Locale.getDefault().toString());
                ri.putExtra(RecognizerIntent.EXTRA_PARTIAL_RESULTS, true);
                ri.putExtra(RecognizerIntent.EXTRA_MAX_RESULTS, 3);
                // Switch seamlessly between online high-accuracy audio pipe and offline recognition!
                ri.putExtra(RecognizerIntent.EXTRA_PREFER_OFFLINE, !useOnlinePipe);
                ri.putExtra(RecognizerIntent.EXTRA_SPEECH_INPUT_COMPLETE_SILENCE_LENGTH_MILLIS, 1400L);
                isListeningInline = true;
                setVisualState("listening");
                speechRec.startListening(ri);
                return;
            } catch (Exception ignored) {
                stopInlineRecognizer();
            }
        }
        launchFallbackSpeechDialog(useOnlinePipe);
    }

    void launchFallbackSpeechDialog(boolean useOnlinePipe) {
        try {
            setVisualState("listening");
            Intent i = new Intent(RecognizerIntent.ACTION_RECOGNIZE_SPEECH);
            i.putExtra(RecognizerIntent.EXTRA_LANGUAGE_MODEL, RecognizerIntent.LANGUAGE_MODEL_FREE_FORM);
            i.putExtra(RecognizerIntent.EXTRA_PREFER_OFFLINE, !useOnlinePipe);
            i.putExtra(RecognizerIntent.EXTRA_PROMPT, useOnlinePipe ? "Speak to RAINA (Online Voice)" : "Speak to RAINA (Offline Voice)");
            startActivityForResult(i, REQ_SPEECH_FALLBACK);
        } catch (Exception e) {
            setVisualState("error");
            Toast.makeText(this, "Voice input unavailable on this device — type below.", Toast.LENGTH_LONG).show();
        }
    }

    @Override
    public void onRequestPermissionsResult(int req, String[] perms, int[] results) {
        super.onRequestPermissionsResult(req, perms, results);
        if (req == REQ_RECORD_AUDIO && pendingListenAfterPerm) {
            pendingListenAfterPerm = false;
            if (results.length > 0 && results[0] == PackageManager.PERMISSION_GRANTED) {
                listen();
            } else {
                Toast.makeText(this, "Microphone permission is needed to talk to RAINA.", Toast.LENGTH_SHORT).show();
            }
        }
    }

    @Override
    protected void onActivityResult(int req, int res, Intent data) {
        super.onActivityResult(req, res, data);
        setVisualState("idle");
        if (req == REQ_OVERLAY) {
            if (Build.VERSION.SDK_INT < 23 || Settings.canDrawOverlays(this)) {
                launchFloatingMiniIcon();
            }
            return;
        }
        if (req == REQ_SPEECH_FALLBACK && res == RESULT_OK && data != null) {
            ArrayList<String> r = data.getStringArrayListExtra(RecognizerIntent.EXTRA_RESULTS);
            if (r != null && !r.isEmpty()) {
                handleHeardTranscript(r.get(0));
            }
        }
    }

    TextView label(String s) {
        TextView t = new TextView(this);
        t.setText(s);
        t.setTextColor(CYAN);
        t.setTypeface(Typeface.DEFAULT_BOLD);
        t.setTextSize(11.5f);
        t.setPadding(0, dp(10), 0, dp(4));
        return t;
    }

    EditText field(String hint, String val, int type) {
        EditText e = new EditText(this);
        e.setHint(hint);
        e.setText(val);
        e.setTextColor(TEXT);
        e.setHintTextColor(MUTED);
        e.setBackground(rounded(INPUT, BORDER, 8));
        e.setInputType(type);
        e.setPadding(dp(10), dp(8), dp(10), dp(8));
        LinearLayout.LayoutParams lp = new LinearLayout.LayoutParams(-1, -2);
        lp.bottomMargin = dp(5);
        e.setLayoutParams(lp);
        return e;
    }

    SeekBar seek(int max, int val, SeekBar.OnSeekBarChangeListener l) {
        SeekBar s = new SeekBar(this);
        s.setMax(max);
        s.setProgress(val);
        s.setOnSeekBarChangeListener(l);
        return s;
    }

    abstract class Chg implements SeekBar.OnSeekBarChangeListener {
        public void onStartTrackingTouch(SeekBar s) {}
        public void onStopTrackingTouch(SeekBar s) {}
    }

    void showSettings() {
        ScrollView sv = new ScrollView(this);
        sv.setBackgroundColor(BG);
        LinearLayout box = new LinearLayout(this);
        box.setOrientation(LinearLayout.VERTICAL);
        box.setPadding(dp(16), dp(12), dp(16), dp(16));
        sv.addView(box);

        // 1. User Profile Switcher (Isolated Per-User Memories)
        box.addView(label("ACTIVE USER PROFILE (" + brain.getActiveUserName() + ")"));
        LinearLayout userRow = new LinearLayout(this);
        userRow.setOrientation(LinearLayout.HORIZONTAL);
        final EditText userInput = field("Enter name to switch/create...", "", InputType.TYPE_CLASS_TEXT);
        userRow.addView(userInput, new LinearLayout.LayoutParams(0, -2, 1f));
        Button switchBtn = smallIconBtn("Switch", CYAN, Color.BLACK);
        switchBtn.setOnClickListener(v -> {
            String nm = userInput.getText().toString().trim();
            if (!nm.isEmpty()) {
                String res = brain.switchOrCreateUser(nm);
                userInput.setText("");
                refreshSwitcherStrip();
                setReply(res);
                Toast.makeText(this, res, Toast.LENGTH_SHORT).show();
            }
        });
        userRow.addView(switchBtn);
        box.addView(userRow);

        // 2. Online Open-Source Llama & Voice Pipe
        box.addView(label("ONLINE OPEN-SOURCE LLAMA & VOICE PIPE"));
        CheckBox onlineChk = new CheckBox(this);
        onlineChk.setText("Auto Online Llama & Voice Pipe when online");
        onlineChk.setTextColor(TEXT);
        onlineChk.setChecked(prefs.getBoolean("online_llama", true));
        onlineChk.setOnCheckedChangeListener((b, on) -> {
            prefs.edit().putBoolean("online_llama", on).apply();
            refreshModeBadge();
        });
        box.addView(onlineChk);

        CheckBox contChk = new CheckBox(this);
        contChk.setText("Continuous hands-free follow-up listening");
        contChk.setTextColor(TEXT);
        contChk.setChecked(prefs.getBoolean("continuous_mode", false));
        contChk.setOnCheckedChangeListener((b, on) -> prefs.edit().putBoolean("continuous_mode", on).apply());
        box.addView(contChk);

        final EditText urlFld = field("Optional custom Llama URL (blank = auto built-in)", prefs.getString("llama_url", ""), InputType.TYPE_CLASS_TEXT | InputType.TYPE_TEXT_VARIATION_URI);
        final EditText modFld = field("Optional model name (e.g. meta-llama/Llama-3.3-70B-Instruct)", prefs.getString("llama_model", ""), InputType.TYPE_CLASS_TEXT);
        final EditText keyFld = field("Optional API key (only for custom endpoints)", prefs.getString("llama_key", ""), InputType.TYPE_CLASS_TEXT | InputType.TYPE_TEXT_VARIATION_PASSWORD);
        box.addView(urlFld);
        box.addView(modFld);
        box.addView(keyFld);

        // 3. Robot Icon Size & Floating Mini-Icon
        final int curDp = prefs.getInt("icon_dp", 86);
        final TextView szLbl = label("ROBOT ICON SIZE ON PHONE: " + curDp + "dp");
        box.addView(szLbl);
        box.addView(seek(80, curDp - 56, new Chg() {
            public void onProgressChanged(SeekBar s, int p, boolean u) {
                int newDp = 56 + p;
                prefs.edit().putInt("icon_dp", newDp).apply();
                szLbl.setText("ROBOT ICON SIZE ON PHONE: " + newDp + "dp");
                robot.setLayoutParams(new LinearLayout.LayoutParams(dp(newDp), dp(newDp)));
            }
        }));
        Button floatNow = chipBtn("\u25C9 Pop Out as Small Floating Phone Icon (54dp)", CYAN, Color.BLACK);
        floatNow.setOnClickListener(v -> launchFloatingMiniIcon());
        box.addView(floatNow);

        // 4. Conversational Response Style (All 8 Modes)
        box.addView(label("CONVERSATIONAL RESPONSE STYLE (8 MODES)"));
        Spinner styleSpin = new Spinner(this);
        styleSpin.setAdapter(new ArrayAdapter<>(this, android.R.layout.simple_spinner_dropdown_item, RainaStandaloneBrain.RESPONSE_STYLES));
        String curSt = prefs.getString("style", "Natural Conversation");
        for (int i = 0; i < RainaStandaloneBrain.RESPONSE_STYLES.length; i++) {
            if (RainaStandaloneBrain.RESPONSE_STYLES[i].equals(curSt)) styleSpin.setSelection(i);
        }
        styleSpin.setOnItemSelectedListener(new AdapterView.OnItemSelectedListener() {
            public void onItemSelected(AdapterView<?> a, View v, int pos, long id) {
                prefs.edit().putString("style", RainaStandaloneBrain.RESPONSE_STYLES[pos]).apply();
                refreshSwitcherStrip();
            }
            public void onNothingSelected(AdapterView<?> a) {}
        });
        box.addView(styleSpin);

        CheckBox autoStChk = new CheckBox(this);
        autoStChk.setText("Auto-select response style based on my objective");
        autoStChk.setTextColor(TEXT);
        autoStChk.setChecked(prefs.getBoolean("auto_style", true));
        autoStChk.setOnCheckedChangeListener((b, on) -> prefs.edit().putBoolean("auto_style", on).apply());
        box.addView(autoStChk);

        // 5. Robot Format Selector & Color Themes
        box.addView(label("CHOOSE ROBOT (ALL 7 RAINA ROBOTS)"));
        Spinner botSpin = new Spinner(this);
        botSpin.setAdapter(new ArrayAdapter<>(this, android.R.layout.simple_spinner_dropdown_item, ROBOT_NAMES));
        botSpin.setSelection(robot.format);
        botSpin.setOnItemSelectedListener(new AdapterView.OnItemSelectedListener() {
            public void onItemSelected(AdapterView<?> a, View v, int pos, long id) {
                selectRobotFormat(pos);
            }
            public void onNothingSelected(AdapterView<?> a) {}
        });
        box.addView(botSpin);

        box.addView(label("RAINA COLOR THEMES"));
        LinearLayout pr1 = new LinearLayout(this), pr2 = new LinearLayout(this);
        for (int i = 0; i < PRESETS.length; i++) {
            final String[] ps = PRESETS[i];
            Button bt = smallIconBtn(ps[0], INPUT, Color.parseColor(ps[3]));
            bt.setOnClickListener(v -> {
                robot.shell = Color.parseColor(ps[1]);
                robot.trim = Color.parseColor(ps[2]);
                robot.eyes = Color.parseColor(ps[3]);
                robot.core = Color.parseColor(ps[4]);
                saveColors();
                robot.invalidate();
            });
            (i < 4 ? pr1 : pr2).addView(bt);
        }
        box.addView(pr1);
        box.addView(pr2);

        // 6. Voice Customiser
        box.addView(label("VOICE OUTPUT"));
        CheckBox sp = new CheckBox(this);
        sp.setText("Speak RAINA replies aloud");
        sp.setTextColor(TEXT);
        sp.setChecked(prefs.getBoolean("speak", true));
        sp.setOnCheckedChangeListener((b, on) -> prefs.edit().putBoolean("speak", on).apply());
        box.addView(sp);

        final TextView pl = new TextView(this), sl = new TextView(this);
        pl.setTextColor(MUTED);
        sl.setTextColor(MUTED);
        pl.setText("Pitch: " + prefs.getInt("pitch", 0));
        sl.setText("Speed: " + (prefs.getInt("speed10", 10) / 10f) + "x");
        box.addView(pl);
        box.addView(seek(20, prefs.getInt("pitch", 0) + 10, new Chg() {
            public void onProgressChanged(SeekBar s, int p, boolean u) {
                prefs.edit().putInt("pitch", p - 10).apply();
                pl.setText("Pitch: " + (p - 10));
            }
        }));
        box.addView(sl);
        box.addView(seek(15, prefs.getInt("speed10", 10) - 5, new Chg() {
            public void onProgressChanged(SeekBar s, int p, boolean u) {
                prefs.edit().putInt("speed10", p + 5).apply();
                sl.setText("Speed: " + ((p + 5) / 10f) + "x");
            }
        }));

        // 7. Updates & Standalone Architecture Info
        box.addView(label("APP UPDATES & STANDALONE INFO"));
        TextView verInfo = new TextView(this);
        verInfo.setTextColor(MUTED);
        verInfo.setTextSize(11.5f);
        verInfo.setText("Version v" + AppUpdateChecker.getInstalledVersion(this) + " (build " + AppUpdateChecker.getInstalledVersionCode(this) + ")\nPure Standalone Mode — Cross-device joining is planned for a future release.");
        box.addView(verInfo);

        Button updBtn = chipBtn("\u2B07 Check & Install Update from GitHub", GREEN, Color.BLACK);
        updBtn.setOnClickListener(v -> AppUpdateChecker.checkAndPromptUpdate(MainActivity.this, false));
        LinearLayout.LayoutParams ulp = new LinearLayout.LayoutParams(-2, -2);
        ulp.topMargin = dp(6);
        box.addView(updBtn, ulp);

        new AlertDialog.Builder(this, android.R.style.Theme_Material_Dialog_Alert)
                .setTitle("RAINA Standalone Settings")
                .setView(sv)
                .setPositiveButton("Save & Done", (d, w) -> {
                    prefs.edit()
                            .putString("llama_url", urlFld.getText().toString().trim())
                            .putString("llama_model", modFld.getText().toString().trim())
                            .putString("llama_key", keyFld.getText().toString().trim())
                            .apply();
                    refreshModeBadge();
                })
                .setNeutralButton("Clear Chat", (d, w) -> {
                    brain.clearHistory();
                    Toast.makeText(this, "Cleared chat history for " + brain.getActiveUserName() + ".", Toast.LENGTH_SHORT).show();
                })
                .show();
    }

    @Override
    protected void onDestroy() {
        active = false;
        stopInlineRecognizer();
        if (tts != null) {
            tts.stop();
            tts.shutdown();
        }
        if (brain != null) {
            brain.close();
        }
        super.onDestroy();
    }
}
