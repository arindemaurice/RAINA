package com.arindemaurice.raina;

import android.content.Context;
import android.graphics.Bitmap;
import android.graphics.BitmapFactory;
import android.graphics.Canvas;
import android.graphics.Color;
import android.graphics.ColorMatrix;
import android.graphics.ColorMatrixColorFilter;
import android.graphics.Paint;
import android.graphics.RadialGradient;
import android.graphics.RectF;
import android.graphics.Shader;
import android.view.View;

import java.io.InputStream;
import java.util.HashMap;

/**
 * Hardware-accelerated RAINA Robot Stage View with All 7 Formats & 7 Expressive Visual States.
 * Author: Arinde Maurice
 *
 * Visual States: idle, listening, thinking, speaking, executing, interrupted, error.
 */
public class RobotView extends View {
    public int shell = Color.parseColor("#F6F9FF");
    public int trim = Color.parseColor("#1A2352");
    public int eyes = Color.parseColor("#4DF7FF");
    public int core = Color.parseColor("#7B61FF");
    public int format = 0; // Default: RAINA Classic
    public String visualState = "idle";
    public boolean talking = false;
    public boolean thinking = false;
    public boolean walking = false;
    public float micLevel = 0f;

    private final Paint p = new Paint(Paint.ANTI_ALIAS_FLAG);
    private final Paint bp = new Paint(Paint.ANTI_ALIAS_FLAG | Paint.FILTER_BITMAP_FLAG);
    private final HashMap<String, Bitmap> cache = new HashMap<>();
    private final long start = System.currentTimeMillis();

    public RobotView(Context c) {
        super(c);
    }

    public Bitmap getThumbnail(int fmt, int px) {
        String asset = assetForFormat(fmt, 0f);
        if (asset != null) {
            Bitmap b = bmp(asset);
            if (b != null) {
                float sc = Math.min((float) px / b.getWidth(), (float) px / b.getHeight());
                int nw = Math.max(1, Math.round(b.getWidth() * sc));
                int nh = Math.max(1, Math.round(b.getHeight() * sc));
                return Bitmap.createScaledBitmap(b, nw, nh, true);
            }
        }
        return null;
    }

    private String assetForFormat(int fmt, float t) {
        if (fmt == 0) {
            if (thinking || "thinking".equals(visualState)) return "raina_think.png";
            if (walking) {
                int step = ((int) (t * 4.5f)) % 4;
                return step == 0 ? "raina_walk_a.png" : (step == 2 ? "raina_walk_b.png" : "raina_stand.png");
            }
            return "raina_stand.png";
        }
        if (fmt == 1) return "photo_hover_pod.png";
        if (fmt == 2) return "photo_bipedal.png";
        if (fmt == 3) return "photo_analyst.png";
        return null;
    }

    private Bitmap bmp(String name) {
        if (name == null) return null;
        if (cache.containsKey(name)) return cache.get(name);
        try (InputStream in = getContext().getAssets().open(name)) {
            Bitmap b = BitmapFactory.decodeStream(in);
            cache.put(name, b);
            return b;
        } catch (Exception e) {
            return null;
        }
    }

    private int stateColor() {
        if ("listening".equals(visualState)) return Color.parseColor("#38BDF8");
        if ("thinking".equals(visualState) || thinking) return Color.parseColor("#818CF8");
        if ("speaking".equals(visualState) || talking) return Color.parseColor("#34D399");
        if ("executing".equals(visualState)) return Color.parseColor("#FBBF24");
        if ("interrupted".equals(visualState)) return Color.parseColor("#FB923C");
        if ("error".equals(visualState)) return Color.parseColor("#F87171");
        return eyes;
    }

