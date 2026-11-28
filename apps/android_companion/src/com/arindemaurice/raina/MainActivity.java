package com.arindemaurice.raina;

import android.app.Activity;
import android.app.AlertDialog;
import android.content.Intent;
import android.content.SharedPreferences;
import android.graphics.Bitmap;
import android.graphics.Color;
import android.graphics.Typeface;
import android.graphics.drawable.GradientDrawable;
import android.os.Bundle;
import android.os.Handler;
import android.os.Looper;
import android.speech.RecognizerIntent;
import android.speech.tts.TextToSpeech;
import android.speech.tts.UtteranceProgressListener;
import android.text.InputType;
import android.view.Gravity;
import android.view.View;
import android.view.ViewGroup;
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
 * RAINA Standalone Android Assistant + Automatic Shared-Wi-Fi Desktop Companion.
 * Author: Arinde Maurice
 *
 * - Runs 100% standalone offline on Android (teaching, coding, math, persistent local SQLite memories,
 *   timers, phone hardware diagnostics, launching phone apps, 8 response styles, offline speech).
 * - Tap Robot = Speak / Talk immediately (with barge-in & continuous conversation).
 * - Long-Press Robot (or tap Settings) = Open Settings Studio.
 * - ONLY connects to your PC automatically when phone & PC share the same Wi-Fi / hotspot!
 */
public class MainActivity extends Activity {
    static final int BG = Color.parseColor("#060D19");
    static final int CARD = Color.parseColor("#0B1629");
    static final int INPUT = Color.parseColor("#10203A");
    static final int BORDER = Color.parseColor("#1E3A5F");
    static final int CYAN = Color.parseColor("#22D3EE");
    static final int GREEN = Color.parseColor("#34D399");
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
    RobotView robot;
    LinearLayout switcherRow;
    HorizontalScrollView pcRemoteBar;
    TextView replyView, statusView, activeBotLabel;
    EditText input;
    TextToSpeech tts;
    boolean ttsReady = false;
    final Handler ui = new Handler(Looper.getMainLooper());
    volatile boolean polling = true;
    volatile String sharedWifiPeerUrl = null;
    volatile boolean syncedThisSession = false;

    @Override
    protected void onCreate(Bundle b) {
        super.onCreate(b);
        prefs = getSharedPreferences("raina_standalone_v4", MODE_PRIVATE);
        brain = new RainaStandaloneBrain(this);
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
        startSharedWifiWatcher();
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
        root.setPadding(dp(12), dp(26), dp(12), dp(10));

        LinearLayout hdr = new LinearLayout(this);
        hdr.setOrientation(LinearLayout.HORIZONTAL);
        hdr.setGravity(Gravity.CENTER_VERTICAL);

        LinearLayout titles = new LinearLayout(this);
        titles.setOrientation(LinearLayout.VERTICAL);
        TextView title = new TextView(this);
        title.setText("RAINA");
        title.setTextColor(TEXT);
        title.setTypeface(Typeface.DEFAULT_BOLD);
        title.setTextSize(18);
        titles.addView(title);

        TextView sub = new TextView(this);
        sub.setText("Standalone Offline AI \u00B7 Tap Robot = Talk \u00B7 Hold = Settings");
        sub.setTextColor(MUTED);
        sub.setTextSize(11);
        titles.addView(sub);
        hdr.addView(titles, new LinearLayout.LayoutParams(0, -2, 1f));

        Button gear = btn("\u2699 Settings", INPUT, CYAN);
        gear.setOnClickListener(v -> showSettings());
        hdr.addView(gear);
        root.addView(hdr);

        // One-Tap Robot Switcher Strip (All 7 RAINA Robots)
        HorizontalScrollView hsv = new HorizontalScrollView(this);
        hsv.setHorizontalScrollBarEnabled(false);
        LinearLayout.LayoutParams hsvLp = new LinearLayout.LayoutParams(-1, -2);
        hsvLp.topMargin = dp(7);
        switcherRow = new LinearLayout(this);
        switcherRow.setOrientation(LinearLayout.HORIZONTAL);
        hsv.addView(switcherRow);
        root.addView(hsv, hsvLp);

        // Active Robot Stage: Tap = Talk immediately! Long-Press = Settings!
        robot = new RobotView(this);
        robot.setOnClickListener(v -> listen());
        robot.setOnLongClickListener(v -> {
            showSettings();
            return true;
        });
        LinearLayout.LayoutParams rlp = new LinearLayout.LayoutParams(ViewGroup.LayoutParams.MATCH_PARENT, 0, 1f);
        rlp.topMargin = dp(4);
        root.addView(robot, rlp);

        activeBotLabel = new TextView(this);
        activeBotLabel.setGravity(Gravity.CENTER);
        activeBotLabel.setTextColor(CYAN);
        activeBotLabel.setTypeface(Typeface.DEFAULT_BOLD);
        activeBotLabel.setTextSize(12);
        root.addView(activeBotLabel);

        // Shared-Wi-Fi PC Remote Strip: HIDDEN in standalone mode; appears automatically ONLY on shared Wi-Fi!
        pcRemoteBar = new HorizontalScrollView(this);
        pcRemoteBar.setHorizontalScrollBarEnabled(false);
        pcRemoteBar.setVisibility(View.GONE);
        LinearLayout qRow = new LinearLayout(this);
        qRow.setOrientation(LinearLayout.HORIZONTAL);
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
            Button qb = btn(q[0], INPUT, GREEN);
            qb.setTextSize(11);
            qb.setOnClickListener(v -> sendPcQuickAction(q[1], q[2]));
            qRow.addView(qb);
        }
        pcRemoteBar.addView(qRow);
        LinearLayout.LayoutParams qlp = new LinearLayout.LayoutParams(-1, -2);
        qlp.topMargin = dp(4);
        root.addView(pcRemoteBar, qlp);

