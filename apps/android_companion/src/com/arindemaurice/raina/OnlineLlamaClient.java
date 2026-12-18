package com.arindemaurice.raina;

import android.content.Context;
import android.net.ConnectivityManager;
import android.net.Network;
import android.net.NetworkCapabilities;
import android.os.Build;

import org.json.JSONArray;
import org.json.JSONObject;

import java.io.BufferedReader;
import java.io.InputStream;
import java.io.InputStreamReader;
import java.io.OutputStream;
import java.net.HttpURLConnection;
import java.net.URL;
import java.net.URLEncoder;
import java.nio.charset.StandardCharsets;
import java.util.List;
import java.util.Locale;
import java.util.regex.Pattern;

/**
 * Multi-Tier Open-Source Llama & Online Knowledge Client for RAINA Standalone Android.
 * Author: Arinde Maurice
 *
 * Mobile Exception Architecture:
 * - Desktop builds remain strictly 100% offline.
 * - Mobile runs 100% standalone, and when ONLINE automatically pipes reasoning through:
 *   1. On-Device Local Llama Server (127.0.0.1:8080/v1/chat/completions)
 *   2. User-Configured OpenAI-Compatible Open-Source Llama Endpoint (optional)
 *   3. Zero-Config Public Open-Source Model Relay (gpt-oss-20b / openai-fast, backup llm7.io)
 *   4. Open Knowledge Synthesis (Wikipedia Search + REST Summary & DuckDuckGo Instant Answer)
 * - Always strips <think>...</think>, ANSI codes, and prevents repetitive self-introductions.
 */
public class OnlineLlamaClient {
    private static final Pattern THINK_RE = Pattern.compile("(?is)<think>.*?</think>");
    private static final Pattern ANSI_RE = Pattern.compile("\\u001B\\[[0-9;]*[a-zA-Z]");
    private static final Pattern BAD_NAME_RE = Pattern.compile("(?i)\\b(I(?:'m| am)\\s+)(Reno|Rainer|Trainer|Ryna)\\b");
    private static final Pattern BAD_MY_NAME_RE = Pattern.compile("(?i)\\b(my name is\\s+)(Reno|Rainer|Trainer|Ryna)\\b");

    private static volatile long pollinationsCooldownUntil = 0L;
    private static volatile long llm7CooldownUntil = 0L;

    public static class LlamaResponse {
        public final String reply;
        public final String source;

        public LlamaResponse(String reply, String source) {
            this.reply = reply;
            this.source = source;
        }
    }

    public static boolean isOnline(Context ctx) {
        if (ctx == null) return false;
        try {
            ConnectivityManager cm = (ConnectivityManager) ctx.getSystemService(Context.CONNECTIVITY_SERVICE);
            if (cm == null) return false;
            if (Build.VERSION.SDK_INT >= 23) {
                Network net = cm.getActiveNetwork();
                if (net == null) return false;
                NetworkCapabilities caps = cm.getNetworkCapabilities(net);
                if (caps == null) return false;
                boolean hasInternet = caps.hasCapability(NetworkCapabilities.NET_CAPABILITY_INTERNET);
                boolean validated = caps.hasCapability(NetworkCapabilities.NET_CAPABILITY_VALIDATED);
                return hasInternet && validated;
            } else {
                android.net.NetworkInfo info = cm.getActiveNetworkInfo();
                return info != null && info.isConnected();
            }
        } catch (Exception ignored) {
            return false;
        }
    }

    public static String sanitizeReply(String raw) {
        if (raw == null) return "";
        String s = ANSI_RE.matcher(raw).replaceAll("");
        s = THINK_RE.matcher(s).replaceAll("");
        s = s.replace("<|im_end|>", "")
                .replace("<|endoftext|>", "")
                .replace("[end of text]", "")
                .trim();
        s = BAD_NAME_RE.matcher(s).replaceAll("$1RAINA");
        s = BAD_MY_NAME_RE.matcher(s).replaceAll("$1RAINA");
        return s.trim();
    }