    private void applyHueFilter(Paint paint) {
        float[] hsv = new float[3];
        Color.colorToHSV(eyes, hsv);
        float[] base = new float[3];
        Color.colorToHSV(Color.parseColor("#4DF7FF"), base);
        float deg = hsv[0] - base[0];
        if (Math.abs(deg) < 5f || hsv[1] < 0.16f) {
            paint.setColorFilter(null);
            return;
        }
        double a = Math.toRadians(deg), cs = Math.cos(a), sn = Math.sin(a);
        float[] m = {
                (float) (0.213 + cs * 0.787 - sn * 0.213), (float) (0.715 - cs * 0.715 - sn * 0.715), (float) (0.072 - cs * 0.072 + sn * 0.928), 0, 0,
                (float) (0.213 - cs * 0.213 + sn * 0.143), (float) (0.715 + cs * 0.285 + sn * 0.140), (float) (0.072 - cs * 0.072 - sn * 0.283), 0, 0,
                (float) (0.213 - cs * 0.213 - sn * 0.787), (float) (0.715 - cs * 0.715 + sn * 0.715), (float) (0.072 + cs * 0.928 + sn * 0.072), 0, 0,
                0, 0, 0, 1, 0
        };
        paint.setColorFilter(new ColorMatrixColorFilter(new ColorMatrix(m)));
    }

    @Override
    protected void onDraw(Canvas c) {
        int w = getWidth(), h = getHeight();
        if (w <= 4 || h <= 4) {
            postInvalidateDelayed(32);
            return;
        }
        float t = (System.currentTimeMillis() - start) / 1000f;
        float cx = w * 0.5f, cy = h * 0.48f;
        float minDim = Math.min(w, h);
        int stCol = stateColor();

        p.setStyle(Paint.Style.FILL);
        p.setShader(new RadialGradient(cx, cy, minDim * 0.46f, (stCol & 0x00FFFFFF) | 0x44000000, 0x00000000, Shader.TileMode.CLAMP));
        c.drawCircle(cx, cy, minDim * 0.46f, p);
        p.setShader(null);

        p.setStyle(Paint.Style.STROKE);
        p.setStrokeWidth(Math.max(3f, minDim * 0.008f));
        p.setColor(stCol);
        p.setAlpha(200);
        float hw = minDim * (0.28f + 0.02f * (float) Math.sin(t * 1.8f));
        c.drawOval(new RectF(cx - hw, h * 0.92f - 9, cx + hw, h * 0.92f + 9), p);

        if ("listening".equals(visualState)) {
            float sonar = (t * 0.85f) % 1.0f;
            float boost = Math.max(0f, Math.min(0.45f, micLevel * 0.45f));
            float sw = hw * (1.0f + sonar * 0.65f + boost);
            p.setAlpha((int) (210 * (1f - sonar)));
            c.drawOval(new RectF(cx - sw, h * 0.92f - 14 - boost * 10f, cx + sw, h * 0.92f + 14 + boost * 10f), p);
        } else if ("executing".equals(visualState)) {
            p.setAlpha(235);
            p.setStrokeWidth(Math.max(4f, minDim * 0.01f));
            float rEx = minDim * 0.36f;
            float ang = (t * 160f) % 360f;
            c.drawArc(new RectF(cx - rEx, cy - rEx, cx + rEx, cy + rEx), ang, 100f, false, p);
            c.drawArc(new RectF(cx - rEx, cy - rEx, cx + rEx, cy + rEx), (ang + 180f) % 360f, 100f, false, p);
        }
        p.setAlpha(255);
        p.setStyle(Paint.Style.FILL);

        if (format >= 0 && format <= 3) {
            String asset = assetForFormat(format, t);
            Bitmap b = bmp(asset);
            if (b != null) {
                drawBitmapRobot(c, b, w, h, t);
                postInvalidateOnAnimation();
                return;
            }
        }
        drawVectorRobot(c, format >= 4 ? (format - 4) : 0, w, h, t);
        postInvalidateOnAnimation();
    }

