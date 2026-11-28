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

import org.json.JSONObject;

import java.io.BufferedReader;
import java.io.InputStreamReader;
import java.io.OutputStream;
import java.net.HttpURLConnection;
import java.net.URL;
import java.nio.charset.StandardCharsets;
import java.util.ArrayList;
import java.util.Locale;

/**
 * RAINA Mobile Companion - Author: Arinde Maurice.
 * Features RAINA Classic + All 3 Canonical RAINA 3D Robots + 3 Custom Vector
 * Skins,
 * instant visual robot switcher bar, PC Quick Remote (Vol+, Vol-, Mute,
 * Desktop, Screen, Health, Sit, Walk),
 * tap-on-robot Settings, 8 Color Themes + 16.7M custom color mixer, offline
 * TTS, and zero-PIN LAN PC bridge.
 */
public class MainActivity extends Activity {
    static final int BG = Color.parseColor("#060D19");
    static final int CARD = Color.parseColor("#0B1629");
    static final int INPUT = Color.parseColor("#10203A");
    static final int BORDER = Color.parseColor("#1E3A5F");
    static final int CYAN = Color.parseColor("#22D3EE");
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
            { "Original", "#F6F9FF", "#1A2352", "#4DF7FF", "#7B61FF" },
            { "Cyan", "#E6EDF5", "#1A2352", "#00E5FF", "#00D9F5" },
            { "Blue", "#E6EDF5", "#1E3A8A", "#2979FF", "#3B82F6" },
            { "Green", "#1E2623", "#344E41", "#00E676", "#10B981" },
            { "Gold", "#F5E6C8", "#1F242D", "#FFAB00", "#FB8500" },
            { "Red", "#F8FAFC", "#D90429", "#FF1744", "#EF233C" },
            { "Violet", "#241B35", "#3C2A5C", "#D500F9", "#9D4EDD" },
            { "Pink", "#FFF0F5", "#590D22", "#FF4081", "#FF758F" },
    };

    SharedPreferences prefs;
    RobotView robot;
    LinearLayout switcherRow;
    TextView replyView, statusView, activeBotLabel;
    EditText input;
    TextToSpeech tts;
    boolean ttsReady = false;
    final Handler ui = new Handler(Looper.getMainLooper());
    String lastReply = "";
    volatile boolean polling = true;

    @Override
    protected void onCreate(Bundle b) {
        super.onCreate(b);
        prefs = getSharedPreferences("raina_v3", MODE_PRIVATE);
        tts = new TextToSpeech(this, st -> {
            if (st == TextToSpeech.SUCCESS) {
                tts.setLanguage(Locale.getDefault());
                ttsReady = true;
            }
        });
        buildUi();
        loadAppearance();
        refreshSwitcherStrip();
        startPolling();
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
        title.setText("RAINA \u00B7 Robot Companion");
        title.setTextColor(TEXT);
        title.setTypeface(Typeface.DEFAULT_BOLD);
        title.setTextSize(17);
        titles.addView(title);

        TextView sub = new TextView(this);
        sub.setText("Author: Arinde Maurice \u00B7 100% Local AI & PC Remote");
        sub.setTextColor(MUTED);
        sub.setTextSize(11);
        titles.addView(sub);
        hdr.addView(titles, new LinearLayout.LayoutParams(0, -2, 1f));

        Button gear = btn("\u2699 Settings", INPUT, CYAN);
        gear.setOnClickListener(v -> showSettings());
        hdr.addView(gear);
        root.addView(hdr);

        // Visible One-Tap Robot Switcher Strip (Original RYNA + All 3 RAINA Images +
        // Vector Skins)
        HorizontalScrollView hsv = new HorizontalScrollView(this);
        hsv.setHorizontalScrollBarEnabled(false);
        LinearLayout.LayoutParams hsvLp = new LinearLayout.LayoutParams(-1, -2);
        hsvLp.topMargin = dp(7);
        switcherRow = new LinearLayout(this);
        switcherRow.setOrientation(LinearLayout.HORIZONTAL);
        hsv.addView(switcherRow);
        root.addView(hsv, hsvLp);

        // Active Robot Stage
        robot = new RobotView(this);
        robot.setOnClickListener(v -> showSettings());
        LinearLayout.LayoutParams rlp = new LinearLayout.LayoutParams(ViewGroup.LayoutParams.MATCH_PARENT, 0, 1f);
        rlp.topMargin = dp(4);
        root.addView(robot, rlp);

        activeBotLabel = new TextView(this);
        activeBotLabel.setGravity(Gravity.CENTER);
        activeBotLabel.setTextColor(CYAN);
        activeBotLabel.setTypeface(Typeface.DEFAULT_BOLD);
        activeBotLabel.setTextSize(12);
        root.addView(activeBotLabel);

        // PC Quick Remote Strip (exact RYNA Mobile quick actions!)
        HorizontalScrollView qScroll = new HorizontalScrollView(this);
        qScroll.setHorizontalScrollBarEnabled(false);
        LinearLayout qRow = new LinearLayout(this);
        qRow.setOrientation(LinearLayout.HORIZONTAL);
        String[][] quicks = {
                { "Vol +", "volume_up", "" },
                { "Vol -", "volume_down", "" },
                { "Mute", "mute", "" },
                { "Desktop", "desktop", "" },
                { "Screen", "screenshot", "" },
                { "Health", "health", "" },
                { "Sit", "pose", "sit" },
                { "Walk", "pose", "walk" }
        };
        for (final String[] q : quicks) {
            Button qb = btn(q[0], INPUT, CYAN);
            qb.setTextSize(11);
            qb.setOnClickListener(v -> sendQuickAction(q[1], q[2]));
            qRow.addView(qb);
        }
        qScroll.addView(qRow);
        LinearLayout.LayoutParams qlp = new LinearLayout.LayoutParams(-1, -2);
        qlp.topMargin = dp(4);
        root.addView(qScroll, qlp);

        statusView = new TextView(this);
        statusView.setTextColor(MUTED);
        statusView.setTextSize(11);
        statusView.setPadding(0, dp(3), 0, 0);
        statusView.setText("Standalone Robot Ready \u00B7 Tap \u2699 Settings to enter your PC Wi-Fi IP.");
        root.addView(statusView);

        replyView = new TextView(this);
        replyView.setTextColor(TEXT);
        replyView.setTextSize(13);
        replyView.setBackground(rounded(CARD, BORDER, 10));
        replyView.setPadding(dp(10), dp(8), dp(10), dp(8));
        replyView.setMinLines(2);
        replyView.setText(
                "Hi, I'm RAINA! Switch between all 7 RAINA robots above, or tap me to customise colors, voice & PC Wi-Fi link.");
        LinearLayout.LayoutParams rl = new LinearLayout.LayoutParams(-1, -2);
        rl.topMargin = dp(4);
        root.addView(replyView, rl);

        LinearLayout row = new LinearLayout(this);
        row.setOrientation(LinearLayout.HORIZONTAL);
        row.setGravity(Gravity.CENTER_VERTICAL);
        input = new EditText(this);
        input.setHint("Ask RAINA or control PC...");
        input.setHintTextColor(MUTED);
        input.setTextColor(TEXT);
        input.setBackground(rounded(INPUT, BORDER, 8));
        input.setSingleLine(true);
        input.setPadding(dp(10), dp(8), dp(10), dp(8));
        row.addView(input, new LinearLayout.LayoutParams(0, -2, 1f));

        Button send = btn("Send", CYAN, Color.BLACK);
        send.setOnClickListener(v -> sendCommand(input.getText().toString().trim()));
        row.addView(send);

        Button mic = btn("Talk", INPUT, Color.parseColor("#34D399"));
        mic.setOnClickListener(v -> listen());
        row.addView(mic);

        Button stop = btn("Stop", Color.parseColor("#3B1D28"), Color.parseColor("#F87171"));
        stop.setOnClickListener(v -> {
            if (tts != null)
                tts.stop();
            robot.talking = false;
            robot.thinking = false;
            postJson("/api/interrupt", "{}", null);
            setReply("Stopped.");
        });
        row.addView(stop);

        LinearLayout.LayoutParams rp = new LinearLayout.LayoutParams(-1, -2);
        rp.topMargin = dp(6);
        root.addView(row, rp);
        setContentView(root);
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
        activeBotLabel
                .setText("Active Robot: " + ROBOT_NAMES[Math.max(0, Math.min(robot.format, ROBOT_NAMES.length - 1))]);
    }

    void selectRobotFormat(int fmt, boolean syncPc) {
        robot.format = fmt;
        saveColors();
        refreshSwitcherStrip();
        robot.invalidate();
        if (syncPc && base() != null && fmt >= 0 && fmt < ROBOT_IDS.length) {
            try {
                JSONObject j = new JSONObject();
                j.put("action", "format");
                j.put("value", ROBOT_IDS[fmt]);
                postJson("/api/quick", j.toString(), null);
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

    String base() {
        String ip = prefs.getString("ip", "").trim();
        if (ip.isEmpty())
            return null;
        if (ip.startsWith("http://") || ip.startsWith("https://")) {
            return ip.endsWith("/") ? ip.substring(0, ip.length() - 1) : ip;
        }
        return "http://" + ip + ":" + prefs.getInt("port", 8765);
    }

    interface Cb {
        void done(String body, String err);
    }

    void getJson(String path, Cb cb) {
        final String b = base();
        if (b == null) {
            if (cb != null)
                ui.post(() -> cb.done(null, "No PC IP configured"));
            return;
        }
        new Thread(() -> {
            String out = null, err = null;
            try {
                HttpURLConnection c = (HttpURLConnection) new URL(b + path).openConnection();
                c.setConnectTimeout(3000);
                c.setReadTimeout(5000);
                c.setRequestMethod("GET");
                int code = c.getResponseCode();
                BufferedReader r = new BufferedReader(
                        new InputStreamReader(code >= 400 ? c.getErrorStream() : c.getInputStream()));
                StringBuilder sb = new StringBuilder();
                String ln;
                while ((ln = r.readLine()) != null)
                    sb.append(ln);
                out = sb.toString();
            } catch (Exception e) {
                err = "Cannot reach PC (" + e.getClass().getSimpleName() + ")";
            }
            final String fo = out, fe = err;
            if (cb != null)
                ui.post(() -> cb.done(fo, fe));
        }).start();
    }

    void postJson(String path, String jsonBody, Cb cb) {
        final String b = base();
        if (b == null) {
            if (cb != null)
                ui.post(() -> cb.done(null, "No PC IP configured"));
            return;
        }
        new Thread(() -> {
            String out = null, err = null;
            try {
                HttpURLConnection c = (HttpURLConnection) new URL(b + path).openConnection();
                c.setConnectTimeout(3500);
                c.setReadTimeout(25000);
                c.setRequestMethod("POST");
                c.setRequestProperty("Content-Type", "application/json; charset=utf-8");
                c.setDoOutput(true);
                byte[] payload = (jsonBody == null ? "{}" : jsonBody).getBytes(StandardCharsets.UTF_8);
                OutputStream os = c.getOutputStream();
                os.write(payload);
                os.close();
                int code = c.getResponseCode();
                BufferedReader r = new BufferedReader(
                        new InputStreamReader(code >= 400 ? c.getErrorStream() : c.getInputStream()));
                StringBuilder sb = new StringBuilder();
                String ln;
                while ((ln = r.readLine()) != null)
                    sb.append(ln);
                out = sb.toString();
            } catch (Exception e) {
                err = "Cannot reach PC (" + e.getClass().getSimpleName() + ")";
            }
            final String fo = out, fe = err;
            if (cb != null)
                ui.post(() -> cb.done(fo, fe));
        }).start();
    }

    void sendQuickAction(String action, String value) {
        if (base() == null) {
            if ("pose".equals(action)) {
                robot.walking = "walk".equals(value);
                saveColors();
                setReply("Local pose set to " + value + ". Link PC IP in Settings to control your computer!");
            } else {
                setReply("Enter your PC Wi-Fi IP in \u2699 Settings to run '" + action + "' on Windows!");
            }
            return;
        }
        try {
            JSONObject j = new JSONObject();
            j.put("action", action);
            j.put("value", value);
            postJson("/api/quick", j.toString(), (body, err) -> {
                if (err != null) {
                    setReply(err);
                } else if (body != null) {
                    try {
                        String det = new JSONObject(body).optString("detail", "Done.");
                        setReply(det);
                        if (prefs.getBoolean("speak", true))
                            speak(det);
                    } catch (Exception ignored) {
                    }
                }
            });
        } catch (Exception ignored) {
        }
    }

    void sendCommand(String text) {
        if (text.isEmpty())
            return;
        input.setText("");
        if (base() == null) {
            String localMsg = handleLocalStandaloneCommand(text);
            setReply(localMsg);
            if (prefs.getBoolean("speak", true))
                speak(localMsg);
            return;
        }
        robot.thinking = true;
        setReply("Thinking on PC RAINA: " + text);
        try {
            JSONObject req = new JSONObject();
            req.put("text", text);
            postJson("/api/chat", req.toString(), (body, err) -> {
                robot.thinking = false;
                if (err != null) {
                    setReply(err);
                } else if (body != null) {
                    try {
                        String rep = new JSONObject(body).optString("reply", "Done.");
                        lastReply = rep;
                        setReply(rep);
                        if (prefs.getBoolean("speak", true))
                            speak(rep);
                    } catch (Exception e) {
                        setReply(body);
                    }
                }
            });
        } catch (Exception ignored) {
        }
    }

    String handleLocalStandaloneCommand(String text) {
        String low = text.toLowerCase(Locale.ROOT);
        if (low.contains("classic")) {
            selectRobotFormat(0, false);
            return "Switched to RAINA Classic! Tap Settings to enter your PC Wi-Fi IP.";
        }
        if (low.contains("hover") || low.contains("pod")) {
            selectRobotFormat(1, false);
            return "Switched to RAINA Hover-Pod!";
        }
        if (low.contains("bipedal")) {
            selectRobotFormat(2, false);
            return "Switched to RAINA Bipedal Companion!";
        }
        if (low.contains("analyst")) {
            selectRobotFormat(3, false);
            return "Switched to RAINA Cyber-Analyst!";
        }
        return "I'm RAINA (" + ROBOT_NAMES[robot.format]
                + "). To control your Windows PC or chat with my local Llama engine, tap \u2699 Settings and enter your PC IP.";
    }

    void startPolling() {
        ui.postDelayed(new Runnable() {
            @Override
            public void run() {
                if (!polling)
                    return;
                if (base() != null) {
                    getJson("/api/status", (body, err) -> {
                        if (err != null) {
                            statusView.setText("Offline from PC: " + err);
                        } else if (body != null) {
                            try {
                                JSONObject j = new JSONObject(body);
                                JSONObject t = j.optJSONObject("telemetry");
                                String ram = t != null
                                        ? (" \u00B7 RAM " + t.optString("ram_used_gb") + "/"
                                                + t.optString("ram_total_gb") + " GB")
                                        : "";
                                statusView.setText("Connected to PC \u00B7 "
                                        + j.optString("pose", "ready").toUpperCase(Locale.ROOT) + ram);
                                String r = j.optString("last_reply", "");
                                if (!r.isEmpty() && !r.equals(lastReply) && !robot.thinking) {
                                    lastReply = r;
                                    setReply(r);
                                }
                            } catch (Exception ignored) {
                            }
                        }
                    });
                }
                ui.postDelayed(this, 3000);
            }
        }, 1200);
    }

    void setReply(String s) {
        replyView.setText(s);
    }

    void speak(String text) {
        if (!ttsReady)
            return;
        float pitch = 1f + prefs.getInt("pitch", 0) * 0.05f;
        float rate = prefs.getInt("speed10", 10) / 10f;
        tts.setPitch(Math.max(0.5f, pitch));
        tts.setSpeechRate(rate);
        Bundle p = new Bundle();
        p.putFloat(TextToSpeech.Engine.KEY_PARAM_VOLUME, prefs.getInt("volume", 95) / 100f);
        robot.talking = true;
        tts.speak(text, TextToSpeech.QUEUE_FLUSH, p, "raina");
        ui.postDelayed(() -> robot.talking = false,
                (long) Math.min(15000f, 600f + text.length() * 65f / Math.max(1f, rate)));
    }

    void listen() {
        try {
            if (tts != null)
                tts.stop();
            Intent i = new Intent(RecognizerIntent.ACTION_RECOGNIZE_SPEECH);
            i.putExtra(RecognizerIntent.EXTRA_LANGUAGE_MODEL, RecognizerIntent.LANGUAGE_MODEL_FREE_FORM);
            i.putExtra(RecognizerIntent.EXTRA_PREFER_OFFLINE, true);
            i.putExtra(RecognizerIntent.EXTRA_PROMPT, "Speak to RAINA");
            startActivityForResult(i, 77);
        } catch (Exception e) {
            Toast.makeText(this, "Speech input unavailable on this device - type below.", Toast.LENGTH_LONG).show();
        }
    }

    @Override
    protected void onActivityResult(int req, int res, Intent data) {
        super.onActivityResult(req, res, data);
        if (req == 77 && res == RESULT_OK && data != null) {
            ArrayList<String> r = data.getStringArrayListExtra(RecognizerIntent.EXTRA_RESULTS);
            if (r != null && !r.isEmpty())
                sendCommand(r.get(0));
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
        public void onStartTrackingTouch(SeekBar s) {
        }

        public void onStopTrackingTouch(SeekBar s) {
        }
    }

    void showSettings() {
        ScrollView sv = new ScrollView(this);
        sv.setBackgroundColor(BG);
        LinearLayout box = new LinearLayout(this);
        box.setOrientation(LinearLayout.VERTICAL);
        box.setPadding(dp(16), dp(12), dp(16), dp(16));
        sv.addView(box);

        // 1. PC Wi-Fi Link (Zero PIN needed on LAN!)
        box.addView(label("LINK TO RAINA ON YOUR PC (SAME WI-FI / HOTSPOT)"));
        EditText ip = field("PC IP (e.g. 192.168.1.20)", prefs.getString("ip", ""), InputType.TYPE_CLASS_TEXT);
        EditText port = field("Port (default 8765)", String.valueOf(prefs.getInt("port", 8765)),
                InputType.TYPE_CLASS_NUMBER);
        box.addView(ip);
        box.addView(port);
        Button test = btn("Save & Connect to PC", CYAN, Color.BLACK);
        test.setOnClickListener(v -> {
            prefs.edit()
                    .putString("ip", ip.getText().toString().trim())
                    .putInt("port", parseInt(port.getText().toString(), 8765))
                    .apply();
            getJson("/api/status", (body, err) -> Toast
                    .makeText(this, err != null ? "Failed: " + err : "Connected to RAINA on PC!", Toast.LENGTH_LONG)
                    .show());
        });
        box.addView(test);

        // 2. Robot Format Selector
        box.addView(label("CHOOSE ROBOT (ALL 7 RAINA 3D & VECTOR ROBOTS)"));
        Spinner botSpin = new Spinner(this);
        botSpin.setAdapter(new ArrayAdapter<>(this, android.R.layout.simple_spinner_dropdown_item, ROBOT_NAMES));
        botSpin.setSelection(robot.format);
        botSpin.setOnItemSelectedListener(new AdapterView.OnItemSelectedListener() {
            public void onItemSelected(AdapterView<?> a, View v, int pos, long id) {
                selectRobotFormat(pos, true);
            }

            public void onNothingSelected(AdapterView<?> a) {
            }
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

        // 3. RAINA 8 Color Themes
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
                if (base() != null) {
                    try {
                        JSONObject j = new JSONObject();
                        j.put("action", "color");
                        j.put("color", ps[0].equals("Original") ? "original" : ps[3]);
                        j.put("hue", 0);
                        postJson("/api/quick", j.toString(), null);
                    } catch (Exception ignored) {
                    }
                }
            });
            (i < 4 ? pr1 : pr2).addView(bt);
        }
        box.addView(pr1);
        box.addView(pr2);

        // 4. 16.7M Custom Color Sliders
        box.addView(label("CUSTOM COLOR MIXER (16.7M COLORS)"));
        Spinner zone = new Spinner(this);
        zone.setAdapter(new ArrayAdapter<>(this, android.R.layout.simple_spinner_dropdown_item,
                new String[] { "Eye / Glow Hue (All Robots)", "Shell (Vector Robots)", "Trim (Vector Robots)",
                        "Core Aura" }));
        box.addView(zone);
        final SeekBar[] sb = new SeekBar[3];
        final EditText hexField = field("#RRGGBB", "", InputType.TYPE_CLASS_TEXT);
        final boolean[] busy = { false };
        final Runnable[] apply = new Runnable[1];
        apply[0] = () -> {
            if (busy[0])
                return;
            int c = Color.rgb(sb[0].getProgress(), sb[1].getProgress(), sb[2].getProgress());
            switch (zone.getSelectedItemPosition()) {
                case 0:
                    robot.eyes = c;
                    break;
                case 1:
                    robot.shell = c;
                    break;
                case 2:
                    robot.trim = c;
                    break;
                default:
                    robot.core = c;
            }
            busy[0] = true;
            hexField.setText(hex(c));
            busy[0] = false;
            saveColors();
            robot.invalidate();
        };
        String[] ch = { "Red", "Green", "Blue" };
        for (int i = 0; i < 3; i++) {
            TextView l = new TextView(this);
            l.setText(ch[i]);
            l.setTextColor(MUTED);
            box.addView(l);
            sb[i] = seek(255, 0, new Chg() {
                public void onProgressChanged(SeekBar s, int p, boolean user) {
                    if (user)
                        apply[0].run();
                }
            });
            box.addView(sb[i]);
        }
        box.addView(hexField);
        zone.setOnItemSelectedListener(new AdapterView.OnItemSelectedListener() {
            public void onItemSelected(AdapterView<?> a, View v, int pos, long id) {
                int c = pos == 0 ? robot.eyes : pos == 1 ? robot.shell : pos == 2 ? robot.trim : robot.core;
                busy[0] = true;
                sb[0].setProgress(Color.red(c));
                sb[1].setProgress(Color.green(c));
                sb[2].setProgress(Color.blue(c));
                hexField.setText(hex(c));
                busy[0] = false;
            }

            public void onNothingSelected(AdapterView<?> a) {
            }
        });

        // 5. Voice Customisation
        box.addView(label("VOICE CUSTOMISER (OFFLINE PHONE TTS)"));
        CheckBox sp = new CheckBox(this);
        sp.setText("Speak RAINA replies aloud");
        sp.setTextColor(TEXT);
        sp.setChecked(prefs.getBoolean("speak", true));
        sp.setOnCheckedChangeListener((b, on) -> prefs.edit().putBoolean("speak", on).apply());
        box.addView(sp);

        TextView pl = new TextView(this), sl = new TextView(this), vl = new TextView(this);
        for (TextView t : new TextView[] { pl, sl, vl })
            t.setTextColor(MUTED);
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
        Button prev = btn("Preview Voice", Color.parseColor("#34D399"), Color.BLACK);
        prev.setOnClickListener(v -> speak("Hello! I am RAINA, created by Arinde Maurice."));
        box.addView(prev);

        new AlertDialog.Builder(this, android.R.style.Theme_Material_Dialog_Alert)
                .setTitle("RAINA Settings & Studio")
                .setView(sv)
                .setPositiveButton("Done", null)
                .show();
    }

    int parseInt(String s, int d) {
        try {
            return Integer.parseInt(s.trim());
        } catch (Exception e) {
            return d;
        }
    }

    @Override
    protected void onDestroy() {
        polling = false;
        if (tts != null) {
            tts.stop();
            tts.shutdown();
        }
        super.onDestroy();
    }
}