    private static String buildSystemPrompt(String style, String activeUserName, List<String> memories) {
        StringBuilder sb = new StringBuilder();
        sb.append("You are RAINA, a smart, warm, standalone Android AI assistant created by Arinde Maurice. ");
        sb.append("Active user: ").append(activeUserName == null || activeUserName.isEmpty() ? "Guest" : activeUserName).append(". ");
        sb.append("Response style: ").append(style == null || style.isEmpty() ? "Natural Conversation" : style).append(". ");
        sb.append("Rules: ");
        sb.append("1. NEVER repeat a self-introduction or list your abilities ('Hello I'm RAINA, I can do coding, tell you the time, open apps') unless the user specifically asks who you are. ");
        sb.append("2. Answer the user's actual message directly, naturally, and expand with helpful detail, clarity, or examples as appropriate. ");
        sb.append("3. Never call yourself Reno, Rainer, Trainer, or RYNA. ");
        sb.append("4. Keep spoken replies crisp and natural without noisy markdown clutter. ");
        if ("Brief Mode".equals(style)) {
            sb.append("Keep your answer to 1-2 short, direct sentences. ");
        } else if ("Teaching Mode".equals(style)) {
            sb.append("Explain step by step with intuition and a clear example. ");
        } else if ("Technical Mode".equals(style)) {
            sb.append("Be technically accurate with clean code or troubleshooting steps. ");
        } else if ("Learning Mode".equals(style)) {
            sb.append("Explain clearly and end with one quick check-in question. ");
        }
        if (memories != null && !memories.isEmpty()) {
            sb.append("User's private saved phone memories: ");
            int max = Math.min(memories.size(), 6);
            for (int i = 0; i < max; i++) {
                if (i > 0) sb.append("; ");
                sb.append(memories.get(i));
            }
            sb.append(". ");
        }
        return sb.toString().trim();
    }

    private static JSONArray buildMessages(String systemPrompt, List<String[]> recentHistory, String userText) throws Exception {
        JSONArray msgs = new JSONArray();
        msgs.put(new JSONObject().put("role", "system").put("content", systemPrompt));
        if (recentHistory != null) {
            int start = Math.max(0, recentHistory.size() - 8);
            for (int i = start; i < recentHistory.size(); i++) {
                String[] turn = recentHistory.get(i);
                if (turn != null && turn.length >= 2 && turn[1] != null && !turn[1].trim().isEmpty()) {
                    String role = "assistant".equals(turn[0]) ? "assistant" : "user";
                    msgs.put(new JSONObject().put("role", role).put("content", turn[1].trim()));
                }
            }
        }
        msgs.put(new JSONObject().put("role", "user").put("content", userText));
        return msgs;
    }