    private void drawBitmapRobot(Canvas c, Bitmap b, float w, float h, float t) {
        float availW = w * 0.86f;
        float availH = h * 0.84f;
        float scale = Math.min(availW / b.getWidth(), availH / b.getHeight());
        if (talking || "speaking".equals(visualState)) {
            scale *= (1.0f + 0.035f * (float) Math.abs(Math.sin(t * 9.0f)));
        }
        float dw = b.getWidth() * scale;
        float dh = b.getHeight() * scale;
        float bob = (float) Math.sin(t * 1.8f) * (h * 0.014f);
        float left = (w - dw) * 0.5f;
        float top = (h * 0.91f) - dh + bob;

        applyHueFilter(bp);
        bp.setAlpha((t % 4.4f) > 4.24f ? 210 : 255);

        c.save();
        if (thinking || "thinking".equals(visualState)) {
            c.rotate(2.8f * (float) Math.sin(t * 1.5f), left + dw * 0.5f, top + dh * 0.5f);
        }
        c.drawBitmap(b, null, new RectF(left, top, left + dw, top + dh), bp);
        c.restore();
    }

    private void fill(Canvas c, RectF r, float rad, int color, int stroke) {
        p.setStyle(Paint.Style.FILL);
        p.setColor(color);
        c.drawRoundRect(r, rad, rad, p);
        p.setStyle(Paint.Style.STROKE);
        p.setStrokeWidth(Math.max(3f, getWidth() * 0.008f));
        p.setColor(stroke);
        c.drawRoundRect(r, rad, rad, p);
        p.setStyle(Paint.Style.FILL);
    }

    private void glow(Canvas c, float x, float y, float r, int color) {
        p.setShader(new RadialGradient(x, y, r, (color & 0x00FFFFFF) | 0xDD000000, color & 0x00FFFFFF, Shader.TileMode.CLAMP));
        c.drawCircle(x, y, r, p);
        p.setShader(null);
    }

