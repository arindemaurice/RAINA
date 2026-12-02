package com.arindemaurice.raina;

import android.app.Activity;
import android.app.AlertDialog;
import android.content.Intent;
import android.content.SharedPreferences;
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
import android.speech.RecognizerIntent;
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

import org.json.JSONArray;
import org.json.JSONObject;

import java.io.BufferedReader;
import java.io.InputStreamReader;
import java.io.OutputStream;
import java.net.HttpURLConnection;
import java.net.URL;
import java.nio.charset.StandardCharsets;
import java.util.ArrayList;
import java.util.List;
import java.util.Locale;

/**
 * RAINA Standalone Android Phone Management System + Compact Mini-Robot Icon + On-Demand PC Link.
 * Author: Arinde Maurice
 *
 * Architecture:
 * 1. Android's Own System Manager: Live phone Battery/Temp, RAM/Memory cleaner, Storage & Folder explorer,
 *    searchable Installed Apps Manager (Open / App Info / Uninstall), Phone Audio & System Panel controls,
 *    local SQLite memories, timers, math, and 8-style offline voice intelligence.
 * 2. Smaller Robot Icon on Phone:
 *    - Compact 88dp interactive robot icon beside live phone telemetry (adjustable in Settings), AND
 *    - "Float Mini" mode (`FloatingRobotService`) shrinking RAINA into a small 54dp draggable floating icon
 *      over all your other phone apps!
 * 3. Connect to PC at Your Own Time:
 *    - Small `🖥` icon pill in the top header (`pcLinkIconBtn`) lets you connect to or disconnect from your PC
 *      whenever YOU choose over shared Wi-Fi, without cluttering the phone manager!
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

    static final String[] ROBOT_IDS = {
            "raina_classic",
            "astra_hover_pod",
            "aero_bipedal",
            "cyber_analyst",
            "vector_hover_pod",
            "vector_bipedal",
            "vector_analyst"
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

    SharedPreferences prefs;
    RainaStandaloneBrain brain;
    PhoneSystemManager phoneMgr;
    RobotView robot;
    LinearLayout robotStageHolder;
    LinearLayout switcherRow;
    Button pcLinkIconBtn;
    TextView batMetric, ramMetric, storageMetric;
    TextView replyView, statusView, activeBotLabel;
    EditText input;
    TextToSpeech tts;
    boolean ttsReady = false;
    final Handler ui = new Handler(Looper.getMainLooper());
    volatile boolean active = true;

    // On-demand PC link ("at its time"): false until user taps the small PC icon!
    volatile boolean pcSessionWanted = false;
    volatile String connectedPcUrl = null;
    volatile String connectedPcHost = "";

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
        startPhoneTelemetryTicker();
        autoRemoveLegacyRynaIfInstalled();
        if (getIntent() != null && getIntent().getBooleanExtra("auto_listen", false)) {
            ui.postDelayed(this::listen, 350);
        }
    }

    /** Automatically detects any legacy out-of-production RYNA Android app and triggers removal so RAINA replaces it cleanly. */
    void autoRemoveLegacyRynaIfInstalled() {
        try {
            android.content.pm.PackageManager pm = getPackageManager();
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
            Intent del = new Intent(Intent.ACTION_DELETE, Uri.parse("package:" + legacyPkg));
            startActivity(del);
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

        // --- 1. Top Header with Compact Floating-Mini Button + Small On-Demand PC-Link Icon ---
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
        sub.setText("Android System Manager \u00B7 Tap Icon = Talk");
        sub.setTextColor(MUTED);
        sub.setTextSize(10.5f);
        titles.addView(sub);
        hdr.addView(titles, new LinearLayout.LayoutParams(0, -2, 1f));

        // Small Floating Mini-Icon launcher (shrinks RAINA into a 54dp floating icon on phone!)
        Button miniBtn = smallIconBtn("\u25C9 Mini", INPUT, CYAN);
        miniBtn.setOnClickListener(v -> launchFloatingMiniIcon());
        hdr.addView(miniBtn);

        // Small On-Demand PC-Connect Icon ("connect to PC at its time as a smaller icon")
        pcLinkIconBtn = smallIconBtn("\uD83D\uDDA5", INPUT, MUTED);
        pcLinkIconBtn.setOnClickListener(v -> openOnDemandPcConnector());
        hdr.addView(pcLinkIconBtn);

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

        // --- 3. One-Tap Robot Avatar Switcher (Compact) ---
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
        statusView.setText("\u25CF Android System Manager Active (100% Standalone Offline)");
        root.addView(statusView);

        ScrollView replyScroll = new ScrollView(this);
        replyScroll.setBackground(rounded(CARD, BORDER, 12));
        replyScroll.setPadding(dp(10), dp(8), dp(10), dp(8));
        replyView = new TextView(this);
        replyView.setTextColor(TEXT);
        replyView.setTextSize(13f);
        replyView.setText("Hi, I'm RAINA—your standalone Android System Manager! Tap my icon above to speak, manage installed apps, clean RAM/cache, control phone audio, check storage, or tap '\u25C9 Mini' to float me as a small icon over your phone. Tap the small '\uD83D\uDDA5' icon anytime you want to link to your PC!");
        replyScroll.addView(replyView);
        LinearLayout.LayoutParams rl = new LinearLayout.LayoutParams(-1, 0, 1f);
        rl.topMargin = dp(4);
        root.addView(replyScroll, rl);

        // --- 6. Bottom Voice & Text Command Bar ---
        LinearLayout row = new LinearLayout(this);
        row.setOrientation(LinearLayout.HORIZONTAL);
        row.setGravity(Gravity.CENTER_VERTICAL);
        input = new EditText(this);
        input.setHint("Ask RAINA or manage your phone...");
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
        bt.setTextSize(11.5f);
        bt.setTypeface(Typeface.DEFAULT_BOLD);
        bt.setBackground(rounded(bg, BORDER, 9));
        bt.setAllCaps(false);
        bt.setMinWidth(0);
        bt.setMinimumWidth(0);
        bt.setMinHeight(0);
        bt.setMinimumHeight(0);
        bt.setPadding(dp(9), dp(6), dp(9), dp(6));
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

    // --- Floating Mini-Robot Icon Over Phone Apps ---
    void launchFloatingMiniIcon() {
        if (Build.VERSION.SDK_INT >= 23 && !Settings.canDrawOverlays(this)) {
            new AlertDialog.Builder(this, android.R.style.Theme_Material_Dialog_Alert)
                    .setTitle("Enable Small Floating RAINA Icon")
                    .setMessage("Allow 'Display over other apps' once so RAINA can sit as a small draggable mini-icon on your phone screen while you use other apps.")
                    .setPositiveButton("Grant Permission", (d, w) -> {
                        Intent i = new Intent(Settings.ACTION_MANAGE_OVERLAY_PERMISSION, Uri.parse("package:" + getPackageName()));
                        startActivityForResult(i, 88);
                    })
                    .setNegativeButton("Cancel", null)
                    .show();
            return;
        }
        startService(new Intent(this, FloatingRobotService.class));
        Toast.makeText(this, "RAINA Mini Icon active! Tap icon to talk, long-press to close.", Toast.LENGTH_SHORT).show();
        moveTaskToBack(true);
    }

    // --- On-Demand Small PC-Link Icon ("connect to PC at its time") ---
    void openOnDemandPcConnector() {
        LinearLayout box = new LinearLayout(this);
        box.setOrientation(LinearLayout.VERTICAL);
        box.setBackgroundColor(BG);
        box.setPadding(dp(16), dp(12), dp(16), dp(12));

        TextView info = new TextView(this);
        info.setTextColor(TEXT);
        info.setTextSize(12.5f);
        boolean onWifi = WifiPeerDiscovery.isOnWifiOrHotspot(this);
        if (pcSessionWanted && connectedPcUrl != null) {
            info.setText("Connected to PC: " + connectedPcHost + " (" + connectedPcUrl + ")\nShared Wi-Fi active — use quick PC actions below or disconnect anytime.");
        } else if (onWifi) {
            info.setText("Phone Wi-Fi is active (" + WifiPeerDiscovery.getLocalWifiIp() + ").\nTap 'Connect Now on Shared Wi-Fi' whenever you want RAINA to link with your PC.");
        } else {
            info.setText("Wi-Fi is currently off. RAINA only connects to your PC over shared Wi-Fi — your phone runs 100% standalone right now.");
        }
        box.addView(info);

        final EditText ipHint = field("Optional PC Wi-Fi IP hint (auto-discovered via UDP 8767)", prefs.getString("ip", ""), InputType.TYPE_CLASS_TEXT);
        box.addView(ipHint);

        final AlertDialog dlg = new AlertDialog.Builder(this, android.R.style.Theme_Material_Dialog_Alert)
                .setTitle("\uD83D\uDDA5 On-Demand PC Link")
                .setView(box)
                .setNegativeButton("Close", null)
                .create();

        LinearLayout actionRow = new LinearLayout(this);
        actionRow.setOrientation(LinearLayout.HORIZONTAL);
        Button connectBtn = chipBtn(pcSessionWanted && connectedPcUrl != null ? "Reconnect / Sync" : "Connect Now on Shared Wi-Fi", GREEN, Color.BLACK);
        connectBtn.setOnClickListener(v -> {
            String hint = ipHint.getText().toString().trim();
            prefs.edit().putString("ip", hint).apply();
            connectToPcOnDemand(dlg);
        });
        actionRow.addView(connectBtn);

        if (pcSessionWanted || connectedPcUrl != null) {
            Button discBtn = chipBtn("Disconnect PC", Color.parseColor("#3B1D28"), Color.parseColor("#F87171"));
            discBtn.setOnClickListener(v -> {
                pcSessionWanted = false;
                connectedPcUrl = null;
                connectedPcHost = "";
                updatePcIconBadge();
                Toast.makeText(this, "Disconnected from PC — back to Phone-Only mode.", Toast.LENGTH_SHORT).show();
                dlg.dismiss();
            });
            actionRow.addView(discBtn);
        }
        box.addView(actionRow);

        if (pcSessionWanted && connectedPcUrl != null) {
            box.addView(label("PC REMOTE CONTROLS"));
            HorizontalScrollView qScroll = new HorizontalScrollView(this);
            LinearLayout qRow = new LinearLayout(this);
            String[][] quicks = {
                    {"PC Vol+", "volume_up", ""},
                    {"PC Vol-", "volume_down", ""},
                    {"PC Mute", "mute", ""},
                    {"PC Desktop", "desktop", ""},
                    {"PC Screen", "screenshot", ""},
                    {"PC Health", "health", ""},
                    {"PC Sit", "pose", "sit"},
                    {"PC Walk", "pose", "walk"}
            };
            for (final String[] q : quicks) {
                Button qb = chipBtn(q[0], INPUT, GREEN);
                qb.setOnClickListener(v -> sendPcQuickAction(q[1], q[2]));
                qRow.addView(qb);
            }
            qScroll.addView(qRow);
            box.addView(qScroll);
        }

        dlg.show();
    }

    void connectToPcOnDemand(final AlertDialog dlgToClose) {
        if (!WifiPeerDiscovery.isOnWifiOrHotspot(this)) {
            Toast.makeText(this, "Connect phone & PC to the same Wi-Fi or hotspot first.", Toast.LENGTH_LONG).show();
            return;
        }
        statusView.setText("\u25CF Searching shared Wi-Fi for RAINA Desktop...");
        new Thread(() -> {
            String cachedIp = prefs.getString("ip", "");
            int cachedPort = prefs.getInt("port", 8765);
            WifiPeerDiscovery.PeerInfo peer = WifiPeerDiscovery.discoverOnSharedWifi(MainActivity.this, cachedIp, cachedPort);
            ui.post(() -> {
                if (peer != null) {
                    pcSessionWanted = true;
                    connectedPcUrl = peer.baseUrl;
                    connectedPcHost = peer.hostname;
                    String hostOnly = peer.baseUrl.replace("http://", "").split(":")[0];
                    prefs.edit().putString("ip", hostOnly).apply();
                    syncMemoriesWithDesktop(peer.baseUrl);
                    updatePcIconBadge();
                    Toast.makeText(MainActivity.this, "Linked to " + peer.hostname + " on shared Wi-Fi!", Toast.LENGTH_SHORT).show();
                    if (dlgToClose != null && dlgToClose.isShowing()) dlgToClose.dismiss();
                } else {
                    pcSessionWanted = false;
                    connectedPcUrl = null;
                    updatePcIconBadge();
                    Toast.makeText(MainActivity.this, "No RAINA PC found on this Wi-Fi (staying in Standalone Phone Mode).", Toast.LENGTH_LONG).show();
                }
            });
        }).start();
    }

    void updatePcIconBadge() {
        if (pcSessionWanted && connectedPcUrl != null) {
            pcLinkIconBtn.setText("\uD83D\uDDA5\u2713");
            pcLinkIconBtn.setTextColor(Color.BLACK);
            pcLinkIconBtn.setBackground(rounded(GREEN, GREEN, 9));
            statusView.setTextColor(GREEN);
            statusView.setText("\u25CF Linked to PC (" + connectedPcHost + ") \u00B7 Tap \uD83D\uDDA5 to manage/disconnect");
        } else {
            pcLinkIconBtn.setText("\uD83D\uDDA5");
            pcLinkIconBtn.setTextColor(WifiPeerDiscovery.isOnWifiOrHotspot(this) ? CYAN : MUTED);
            pcLinkIconBtn.setBackground(rounded(INPUT, BORDER, 9));
            statusView.setTextColor(CYAN);
            statusView.setText("\u25CF Android System Manager Active (100% Standalone Offline)");
        }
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

        final EditText newMem = field("Add a note or preference to remember locally...", "", InputType.TYPE_CLASS_TEXT);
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
                .setTitle("\uD83E\uDDE0 Local Phone Memory")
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
        String batTxt = "\uD83D\uDD0B Battery: " + (ts.batteryPct >= 0 ? ts.batteryPct + "%" : "OK")
                + (ts.charging ? " \u26A1" : "")
                + (ts.tempCelsius > 0 ? String.format(Locale.US, " \u00B7 %.1f\u00B0C", ts.tempCelsius) : "");
        String ramTxt = String.format(Locale.US, "\uD83E\uDDE0 RAM: %.1f / %.1f GB (%d%%)", ts.ramUsedGb, ts.ramTotalGb, ts.ramPercent);
        String stTxt = String.format(Locale.US, "\uD83D\uDCBE Storage: %.1f GB free (%d%% used)", ts.storageFreeGb, ts.storagePercent);
        batMetric.setText(batTxt);
        ramMetric.setText(ramTxt);
        storageMetric.setText(stTxt);
        if (pcSessionWanted && !WifiPeerDiscovery.isOnWifiOrHotspot(this)) {
            pcSessionWanted = false;
            connectedPcUrl = null;
        }
        updatePcIconBadge();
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

    void interruptNow() {
        if (tts != null) tts.stop();
        setVisualState("interrupted");
        if (pcSessionWanted && connectedPcUrl != null) {
            postJson(connectedPcUrl, "/api/interrupt", "{}", null);
        }
        setReply("Interrupted. Tap my icon anytime to continue.");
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

            chip.setOnClickListener(v -> selectRobotFormat(idx, pcSessionWanted));
            LinearLayout.LayoutParams clp = new LinearLayout.LayoutParams(-2, -2);
            clp.rightMargin = dp(5);
            switcherRow.addView(chip, clp);
        }
        String style = prefs.getString("style", "Natural Conversation");
        activeBotLabel.setText(ROBOT_NAMES[Math.max(0, Math.min(robot.format, ROBOT_NAMES.length - 1))] + " \u00B7 " + style);
    }

    void selectRobotFormat(int fmt, boolean syncPc) {
        robot.format = fmt;
        saveColors();
        refreshSwitcherStrip();
        robot.invalidate();
        if (syncPc && connectedPcUrl != null && fmt >= 0 && fmt < ROBOT_IDS.length) {
            try {
                JSONObject j = new JSONObject().put("action", "format").put("value", ROBOT_IDS[fmt]);
                postJson(connectedPcUrl, "/api/quick", j.toString(), null);
            } catch (Exception ignored) {
            }
        }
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

    interface Cb {
        void done(String body, String err);
    }

    void postJson(String peerBase, String path, String jsonBody, Cb cb) {
        if (peerBase == null) {
            if (cb != null) ui.post(() -> cb.done(null, "Not connected"));
            return;
        }
        new Thread(() -> {
            String out = null, err = null;
            try {
                HttpURLConnection c = (HttpURLConnection) new URL(peerBase + path).openConnection();
                c.setConnectTimeout(2500);
                c.setReadTimeout(22000);
                c.setRequestMethod("POST");
                c.setRequestProperty("Content-Type", "application/json; charset=utf-8");
                c.setDoOutput(true);
                byte[] payload = (jsonBody == null ? "{}" : jsonBody).getBytes(StandardCharsets.UTF_8);
                OutputStream os = c.getOutputStream();
                os.write(payload);
                os.close();
                int code = c.getResponseCode();
                BufferedReader r = new BufferedReader(new InputStreamReader(code >= 400 ? c.getErrorStream() : c.getInputStream()));
                StringBuilder sb = new StringBuilder();
                String ln;
                while ((ln = r.readLine()) != null) sb.append(ln);
                r.close();
                out = sb.toString();
            } catch (Exception e) {
                err = e.getMessage();
            }
            final String fo = out, fe = err;
            if (cb != null) ui.post(() -> cb.done(fo, fe));
        }).start();
    }

    void sendPcQuickAction(String action, String value) {
        if (connectedPcUrl == null) return;
        setVisualState("executing");
        try {
            JSONObject j = new JSONObject().put("action", action).put("value", value);
            postJson(connectedPcUrl, "/api/quick", j.toString(), (body, err) -> {
                setVisualState("idle");
                if (body != null) {
                    try {
                        String det = new JSONObject(body).optString("detail", "Done.");
                        setReply(det);
                        if (prefs.getBoolean("speak", true)) speak(det);
                    } catch (Exception ignored) {
                    }
                }
            });
        } catch (Exception ignored) {
        }
    }

    boolean isPhoneCommand(String low) {
        return low.contains("phone") || low.contains("battery") || low.contains("ram") || low.contains("storage")
                || low.contains("clean cache") || low.contains("alarm") || low.contains("timer")
                || low.startsWith("open ") || low.startsWith("launch ") || low.startsWith("remember ")
                || low.contains("memories") || low.contains("volume") || low.contains("bluetooth") || low.contains("wifi");
    }

    void sendCommand(String text) {
        if (text.isEmpty()) return;
        input.setText("");

        String cfgStyle = prefs.getString("style", "Natural Conversation");
        boolean autoStyle = prefs.getBoolean("auto_style", true);
        final String effStyle = RainaStandaloneBrain.selectAutoStyle(text, cfgStyle, autoStyle);
        String low = text.toLowerCase(Locale.ROOT).trim();

        if (low.equals("connect to pc") || low.equals("connect pc") || low.equals("link pc")) {
            connectToPcOnDemand(null);
            return;
        }
        if (low.equals("disconnect pc") || low.equals("disconnect from pc")) {
            pcSessionWanted = false;
            connectedPcUrl = null;
            updatePcIconBadge();
            setReply("Disconnected from PC — running 100% standalone on your Android phone.");
            return;
        }
        if (low.contains("mini icon") || low.contains("float icon") || low.equals("minimize")) {
            launchFloatingMiniIcon();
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

        // Only route general AI questions to PC IF user explicitly connected to PC via the small icon!
        final String peer = connectedPcUrl;
        if (pcSessionWanted && peer != null && !isPhoneCommand(low)) {
            setVisualState("thinking");
            setReply("Asking linked PC Llama engine...");
            try {
                JSONObject req = new JSONObject().put("text", text).put("style", effStyle);
                postJson(peer, "/api/chat", req.toString(), (body, err) -> {
                    if (err != null || body == null) {
                        pcSessionWanted = false;
                        connectedPcUrl = null;
                        updatePcIconBadge();
                        runStandaloneOnPhone(text, effStyle);
                        return;
                    }
                    try {
                        String rep = new JSONObject(body).optString("reply", "");
                        if (rep.isEmpty()) {
                            runStandaloneOnPhone(text, effStyle);
                        } else {
                            setVisualState("idle");
                            setReply(rep);
                            if (prefs.getBoolean("speak", true)) speak(rep);
                        }
                    } catch (Exception e) {
                        runStandaloneOnPhone(text, effStyle);
                    }
                });
                return;
            } catch (Exception ignored) {
            }
        }

        runStandaloneOnPhone(text, effStyle);
    }

    void runStandaloneOnPhone(String text, String effStyle) {
        setVisualState("thinking");
        new Thread(() -> {
            String rep = brain.processStandalone(text, effStyle, dueMsg -> ui.post(() -> {
                setReply("\u23F0 " + dueMsg);
                if (prefs.getBoolean("speak", true)) speak(dueMsg);
            }));
            ui.post(() -> {
                setVisualState("idle");
                refreshPhoneTelemetry();
                setReply(rep);
                if (prefs.getBoolean("speak", true)) speak(rep);
            });
        }).start();
    }

    void syncMemoriesWithDesktop(String peerUrl) {
        try {
            List<String> localMems = brain.listMemories(25);
            JSONObject payload = new JSONObject().put("memories", new JSONArray(localMems));
            postJson(peerUrl, "/api/sync", payload.toString(), (body, err) -> {
                if (body != null) {
                    try {
                        JSONArray pcMems = new JSONObject(body).optJSONArray("memories");
                        if (pcMems != null) {
                            for (int i = 0; i < pcMems.length(); i++) {
                                brain.saveMemory(pcMems.getString(i));
                            }
                        }
                    } catch (Exception ignored) {
                    }
                }
            });
        } catch (Exception ignored) {
        }
    }

    void setReply(String s) {
        replyView.setText(s);
    }

    void speak(String text) {
        if (!ttsReady || text == null || text.isEmpty()) return;
        String clean = text.replaceAll("```[\\s\\S]*?```", " Here is the code example. ").replace("RAINA", "Rayna");
        float pitch = 1f + prefs.getInt("pitch", 0) * 0.05f;
        float rate = prefs.getInt("speed10", 10) / 10f;
        tts.setPitch(Math.max(0.5f, pitch));
        tts.setSpeechRate(rate);
        Bundle p = new Bundle();
        p.putFloat(TextToSpeech.Engine.KEY_PARAM_VOLUME, prefs.getInt("volume", 95) / 100f);
        setVisualState("speaking");
        tts.speak(clean, TextToSpeech.QUEUE_FLUSH, p, "raina_utt");
    }

    void listen() {
        try {
            if (tts != null && tts.isSpeaking()) {
                tts.stop();
            }
            setVisualState("listening");
            Intent i = new Intent(RecognizerIntent.ACTION_RECOGNIZE_SPEECH);
            i.putExtra(RecognizerIntent.EXTRA_LANGUAGE_MODEL, RecognizerIntent.LANGUAGE_MODEL_FREE_FORM);
            i.putExtra(RecognizerIntent.EXTRA_PREFER_OFFLINE, true);
            i.putExtra(RecognizerIntent.EXTRA_PROMPT, "Speak to RAINA");
            startActivityForResult(i, 77);
        } catch (Exception e) {
            setVisualState("error");
            Toast.makeText(this, "Voice input unavailable on this device - type below.", Toast.LENGTH_LONG).show();
        }
    }

    @Override
    protected void onActivityResult(int req, int res, Intent data) {
        super.onActivityResult(req, res, data);
        setVisualState("idle");
        if (req == 88) {
            if (Build.VERSION.SDK_INT < 23 || Settings.canDrawOverlays(this)) {
                launchFloatingMiniIcon();
            }
            return;
        }
        if (req == 77 && res == RESULT_OK && data != null) {
            ArrayList<String> r = data.getStringArrayListExtra(RecognizerIntent.EXTRA_RESULTS);
            if (r != null && !r.isEmpty()) {
                String heard = r.get(0).replaceAll("(?i)\\b(Reno|Rainer|Rayna|Reina|Ryna)\\b", "RAINA");
                sendCommand(heard);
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

        // 1. Robot Icon Size on Phone + Floating Mini-Icon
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

        // 2. Conversational Response Style (All 8 Modes)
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

        // 3. Robot Format Selector & Color Themes
        box.addView(label("CHOOSE ROBOT (ALL 7 RAINA ROBOTS)"));
        Spinner botSpin = new Spinner(this);
        botSpin.setAdapter(new ArrayAdapter<>(this, android.R.layout.simple_spinner_dropdown_item, ROBOT_NAMES));
        botSpin.setSelection(robot.format);
        botSpin.setOnItemSelectedListener(new AdapterView.OnItemSelectedListener() {
            public void onItemSelected(AdapterView<?> a, View v, int pos, long id) {
                selectRobotFormat(pos, pcSessionWanted);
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

        // 4. Voice Customiser
        box.addView(label("OFFLINE PHONE VOICE"));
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

        new AlertDialog.Builder(this, android.R.style.Theme_Material_Dialog_Alert)
                .setTitle("RAINA Phone System Settings")
                .setView(sv)
                .setPositiveButton("Done", null)
                .show();
    }

    @Override
    protected void onDestroy() {
        active = false;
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