    public static LlamaResponse query(
            Context ctx,
            String userText,
            String style,
            String activeUserName,
            List<String> memories,
            List<String[]> recentHistory,
            boolean onlineLlmEnabled,
            String customUrl,
            String customModel,
            String customApiKey
    ) {
        String sysPrompt = buildSystemPrompt(style, activeUserName, memories);

        // Tier 1: Local on-phone GGUF Llama server (Termux / PocketPal on 127.0.0.1:8080)
        try {
            JSONArray msgs = buildMessages(sysPrompt, recentHistory, userText);
            String localRep = postOpenAiChat("http://127.0.0.1:8080/v1/chat/completions", null, null, msgs, 350, 12000, 320);
            if (localRep != null && !localRep.isEmpty()) {
                return new LlamaResponse(localRep, "Local Llama (127.0.0.1)");
            }
        } catch (Exception ignored) {
        }

        if (!onlineLlmEnabled || !isOnline(ctx)) {
            return null;
        }

        // Tier 2: User-configured OpenAI-compatible open-source Llama endpoint
        if (customUrl != null && !customUrl.trim().isEmpty()) {
            String url = customUrl.trim();
            if (!url.endsWith("/chat/completions") && !url.endsWith("/openai")) {
                if (url.endsWith("/")) url = url.substring(0, url.length() - 1);
                url = url + (url.endsWith("/v1") ? "/chat/completions" : "/v1/chat/completions");
            }
            String model = (customModel != null && !customModel.trim().isEmpty())
                    ? customModel.trim()
                    : "meta-llama/Llama-3.3-70B-Instruct";
            try {
                JSONArray msgs = buildMessages(sysPrompt, recentHistory, userText);
                String rep = postOpenAiChat(url, model, customApiKey, msgs, 5000, 20000, 380);
                if (rep != null && !rep.isEmpty()) {
                    return new LlamaResponse(rep, "Custom Llama (" + model + ")");
                }
            } catch (Exception ignored) {
            }
        }

        // Tier 3A: Zero-config open-source relay (Pollinations Classic API -> gpt-oss-20b / openai-fast)
        long now = System.currentTimeMillis();
        if (now >= pollinationsCooldownUntil) {
            try {
                JSONArray msgs = buildMessages(sysPrompt, recentHistory, userText);
                String[] candidates = {"gpt-oss-20b", "openai-fast"};
                for (String model : candidates) {
                    HttpResult res = postOpenAiChatRaw("https://text.pollinations.ai/openai", model, null, msgs, 4500, 18000, 380);
                    if (res.code == 200 && res.content != null && !res.content.isEmpty()) {
                        return new LlamaResponse(res.content, "Online Open-Source (" + model + ")");
                    }
                    if (res.code == 402 || res.code == 429) {
                        pollinationsCooldownUntil = System.currentTimeMillis() + 45_000L;
                        break;
                    }
                }
            } catch (Exception ignored) {
            }
        }

        // Tier 3B: Secondary open-source relay (llm7.io anonymous tier)
        if (now >= llm7CooldownUntil) {
            try {
                JSONArray msgs = buildMessages(sysPrompt, recentHistory, userText);
                HttpResult res = postOpenAiChatRaw("https://api.llm7.io/v1/chat/completions", "default", null, msgs, 4000, 15000, 360);
                if (res.code == 200 && res.content != null && !res.content.isEmpty()) {
                    return new LlamaResponse(res.content, "Online Open-Source Relay");
                }
                if (res.code == 429 || res.code == 402 || res.code == 401) {
                    llm7CooldownUntil = System.currentTimeMillis() + 120_000L;
                }
            } catch (Exception ignored) {
            }
        }

        // Tier 4: Live open knowledge synthesis (Wikipedia Search + Summary & DuckDuckGo)
        String wikiAns = queryWikipediaKnowledge(userText, style);
        if (wikiAns != null && !wikiAns.isEmpty()) {
            return new LlamaResponse(wikiAns, "Online Open Knowledge");
        }
        String ddgAns = queryDuckDuckGo(userText);
        if (ddgAns != null && !ddgAns.isEmpty()) {
            return new LlamaResponse(ddgAns, "Online Instant Answer");
        }

        return null;
    }

    private static class HttpResult {
        final int code;
        final String content;

        HttpResult(int code, String content) {
            this.code = code;
            this.content = content;
        }
    }

    private static String postOpenAiChat(
            String urlStr,
            String model,
            String apiKey,
            JSONArray messages,
            int connectMs,
            int readMs,
            int maxTokens
    ) {
        HttpResult r = postOpenAiChatRaw(urlStr, model, apiKey, messages, connectMs, readMs, maxTokens);
        return (r.code == 200) ? r.content : null;
    }

    private static HttpResult postOpenAiChatRaw(
            String urlStr,
            String model,
            String apiKey,
            JSONArray messages,
            int connectMs,
            int readMs,
            int maxTokens
    ) {
        HttpURLConnection conn = null;
        try {
            URL url = new URL(urlStr);
            conn = (HttpURLConnection) url.openConnection();
            conn.setConnectTimeout(connectMs);
            conn.setReadTimeout(readMs);
            conn.setRequestMethod("POST");
            conn.setRequestProperty("Content-Type", "application/json; charset=utf-8");
            conn.setRequestProperty("User-Agent", "RAINA-Android/1.1.0");
            if (apiKey != null && !apiKey.trim().isEmpty()) {
                conn.setRequestProperty("Authorization", "Bearer " + apiKey.trim());
            }
            conn.setDoOutput(true);

            JSONObject body = new JSONObject();
            if (model != null && !model.isEmpty()) {
                body.put("model", model);
            }
            body.put("messages", messages);
            body.put("temperature", 0.65);
            body.put("max_tokens", maxTokens);

            byte[] payload = body.toString().getBytes(StandardCharsets.UTF_8);
            try (OutputStream os = conn.getOutputStream()) {
                os.write(payload);
            }

            int code = conn.getResponseCode();
            if (code != 200) {
                return new HttpResult(code, null);
            }
            String respText = readStream(conn.getInputStream());
            JSONObject j = new JSONObject(respText);
            JSONArray choices = j.optJSONArray("choices");
            if (choices != null && choices.length() > 0) {
                JSONObject first = choices.getJSONObject(0);
                JSONObject msg = first.optJSONObject("message");
                String content = msg != null ? msg.optString("content", "") : first.optString("text", "");
                String clean = sanitizeReply(content);
                return new HttpResult(200, clean.isEmpty() ? null : clean);
            }
            return new HttpResult(200, null);
        } catch (Exception e) {
            return new HttpResult(-1, null);
        } finally {
            if (conn != null) conn.disconnect();
        }
    }