    private void drawVectorRobot(Canvas c, int vfmt, float w, float h, float t) {
        float s = Math.min(w, h * 0.90f);
        float cx = w * 0.5f;
        float bob = (float) Math.sin(t * 1.7f) * s * 0.016f;
        boolean blink = (t % 4.2f) > 4.05f;
        float pulse = 0.5f + 0.5f * (float) Math.sin(t * (talking ? 9f : 2.5f));

        c.save();
        c.translate(0, bob);

        float headTop = h * 0.08f;
        float headW = s * (vfmt == 2 ? 0.62f : 0.58f);
        float headH = s * (vfmt == 2 ? 0.45f : 0.40f);
        RectF head = new RectF(cx - headW / 2, headTop, cx + headW / 2, headTop + headH);
        float bodyTop = headTop + headH * 0.92f;

        if (vfmt == 0) {
            RectF body = new RectF(cx - s * 0.20f, bodyTop, cx + s * 0.20f, bodyTop + s * 0.34f);
            fill(c, body, s * 0.2f, trim, shell);
            RectF belt = new RectF(cx - s * 0.23f, bodyTop - s * 0.01f, cx + s * 0.23f, bodyTop + s * 0.10f);
            fill(c, belt, s * 0.05f, shell, trim);
            glow(c, cx, bodyTop + s * 0.05f, s * 0.06f + pulse * 4, core);
            fill(c, new RectF(cx - s * 0.40f, bodyTop - s * 0.01f, cx - s * 0.28f, bodyTop + s * 0.15f), s * 0.05f, shell, trim);
            fill(c, new RectF(cx + s * 0.28f, bodyTop - s * 0.08f, cx + s * 0.40f, bodyTop + s * 0.08f), s * 0.05f, shell, trim);
        } else if (vfmt == 1) {
            RectF body = new RectF(cx - s * 0.19f, bodyTop, cx + s * 0.19f, bodyTop + s * 0.29f);
            fill(c, body, s * 0.06f, shell, trim);
            glow(c, cx, bodyTop + s * 0.12f, s * 0.07f + pulse * 4, core);
            fill(c, new RectF(cx - s * 0.30f, bodyTop + s * 0.02f, cx - s * 0.20f, bodyTop + s * 0.22f), s * 0.04f, shell, trim);
            fill(c, new RectF(cx + s * 0.20f, bodyTop + s * 0.02f, cx + s * 0.30f, bodyTop + s * 0.22f), s * 0.04f, shell, trim);
            fill(c, new RectF(cx - s * 0.14f, bodyTop + s * 0.29f, cx - s * 0.02f, bodyTop + s * 0.41f), s * 0.03f, shell, trim);
            fill(c, new RectF(cx + s * 0.02f, bodyTop + s * 0.29f, cx + s * 0.14f, bodyTop + s * 0.41f), s * 0.03f, shell, trim);
        } else {
            RectF body = new RectF(cx - s * 0.18f, bodyTop, cx + s * 0.18f, bodyTop + s * 0.29f);
            fill(c, body, s * 0.07f, shell, eyes);
            glow(c, cx, bodyTop + s * 0.11f, s * 0.08f + pulse * 4, core);
            fill(c, new RectF(cx - s * 0.30f, bodyTop + s * 0.03f, cx - s * 0.19f, bodyTop + s * 0.22f), s * 0.05f, shell, eyes);
            fill(c, new RectF(cx + s * 0.19f, bodyTop + s * 0.03f, cx + s * 0.30f, bodyTop + s * 0.22f), s * 0.05f, shell, eyes);
            fill(c, new RectF(cx - s * 0.22f, bodyTop + s * 0.29f, cx + s * 0.22f, bodyTop + s * 0.38f), s * 0.05f, shell, eyes);
        }

        fill(c, head, s * 0.16f, shell, vfmt == 2 ? eyes : trim);
        RectF visor = new RectF(head.left + headW * 0.09f, head.top + headH * 0.14f, head.right - headW * 0.09f, head.bottom - headH * 0.12f);
        fill(c, visor, s * 0.12f, Color.parseColor("#060B16"), eyes);

        float ey = visor.centerY() - headH * 0.02f;
        float dx = headW * 0.17f;
        p.setStyle(Paint.Style.STROKE);
        p.setStrokeWidth(s * 0.020f);
        p.setStrokeCap(Paint.Cap.ROUND);
        p.setColor(eyes);
        if (blink) {
            c.drawLine(cx - dx - s * 0.05f, ey, cx - dx + s * 0.05f, ey, p);
            c.drawLine(cx + dx - s * 0.05f, ey, cx + dx + s * 0.05f, ey, p);
        } else if (vfmt == 0) {
            c.drawArc(new RectF(cx - dx - s * 0.055f, ey - s * 0.04f, cx - dx + s * 0.055f, ey + s * 0.06f), 200, 140, false, p);
            c.drawArc(new RectF(cx + dx - s * 0.055f, ey - s * 0.04f, cx + dx + s * 0.055f, ey + s * 0.06f), 200, 140, false, p);
        } else {
            c.drawCircle(cx - dx, ey, s * 0.05f, p);
            c.drawCircle(cx + dx, ey, s * 0.05f, p);
            p.setStyle(Paint.Style.FILL);
            c.drawCircle(cx - dx, ey, s * 0.022f, p);
            c.drawCircle(cx + dx, ey, s * 0.022f, p);
        }
        p.setStyle(Paint.Style.STROKE);
        p.setColor(eyes);
        p.setStrokeWidth(s * 0.015f);
        float my = ey + headH * 0.28f;
        if (talking) {
            p.setStyle(Paint.Style.FILL);
            float mh = s * (0.012f + 0.02f * pulse);
            c.drawOval(new RectF(cx - s * 0.035f, my - mh, cx + s * 0.035f, my + mh), p);
        } else {
            c.drawArc(new RectF(cx - s * 0.04f, my - s * 0.025f, cx + s * 0.04f, my + s * 0.025f), 20, 140, false, p);
        }
        p.setStyle(Paint.Style.FILL);
        c.restore();
    }
}
