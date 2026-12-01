package com.arindemaurice.raina;

import android.app.Service;
import android.content.Intent;
import android.content.SharedPreferences;
import android.graphics.Bitmap;
import android.graphics.BitmapFactory;
import android.graphics.Color;
import android.graphics.PixelFormat;
import android.graphics.drawable.GradientDrawable;
import android.os.Build;
import android.os.IBinder;
import android.provider.Settings;
import android.view.Gravity;
import android.view.MotionEvent;
import android.view.View;
import android.view.WindowManager;
import android.widget.FrameLayout;
import android.widget.ImageView;

import java.io.InputStream;

/**
 * Compact Draggable Floating Mini-Robot Icon Service for RAINA Android.
 * Author: Arinde Maurice
 *
 * Keeps RAINA available as a small 54dp glowing icon over any screen on your phone:
 * - Drag anywhere along the screen edges
 * - Tap -> Opens RAINA & starts listening immediately
 * - Long-Press -> Dismisses the floating mini-icon
 */
public class FloatingRobotService extends Service {
    private WindowManager wm;
    private View bubbleView;

    @Override
    public IBinder onBind(Intent intent) {
        return null;
    }

    @Override
    public int onStartCommand(Intent intent, int flags, int startId) {
        if (Build.VERSION.SDK_INT >= 23 && !Settings.canDrawOverlays(this)) {
            stopSelf();
            return START_NOT_STICKY;
        }
        if (bubbleView == null) {
            createMiniFloatingBubble();
        }
        return START_STICKY;
    }

    private int dp(int v) {
        return Math.round(v * getResources().getDisplayMetrics().density);
    }

    private String spriteForFormat(int fmt) {
        if (fmt == 1) return "photo_hover_pod.png";
        if (fmt == 2) return "photo_bipedal.png";
        if (fmt == 3) return "photo_analyst.png";
        return "raina_stand.png";
    }

    private void createMiniFloatingBubble() {
        wm = (WindowManager) getSystemService(WINDOW_SERVICE);
        if (wm == null) return;

        SharedPreferences prefs = getSharedPreferences("raina_standalone_v4", MODE_PRIVATE);
        int fmt = prefs.getInt("format", 0);
        int accent = Color.parseColor("#22D3EE");
        try {
            accent = Color.parseColor(prefs.getString("eyes", "#22D3EE"));
        } catch (Exception ignored) {
        }

        int sizePx = dp(54);
        FrameLayout container = new FrameLayout(this);
        GradientDrawable ring = new GradientDrawable();
        ring.setShape(GradientDrawable.OVAL);
        ring.setColor(Color.parseColor("#E6081426"));
        ring.setStroke(dp(2), accent);
        container.setBackground(ring);
        container.setPadding(dp(6), dp(6), dp(6), dp(6));

        ImageView avatar = new ImageView(this);
        avatar.setScaleType(ImageView.ScaleType.FIT_CENTER);
        try (InputStream in = getAssets().open(spriteForFormat(fmt))) {
            Bitmap b = BitmapFactory.decodeStream(in);
            avatar.setImageBitmap(b);
        } catch (Exception ignored) {
        }
        container.addView(avatar, new FrameLayout.LayoutParams(
                FrameLayout.LayoutParams.MATCH_PARENT,
                FrameLayout.LayoutParams.MATCH_PARENT
        ));

        int type = Build.VERSION.SDK_INT >= 26
                ? WindowManager.LayoutParams.TYPE_APPLICATION_OVERLAY
                : WindowManager.LayoutParams.TYPE_PHONE;

        final WindowManager.LayoutParams params = new WindowManager.LayoutParams(
                sizePx,
                sizePx,
                type,
                WindowManager.LayoutParams.FLAG_NOT_FOCUSABLE | WindowManager.LayoutParams.FLAG_LAYOUT_NO_LIMITS,
                PixelFormat.TRANSLUCENT
        );
        params.gravity = Gravity.TOP | Gravity.START;
        params.x = getResources().getDisplayMetrics().widthPixels - sizePx - dp(12);
        params.y = dp(180);

        container.setOnTouchListener(new View.OnTouchListener() {
            private int initX, initY;
            private float touchX, touchY;
            private long downTs;
            private boolean moved;

            @Override
            public boolean onTouch(View v, MotionEvent ev) {
                switch (ev.getActionMasked()) {
                    case MotionEvent.ACTION_DOWN:
                        initX = params.x;
                        initY = params.y;
                        touchX = ev.getRawX();
                        touchY = ev.getRawY();
                        downTs = System.currentTimeMillis();
                        moved = false;
                        return true;
                    case MotionEvent.ACTION_MOVE:
                        int dx = Math.round(ev.getRawX() - touchX);
                        int dy = Math.round(ev.getRawY() - touchY);
                        if (Math.abs(dx) > dp(6) || Math.abs(dy) > dp(6)) {
                            moved = true;
                        }
                        params.x = initX + dx;
                        params.y = initY + dy;
                        if (wm != null && bubbleView != null) {
                            wm.updateViewLayout(bubbleView, params);
                        }
                        return true;
                    case MotionEvent.ACTION_UP:
                        long held = System.currentTimeMillis() - downTs;
                        if (!moved) {
                            if (held > 650) {
                                // Long-press dismisses floating mini-icon
                                stopSelf();
                            } else {
                                // Single-tap opens RAINA immediately in voice-talk mode!
                                Intent launch = new Intent(FloatingRobotService.this, MainActivity.class);
                                launch.putExtra("auto_listen", true);
                                launch.addFlags(Intent.FLAG_ACTIVITY_NEW_TASK | Intent.FLAG_ACTIVITY_SINGLE_TOP);
                                startActivity(launch);
                                stopSelf();
                            }
                        }
                        return true;
                }
                return false;
            }
        });

        bubbleView = container;
        wm.addView(bubbleView, params);
    }

    @Override
    public void onDestroy() {
        if (wm != null && bubbleView != null) {
            try {
                wm.removeView(bubbleView);
            } catch (Exception ignored) {
            }
            bubbleView = null;
        }
        super.onDestroy();
    }
}