    private static String extractSearchTopic(String raw) {
        String s = raw == null ? "" : raw.trim();
        s = s.replaceAll("(?i)^(what('?s| is| are| was| were)|who('?s| is| was)|tell me about|explain|define|describe|how does|how do|where is|when was|can you explain|please explain)\\s+", "");
        s = s.replaceAll("(?i)^(a|an|the)\\s+", "");
        s = s.replaceAll("[?!.,]+$", "").trim();
        return s.length() >= 2 ? s : raw.trim();
    }

    private static String queryWikipediaKnowledge(String query, String style) {
        try {
            String topic = extractSearchTopic(query);
            if (topic.split("\\s+").length > 8) {
                return null;
            }
            String enc = URLEncoder.encode(topic, "UTF-8");
            String searchJson = httpGet("https://en.wikipedia.org/w/api.php?action=query&list=search&srsearch=" + enc + "&format=json&srlimit=1", 4000, 5000);
            if (searchJson == null) return null;
            JSONObject sj = new JSONObject(searchJson);
            JSONArray hits = sj.getJSONObject("query").optJSONArray("search");
            if (hits == null || hits.length() == 0) return null;
            String title = hits.getJSONObject(0).optString("title", "");
            if (title.isEmpty()) return null;

            String titleSlug = URLEncoder.encode(title.replace(" ", "_"), "UTF-8");
            String sumJson = httpGet("https://en.wikipedia.org/api/rest_v1/page/summary/" + titleSlug, 4000, 5000);
            if (sumJson == null) return null;
            JSONObject j = new JSONObject(sumJson);
            if ("disambiguation".equalsIgnoreCase(j.optString("type", ""))) return null;
            String extract = j.optString("extract", "").trim();
            if (extract.length() < 25) return null;

            if ("Brief Mode".equals(style)) {
                int dot = extract.indexOf(". ");
                if (dot > 20 && dot < 220) {
                    return extract.substring(0, dot + 1);
                }
            }
            return extract.length() > 480 ? (extract.substring(0, 477) + "...") : extract;
        } catch (Exception ignored) {
            return null;
        }
    }

    private static String queryDuckDuckGo(String query) {
        try {
            String topic = extractSearchTopic(query);
            String enc = URLEncoder.encode(topic, "UTF-8");
            String raw = httpGet("https://api.duckduckgo.com/?q=" + enc + "&format=json&no_html=1&skip_disambig=1", 4000, 5000);
            if (raw == null) return null;
            JSONObject j = new JSONObject(raw);
            String abs = j.optString("AbstractText", "").trim();
            if (!abs.isEmpty()) return abs.length() > 460 ? abs.substring(0, 457) + "..." : abs;
            String ans = j.optString("Answer", "").trim();
            if (!ans.isEmpty()) return ans;
            String def = j.optString("Definition", "").trim();
            if (!def.isEmpty()) return def;
        } catch (Exception ignored) {
        }
        return null;
    }

    private static String httpGet(String urlStr, int connectMs, int readMs) {
        HttpURLConnection conn = null;
        try {
            conn = (HttpURLConnection) new URL(urlStr).openConnection();
            conn.setConnectTimeout(connectMs);
            conn.setReadTimeout(readMs);
            conn.setRequestMethod("GET");
            conn.setRequestProperty("User-Agent", "RAINA-Android/1.1.0 (Standalone Mobile Assistant)");
            if (conn.getResponseCode() != 200) return null;
            return readStream(conn.getInputStream());
        } catch (Exception ignored) {
            return null;
        } finally {
            if (conn != null) conn.disconnect();
        }
    }

    private static String readStream(InputStream is) throws Exception {
        StringBuilder sb = new StringBuilder();
        try (BufferedReader br = new BufferedReader(new InputStreamReader(is, StandardCharsets.UTF_8))) {
            String line;
            while ((line = br.readLine()) != null) {
                sb.append(line).append('\n');
            }
        }
        return sb.toString().trim();
    }
}
