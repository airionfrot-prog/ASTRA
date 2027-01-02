package org.astrid.orbit;

import android.content.Context;
import android.graphics.BitmapFactory;
import java.io.*;
import java.net.*;
import java.security.*;
import java.util.Locale;
import java.util.HashMap;
import java.util.HashSet;
import java.util.Map;
import java.util.Set;
import javax.net.ssl.HttpsURLConnection;
import org.json.*;

/**
 * Push selected originals only to a manually paired HTTPS inbox. Platform TLS and hostname checks
 * remain enabled.
 */
final class OrbitTransfer {
  final URL base;
  final String token;

  OrbitTransfer(String input, String secret) throws Exception {
    URI u = new URI(input.trim());
    if (!"https".equalsIgnoreCase(u.getScheme())
        || u.getHost() == null
        || u.getUserInfo() != null
        || u.getQuery() != null
        || u.getFragment() != null
        || (!u.getPath().isEmpty() && !u.getPath().equals("/")))
      throw new IOException("Нужен HTTPS-адрес сервера без пути и пароля");
    if (!secret.matches("[A-Za-z0-9_-]{40,64}"))
      throw new IOException("Проверьте код сопряжения ПК");
    base = u.toURL();
    token = secret;
  }

  HttpsURLConnection connect(String path, String method) throws Exception {
    HttpsURLConnection c = (HttpsURLConnection) new URL(base, path).openConnection();
    c.setInstanceFollowRedirects(false);
    c.setConnectTimeout(12000);
    c.setReadTimeout(70000);
    c.setUseCaches(false);
    c.setRequestMethod(method);
    c.setRequestProperty("Authorization", "Bearer " + token);
    return c;
  }

  static byte[] read(InputStream is, int max) throws IOException {
    ByteArrayOutputStream o = new ByteArrayOutputStream();
    try (InputStream in = is) {
      Phone.copy(in, o, max);
    }
    return o.toByteArray();
  }

  static String hex(byte[] b) {
    StringBuilder s = new StringBuilder();
    for (byte x : b) s.append(String.format(Locale.ROOT, "%02x", x & 255));
    return s.toString();
  }

  static String digest(File file) throws Exception {
    MessageDigest h = MessageDigest.getInstance("SHA-256");
    try (InputStream in = new FileInputStream(file)) {
      byte[] b = new byte[32768];
      for (int n; (n = in.read(b)) >= 0; ) h.update(b, 0, n);
    }
    return hex(h.digest());
  }

  static File stored(Context ctx, String filename) throws Exception {
    if (!filename.matches("(audio-[0-9a-fA-F-]{36}\\.m4a|photo-[0-9a-fA-F-]{36})"))
      throw new IOException("Неизвестный локальный файл");
    File root = ctx.getFilesDir().getCanonicalFile(),
        f = new File(root, filename).getCanonicalFile();
    if (!root.equals(f.getParentFile()) || !f.isFile() || f.length() < 1 || f.length() > 134217728)
      throw new IOException("Файл отсутствует или слишком велик");
    return f;
  }

  String upload(File file, String mime, String expected) throws Exception {
    // Freeze the selected exact bytes in a private temporary file before any
    // network request. A concurrent change of the original fails the digest
    // rather than transmitting different bytes under the approved plan.
    File snapshot = File.createTempFile("astrid-transfer-", ".bin", file.getParentFile());
    try {
      try (InputStream in = new FileInputStream(file); OutputStream out = new FileOutputStream(snapshot)) {
        Phone.copy(in, out, 134217728);
      }
      String hash = digest(snapshot);
      if (!hash.equals(expected)) throw new IOException("Исходный файл изменился до отправки");
      HttpsURLConnection c = connect("/v1/blob/" + hash, "POST");
      try {
        c.setDoOutput(true);
        c.setFixedLengthStreamingMode(snapshot.length());
        c.setRequestProperty("Content-Type", mime);
        try (InputStream in = new FileInputStream(snapshot); OutputStream out = c.getOutputStream()) {
          Phone.copy(in, out, 134217728);
        }
        if (c.getResponseCode() != 200)
          throw new IOException("Сервер отклонил файл: " + c.getResponseCode());
        read(c.getInputStream(), 4096);
        return hash;
      } finally {
        c.disconnect();
      }
    } finally {
      snapshot.delete();
    }
  }