        statusView = new TextView(this);
        statusView.setTextColor(CYAN);
        statusView.setTextSize(11);
        statusView.setPadding(0, dp(3), 0, 0);
        statusView.setText("\u25CF Standalone Android Mode (100% Offline Ready)");
        root.addView(statusView);

        replyView = new TextView(this);
        replyView.setTextColor(TEXT);
        replyView.setTextSize(13);
        replyView.setBackground(rounded(CARD, BORDER, 10));
        replyView.setPadding(dp(10), dp(8), dp(10), dp(8));
        replyView.setMinLines(2);
        replyView.setText("Hi, I'm RAINA! Tap me to speak—ask questions, learn step by step, calculate, open phone apps, set timers, or save memories offline. When we share Wi-Fi with your PC, I'll link automatically!");
        LinearLayout.LayoutParams rl = new LinearLayout.LayoutParams(-1, -2);
        rl.topMargin = dp(4);
        root.addView(replyView, rl);

        LinearLayout row = new LinearLayout(this);
        row.setOrientation(LinearLayout.HORIZONTAL);
        row.setGravity(Gravity.CENTER_VERTICAL);
        input = new EditText(this);
        input.setHint("Ask RAINA anything (standalone offline)...");
        input.setHintTextColor(MUTED);
        input.setTextColor(TEXT);
        input.setBackground(rounded(INPUT, BORDER, 8));
        input.setSingleLine(true);
        input.setPadding(dp(10), dp(8), dp(10), dp(8));
        row.addView(input, new LinearLayout.LayoutParams(0, -2, 1f));

        Button send = btn("Send", CYAN, Color.BLACK);
        send.setOnClickListener(v -> sendCommand(input.getText().toString().trim()));
        row.addView(send);

        Button mic = btn("Talk", INPUT, GREEN);
        mic.setOnClickListener(v -> listen());
        row.addView(mic);

        Button stop = btn("Stop", Color.parseColor("#3B1D28"), Color.parseColor("#F87171"));
        stop.setOnClickListener(v -> interruptNow());
        row.addView(stop);

        LinearLayout.LayoutParams rp = new LinearLayout.LayoutParams(-1, -2);
        rp.topMargin = dp(6);
        root.addView(row, rp);
        setContentView(root);
    }

    void interruptNow() {
        if (tts != null) tts.stop();
        setVisualState("interrupted");
        if (sharedWifiPeerUrl != null) {
            postJson(sharedWifiPeerUrl, "/api/interrupt", "{}", null);
        }
        setReply("Interrupted. Tap me anytime to continue.");
    }

    void refreshSwitcherStrip() {
        switcherRow.removeAllViews();
        for (int i = 0; i < ROBOT_NAMES.length; i++) {
            final int idx = i;
            boolean sel = (robot.format == idx);
            LinearLayout chip = new LinearLayout(this);
            chip.setOrientation(LinearLayout.HORIZONTAL);
            chip.setGravity(Gravity.CENTER_VERTICAL);
            chip.setPadding(dp(8), dp(5), dp(10), dp(5));
            chip.setBackground(rounded(sel ? CYAN : CARD, sel ? CYAN : BORDER, 16));

            Bitmap thumb = robot.getThumbnail(idx, dp(26));
            if (thumb != null) {
                ImageView iv = new ImageView(this);
                iv.setImageBitmap(thumb);
                LinearLayout.LayoutParams ilp = new LinearLayout.LayoutParams(dp(24), dp(24));
                ilp.rightMargin = dp(5);
                chip.addView(iv, ilp);
            }

            TextView tv = new TextView(this);
            tv.setText(ROBOT_NAMES[idx]);
            tv.setTextSize(11);
            tv.setTypeface(Typeface.DEFAULT_BOLD);
            tv.setTextColor(sel ? Color.parseColor("#04101F") : TEXT);
            chip.addView(tv);

            chip.setOnClickListener(v -> selectRobotFormat(idx, true));
            LinearLayout.LayoutParams clp = new LinearLayout.LayoutParams(-2, -2);
            clp.rightMargin = dp(6);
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
        if (syncPc && sharedWifiPeerUrl != null && fmt >= 0 && fmt < ROBOT_IDS.length) {
            try {
                JSONObject j = new JSONObject().put("action", "format").put("value", ROBOT_IDS[fmt]);
                postJson(sharedWifiPeerUrl, "/api/quick", j.toString(), null);
            } catch (Exception ignored) {
            }
        }
    }

    Button btn(String t, int bg, int fg) {
        Button bt = new Button(this);
        bt.setText(t);
        bt.setTextColor(fg);
        bt.setBackground(rounded(bg, BORDER, 8));
        bt.setAllCaps(false);
        bt.setMinWidth(0);
        bt.setMinimumWidth(0);
        bt.setPadding(dp(9), dp(5), dp(9), dp(5));
        LinearLayout.LayoutParams lp = new LinearLayout.LayoutParams(-2, -2);
        lp.leftMargin = dp(4);
        bt.setLayoutParams(lp);
        return bt;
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
            if (cb != null) ui.post(() -> cb.done(null, "Not on shared Wi-Fi"));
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
        if (sharedWifiPeerUrl == null) return;
        setVisualState("executing");
        try {
            JSONObject j = new JSONObject().put("action", action).put("value", value);
            postJson(sharedWifiPeerUrl, "/api/quick", j.toString(), (body, err) -> {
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

    /** Phone-local commands ALWAYS run directly on the phone even when sharing Wi-Fi! */
    boolean isPhoneSpecificCommand(String low) {
        return low.contains("phone") || low.contains("alarm")
                || (low.startsWith("open ") && (low.contains("camera") || low.contains("whatsapp") || low.contains("clock")))
                || low.startsWith("remember ") || low.contains("memories");
    }

    void sendCommand(String text) {
        if (text.isEmpty()) return;
        input.setText("");

        String cfgStyle = prefs.getString("style", "Natural Conversation");
        boolean autoStyle = prefs.getBoolean("auto_style", true);
        final String effStyle = RainaStandaloneBrain.selectAutoStyle(text, cfgStyle, autoStyle);
        String low = text.toLowerCase(Locale.ROOT).trim();

        // Voice style switching on phone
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

        // If sharing Wi-Fi with PC AND not a phone-specific action, leverage PC's warm Llama engine with instant standalone fallback!
        final String peer = sharedWifiPeerUrl;
        if (peer != null && prefs.getBoolean("wifi_sync", true) && !isPhoneSpecificCommand(low)) {
            setVisualState("thinking");
            setReply("Thinking...");
            try {
                JSONObject req = new JSONObject().put("text", text).put("style", effStyle);
                postJson(peer, "/api/chat", req.toString(), (body, err) -> {
                    if (err != null || body == null) {
                        sharedWifiPeerUrl = null;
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
                setReply(rep);
                if (prefs.getBoolean("speak", true)) speak(rep);
            });
        }).start();
    }

    /**
     * Automatic Shared-Wi-Fi Watcher:
     * - When NOT on Wi-Fi (cellular / offline): stays 100% silent in Standalone Android Mode!
     * - When on Wi-Fi: checks if RAINA Desktop is on the SAME Wi-Fi; links & syncs memories automatically!
     */
    void startSharedWifiWatcher() {
        new Thread(() -> {
            while (polling) {
                try {
                    if (!prefs.getBoolean("wifi_sync", true) || !WifiPeerDiscovery.isOnWifiOrHotspot(MainActivity.this)) {
                        sharedWifiPeerUrl = null;
                        syncedThisSession = false;
                        ui.post(() -> {
                            pcRemoteBar.setVisibility(View.GONE);
                            statusView.setTextColor(CYAN);
                            statusView.setText("\u25CF Standalone Android Mode (100% Offline Ready)");
                        });
                    } else {
                        String cachedIp = prefs.getString("ip", "");
                        int cachedPort = prefs.getInt("port", 8765);
                        WifiPeerDiscovery.PeerInfo peer = WifiPeerDiscovery.discoverOnSharedWifi(MainActivity.this, cachedIp, cachedPort);
                        if (peer != null) {
                            sharedWifiPeerUrl = peer.baseUrl;
                            // Remember discovered LAN IP for instant reconnect next time on same Wi-Fi
                            String hostOnly = peer.baseUrl.replace("http://", "").split(":")[0];
                            prefs.edit().putString("ip", hostOnly).apply();

                            if (!syncedThisSession) {
                                syncedThisSession = true;
                                syncMemoriesWithDesktop(peer.baseUrl);
                            }
                            final WifiPeerDiscovery.PeerInfo fp = peer;
                            ui.post(() -> {
                                pcRemoteBar.setVisibility(View.VISIBLE);
                                statusView.setTextColor(GREEN);
                                statusView.setText("\u25CF Shared Wi-Fi Linked: " + fp.hostname + " \u00B7 " + fp.model);
                            });
                        } else {
                            sharedWifiPeerUrl = null;
                            syncedThisSession = false;
                            ui.post(() -> {
                                pcRemoteBar.setVisibility(View.GONE);
                                statusView.setTextColor(CYAN);
                                statusView.setText("\u25CF Standalone Android Mode (Wi-Fi active, PC not on this Wi-Fi)");
                            });
                        }
                    }
                    Thread.sleep(5000);
                } catch (Exception ignored) {
                }
            }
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
        t.setTextSize(12);
        t.setPadding(0, dp(12), 0, dp(4));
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

        // 1. Conversational Response Style (All 8 Modes + Auto-Select)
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

        // 2. Shared-Wi-Fi Auto-Discovery & Optional Manual Override
        box.addView(label("SHARED WI-FI PC SYNC (AUTO-CONNECTS ONLY ON SHARED WI-FI)"));
        CheckBox wifiSyncChk = new CheckBox(this);
        wifiSyncChk.setText("Auto-discover & sync with RAINA Desktop when sharing Wi-Fi");
        wifiSyncChk.setTextColor(TEXT);
        wifiSyncChk.setChecked(prefs.getBoolean("wifi_sync", true));
        wifiSyncChk.setOnCheckedChangeListener((b, on) -> prefs.edit().putBoolean("wifi_sync", on).apply());
        box.addView(wifiSyncChk);

        EditText ip = field("Optional PC LAN IP override (auto-discovered on Wi-Fi)", prefs.getString("ip", ""), InputType.TYPE_CLASS_TEXT);
        box.addView(ip);
        Button saveIp = btn("Save Optional LAN Hint", INPUT, CYAN);
        saveIp.setOnClickListener(v -> {
            prefs.edit().putString("ip", ip.getText().toString().trim()).apply();
            Toast.makeText(this, "Saved! RAINA will auto-link whenever on the same Wi-Fi.", Toast.LENGTH_SHORT).show();
        });
        box.addView(saveIp);

        // 3. Robot Format Selector
        box.addView(label("CHOOSE ROBOT (ALL 7 RAINA 3D & VECTOR ROBOTS)"));
        Spinner botSpin = new Spinner(this);
        botSpin.setAdapter(new ArrayAdapter<>(this, android.R.layout.simple_spinner_dropdown_item, ROBOT_NAMES));
        botSpin.setSelection(robot.format);
        botSpin.setOnItemSelectedListener(new AdapterView.OnItemSelectedListener() {
            public void onItemSelected(AdapterView<?> a, View v, int pos, long id) {
                selectRobotFormat(pos, true);
            }
            public void onNothingSelected(AdapterView<?> a) {}
        });
        box.addView(botSpin);

        CheckBox walkChk = new CheckBox(this);
        walkChk.setText("Animate walking stride");
        walkChk.setTextColor(TEXT);
        walkChk.setChecked(robot.walking);
        walkChk.setOnCheckedChangeListener((b, on) -> {
            robot.walking = on;
            saveColors();
        });
        box.addView(walkChk);

        // 4. RAINA 8 Color Themes + Custom Mixer
        box.addView(label("RAINA COLOR THEMES"));
        LinearLayout pr1 = new LinearLayout(this), pr2 = new LinearLayout(this);
        for (int i = 0; i < PRESETS.length; i++) {
            final String[] ps = PRESETS[i];
            Button bt = btn(ps[0], INPUT, Color.parseColor(ps[3]));
            bt.setTextSize(11);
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

        // 5. Voice Customiser
        box.addView(label("OFFLINE PHONE VOICE CUSTOMISER"));
        CheckBox sp = new CheckBox(this);
        sp.setText("Speak RAINA replies aloud");
        sp.setTextColor(TEXT);
        sp.setChecked(prefs.getBoolean("speak", true));
        sp.setOnCheckedChangeListener((b, on) -> prefs.edit().putBoolean("speak", on).apply());
        box.addView(sp);

        TextView pl = new TextView(this), sl = new TextView(this), vl = new TextView(this);
        for (TextView t : new TextView[]{pl, sl, vl}) t.setTextColor(MUTED);
        pl.setText("Pitch: " + prefs.getInt("pitch", 0));
        sl.setText("Speed: " + (prefs.getInt("speed10", 10) / 10f) + "x");
        vl.setText("Volume: " + prefs.getInt("volume", 95) + "%");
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
        box.addView(vl);
        box.addView(seek(100, prefs.getInt("volume", 95), new Chg() {
            public void onProgressChanged(SeekBar s, int p, boolean u) {
                prefs.edit().putInt("volume", p).apply();
                vl.setText("Volume: " + p + "%");
            }
        }));
        Button prev = btn("Preview Voice", GREEN, Color.BLACK);
        prev.setOnClickListener(v -> speak("Hi, I'm RAINA, running standalone offline right on your phone!"));
        box.addView(prev);

        // 6. Local Phone Memory Manager
        box.addView(label("LOCAL PHONE MEMORY (" + brain.listMemories(50).size() + " SAVED)"));
        Button clrMem = btn("Clear Phone Memories & History", Color.parseColor("#3B1D28"), Color.parseColor("#F87171"));
        clrMem.setOnClickListener(v -> {
            brain.clearMemories();
            brain.clearHistory();
            Toast.makeText(this, "Cleared local phone memories and chat history.", Toast.LENGTH_SHORT).show();
        });
        box.addView(clrMem);

        new AlertDialog.Builder(this, android.R.style.Theme_Material_Dialog_Alert)
                .setTitle("RAINA Standalone Settings")
                .setView(sv)
                .setPositiveButton("Done", null)
                .show();
    }

    @Override
    protected void onDestroy() {
        polling = false;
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