  JSONObject push(Context ctx, JSONObject rec, JSONArray children) throws Exception {
    String state = rec.optString("state");
    if ("capturing".equals(state)) throw new IOException("Сначала завершите запись");
    if (children.length() > 500)
      throw new IOException("За один перенос поддерживается до 500 отметок");
    File file = stored(ctx, rec.getString("file"));
    String audio = digest(file);
    Map<String, File> selected = new HashMap<>();
    Map<String, String> mime = new HashMap<>();
    selected.put(audio, file);
    mime.put(audio, "audio/mp4");
    JSONArray marks = new JSONArray();
    for (int i = 0; i < children.length(); i++) {
      JSONObject row = children.getJSONObject(i), m = new JSONObject();
      m.put("id", row.getString("id"));
      m.put("timeMs", row.getLong("ms"));
      m.put("text", row.optString("body", ""));
      if ("Photo".equals(row.getString("kind"))) {
        File pic = stored(ctx, row.getString("file"));
        BitmapFactory.Options opts = new BitmapFactory.Options();
        opts.inJustDecodeBounds = true;
        BitmapFactory.decodeFile(pic.getPath(), opts);
        String type = opts.outMimeType;
        if (type == null
            || !(type.equals("image/png")
                || type.equals("image/jpeg")
                || type.equals("image/webp")))
          throw new IOException("Формат фотографии не поддержан. Оригиналы на телефоне сохранены.");
        String photo = digest(pic);
        if (mime.containsKey(photo) && !type.equals(mime.get(photo)))
          throw new IOException("Несовпадение формата выбранного вложения");
        selected.put(photo, pic);
        mime.put(photo, type);
        m.put("photo", photo);
      }
      marks.put(m);
    }
    JSONObject manifest = new JSONObject();
    manifest.put("id", rec.getString("id"));
    manifest.put("audio", audio);
    manifest.put("title", rec.getString("title"));
    manifest.put("durationMs", rec.getLong("ms"));
    manifest.put("recordedAt", rec.getLong("stamp"));
    manifest.put("marks", marks);
    // Send only the selected logical recording manifest first. The peer may
    // reuse exact original hashes from this recording's own previous receipt,
    // never request a path or a digest unrelated to the selected local files.
    JSONObject plan = postJson("/v1/recording/plan", manifest);
    String planId = plan.getString("planId");
    String manifestDigest = plan.getString("manifestDigest");
    if (!planId.matches("[A-Za-z0-9_-]{20,80}")
        || !manifestDigest.matches("[0-9a-f]{64}")
        || !plan.optBoolean("appendOnly", false))
      throw new IOException("Некорректный план синхронизации");
    JSONArray needed = plan.getJSONArray("missing");
    if (needed.length() > selected.size()) throw new IOException("Некорректный список оригиналов");
    Set<String> seen = new HashSet<>();
    for (int i = 0; i < needed.length(); i++) {
      String hash = needed.getString(i);
      if (!seen.add(hash) || !selected.containsKey(hash))
        throw new IOException("ПК запросил невыбранное вложение");
    }
    for (String hash : seen) {
      String sent = upload(selected.get(hash), mime.get(hash), hash);
      if (!hash.equals(sent)) throw new IOException("Исходный файл изменился до отправки");
    }
    JSONObject command = new JSONObject();
    command.put("planId", planId);
    command.put("manifestDigest", manifestDigest);
    JSONObject receipt = postJson("/v1/recording/apply", command);
    if (!audio.equals(receipt.getString("sha256"))
        || receipt.getLong("size") != file.length()
        || receipt.getInt("marks") != marks.length())
      throw new IOException("Квитанция не совпадает с оригиналом");
    return receipt;
  }

  private JSONObject postJson(String path, JSONObject data) throws Exception {
    byte[] bytes = data.toString().getBytes("UTF-8");
    HttpsURLConnection c = connect(path, "POST");
    try {
      c.setDoOutput(true);
      c.setFixedLengthStreamingMode(bytes.length);
      c.setRequestProperty("Content-Type", "application/json");
      try (OutputStream out = c.getOutputStream()) {
        out.write(bytes);
      }
      int status = c.getResponseCode();
      if (status == 409)
        throw new IOException("Версии записи различаются. Проверьте её в ASTRID на ПК; оригинал телефона не изменён.");
      if (status == 404)
        throw new IOException("ПК не поддерживает перенос изменений. Обновите ASTRID на ПК.");
      if (status != 200) throw new IOException("Перенос не подтверждён сервером: " + status);
      return new JSONObject(new String(read(c.getInputStream(), 65536), "UTF-8"));
    } finally {
      c.disconnect();
    }
  }

  File receive(Context ctx) throws Exception {
    HttpsURLConnection c = connect("/v1/shared", "GET");
    File f = null;
    try {
      if (c.getResponseCode() != 200)
        throw new IOException("На ПК не выбран файл или код недействителен");
      long n = c.getContentLengthLong();
      if (n < 0 || n > 134217728) throw new IOException("Некорректный размер файла");
      f = File.createTempFile("shared-", ".bin", ctx.getCacheDir());
      try (InputStream in = c.getInputStream();
          OutputStream out = new FileOutputStream(f)) {
        Phone.copy(in, out, n);
      }
      if (f.length() != n) throw new IOException("Получен не весь файл");
      return f;
    } catch (Exception e) {
      if (f != null) f.delete();
      throw e;
    } finally {
      c.disconnect();
    }
  }
}
