package kr.photo.manager;

import android.Manifest;
import android.app.Activity;
import android.app.PendingIntent;
import android.content.*;
import android.content.pm.PackageManager;
import android.database.Cursor;
import android.graphics.Bitmap;
import android.graphics.Color;
import android.net.Uri;
import android.os.*;
import android.provider.MediaStore;
import android.provider.Settings;
import android.util.Size;
import android.view.*;
import android.webkit.*;
import java.io.*;
import java.nio.charset.StandardCharsets;
import java.security.MessageDigest;
import java.util.*;
import java.util.concurrent.*;
import org.json.*;

/** 화면(assets/index.html)과 갤러리(MediaStore)를 잇는다. 영구 삭제와 인터넷 권한은 넣지 않는다. */
public class Main extends Activity {
  static final String HOST = "app.local";
  static final Uri IMG = MediaStore.Images.Media.getContentUri(MediaStore.VOLUME_EXTERNAL), VID = MediaStore.Video.Media.getContentUri(MediaStore.VOLUME_EXTERNAL), ALL = MediaStore.Files.getContentUri(MediaStore.VOLUME_EXTERNAL);
  final Set<Long> videos = ConcurrentHashMap.newKeySet();
  Uri uri(long id) { return ContentUris.withAppendedId(videos.contains(id) ? VID : IMG, id); }
  static final int BATCH = 1000;
  WebView web;
  final ExecutorService io = Executors.newSingleThreadExecutor();
  final ExecutorService pool = Executors.newFixedThreadPool(Math.max(2, Math.min(6, Runtime.getRuntime().availableProcessors() - 1)));
  volatile boolean stop;
  // 시스템 확인 창의 답을 기다리는 작업
  Deque<List<Uri>> queue = new ArrayDeque<>();
  String op; JSONObject moves; JSONArray doneIds = new JSONArray(); JSONArray failed = new JSONArray(); List<Uri> current; boolean busy;

  @Override public void onCreate(Bundle b) {
    super.onCreate(b);
    if ((getApplicationInfo().flags & android.content.pm.ApplicationInfo.FLAG_DEBUGGABLE) != 0) WebView.setWebContentsDebuggingEnabled(true); // 시험용 빌드에서만
    web = new WebView(this);
    web.setBackgroundColor(Color.WHITE);
    WebSettings s = web.getSettings();
    s.setJavaScriptEnabled(true); s.setDomStorageEnabled(true); s.setAllowFileAccess(false); s.setAllowContentAccess(false); s.setTextZoom(100);
    web.addJavascriptInterface(new Bridge(), "A");
    web.setWebChromeClient(new WebChromeClient());
    web.setWebViewClient(new WebViewClient() {
      @Override public WebResourceResponse shouldInterceptRequest(WebView v, WebResourceRequest r) { return serve(r.getUrl()); }
      @Override public boolean onRenderProcessGone(WebView v, RenderProcessGoneDetail d) { recreate(); return true; }
      @Override public boolean shouldOverrideUrlLoading(WebView v, WebResourceRequest r) { return !HOST.equals(r.getUrl().getHost()); }
    });
    setContentView(web);
    if (Build.VERSION.SDK_INT >= 35) web.setOnApplyWindowInsetsListener((v, in) -> { android.graphics.Insets i = in.getInsets(WindowInsets.Type.systemBars() | WindowInsets.Type.ime() | WindowInsets.Type.displayCutout()); ((View) v.getParent()).setPadding(i.left, i.top, i.right, i.bottom); return WindowInsets.CONSUMED; });
    web.loadUrl("https://" + HOST + "/index.html");
  }
  @Override protected void onResume() { super.onResume(); js("window.onAppResume&&onAppResume()"); }
  @Override public void onBackPressed() { web.evaluateJavascript("window.onBack?onBack():false", r -> { if (!"true".equals(r)) moveTaskToBack(true); }); }
  @Override protected void onDestroy() { stop = true; super.onDestroy(); io.shutdownNow(); pool.shutdownNow(); web.destroy(); }
  void js(String c) { runOnUiThread(() -> { if (web != null) web.evaluateJavascript(c, null); }); }
  void emit(String name, JSONObject o) { js("window.onNative&&onNative(" + JSONObject.quote(name) + "," + o + ")"); }

  // ---- 화면 파일과 사진 내주기 ----
  WebResourceResponse serve(Uri u) {
    if (!HOST.equals(u.getHost())) return new WebResourceResponse("text/plain", "utf-8", 403, "blocked", new HashMap<>(), new ByteArrayInputStream(new byte[0]));
    try {
      String p = u.getPath();
      if (p.equals("/api/list")) return res("application/json", new ByteArrayInputStream(list("1".equals(u.getQueryParameter("trashed"))).toString().getBytes(StandardCharsets.UTF_8)));
      if (p.startsWith("/thumb/") || p.startsWith("/view/")) {
        boolean t = p.startsWith("/thumb/");
        int px = t ? 320 : Math.min(1600, u.getQueryParameter("px") == null ? 1600 : Integer.parseInt(u.getQueryParameter("px")));
        Bitmap bm = getContentResolver().loadThumbnail(uri(Long.parseLong(u.getLastPathSegment())), new Size(px, px), null);
        ByteArrayOutputStream o = new ByteArrayOutputStream(); bm.compress(Bitmap.CompressFormat.JPEG, 85, o); bm.recycle();
        return res("image/jpeg", new ByteArrayInputStream(o.toByteArray()));
      }
      String f = p.substring(1);
      String m = f.endsWith(".html") ? "text/html" : f.endsWith(".js") ? "text/javascript" : f.endsWith(".json") ? "application/json" : "application/octet-stream";
      return res(m, getAssets().open(f));
    } catch (Throwable e) { return new WebResourceResponse("text/plain", "utf-8", 404, "none", new HashMap<>(), new ByteArrayInputStream(new byte[0])); }
  }
  WebResourceResponse res(String m, InputStream i) { Map<String, String> h = new HashMap<>(); h.put("Cache-Control", m.startsWith("image") ? "max-age=600" : "no-cache"); return new WebResourceResponse(m, m.startsWith("text") ? "utf-8" : null, 200, "OK", h, i); }

  // ---- 권한 ----
  boolean has(String p) { return checkSelfPermission(p) == PackageManager.PERMISSION_GRANTED; }
  String access() {
    if (Build.VERSION.SDK_INT < 33) return has(Manifest.permission.READ_EXTERNAL_STORAGE) ? "all" : "none";
    if (has("android.permission.READ_MEDIA_IMAGES") && has("android.permission.READ_MEDIA_VIDEO")) return "all";
    return Build.VERSION.SDK_INT >= 34 && has("android.permission.READ_MEDIA_VISUAL_USER_SELECTED") ? "part" : "none";
  }
  @Override public void onRequestPermissionsResult(int c, String[] p, int[] g) { js("onAppResume&&onAppResume()"); }

  // ---- 갤러리 읽기 ----
  Cursor rows(boolean trashed) {
    Bundle q = new Bundle();
    q.putInt(MediaStore.QUERY_ARG_MATCH_TRASHED, trashed ? MediaStore.MATCH_ONLY : MediaStore.MATCH_EXCLUDE);
    q.putString(ContentResolver.QUERY_ARG_SQL_SORT_ORDER, "_id DESC");
    q.putString(ContentResolver.QUERY_ARG_SQL_SELECTION, "media_type IN (1,3)");
    return getContentResolver().query(ALL, new String[]{"_id", "_display_name", "relative_path", "_size", "datetaken", "date_modified", "width", "height", "mime_type", "date_expires", "media_type", "duration"}, q, null);
  }
  JSONArray list(boolean trashed) throws JSONException {
    JSONArray a = new JSONArray();
    try (Cursor c = rows(trashed)) {
      while (c != null && c.moveToNext()) {
        long t = c.getLong(4), m = c.getLong(5) * 1000; boolean vid = c.getInt(10) == 3; if (vid) videos.add(c.getLong(0));
        a.put(new JSONArray().put(c.getLong(0)).put(c.getString(1)).put(c.getString(2) == null ? "" : c.getString(2)).put(c.getLong(3)).put(t > 0 ? t : m).put(t > 0 ? 1 : 0).put(c.getInt(6)).put(c.getInt(7)).put(c.getString(8)).put(m).put(c.getLong(9) * 1000).put(vid ? 1 : 0).put(c.getLong(11)));
      }
    }
    return a;
  }
  Object[] state(long id) { // {경로, 이름, 크기, 휴지통}
    Bundle q = new Bundle(); q.putInt(MediaStore.QUERY_ARG_MATCH_TRASHED, MediaStore.MATCH_INCLUDE);
    try (Cursor c = getContentResolver().query(uri(id), new String[]{"relative_path", "_display_name", "_size", "is_trashed"}, q, null)) {
      return c != null && c.moveToFirst() ? new Object[]{c.getString(0), c.getString(1), c.getLong(2), c.getInt(3)} : null;
    } catch (Throwable e) { return null; }
  }
  InputStream open(long id) throws IOException {
    Uri u = uri(id);
    if (has(Manifest.permission.ACCESS_MEDIA_LOCATION)) try { return getContentResolver().openInputStream(MediaStore.setRequireOriginal(u)); } catch (Throwable ignored) {}
    return getContentResolver().openInputStream(u);
  }
  String sha(long id) throws Exception {
    MessageDigest d = MessageDigest.getInstance("SHA-256"); byte[] b = new byte[1 << 16];
    try (InputStream i = open(id)) { int n; while ((n = i.read(b)) > 0) d.update(b, 0, n); }
    StringBuilder s = new StringBuilder(); for (byte x : d.digest()) s.append(String.format("%02x", x)); return s.toString();
  }
  /** 닮은 사진 비교용: 가로·세로 밝기 변화 128비트 + 4x4 색 + 선명도 */
  String look(long id) throws Exception {
    if (videos.contains(id)) return lookVideo(id);
    return sign(getContentResolver().loadThumbnail(uri(id), new Size(256, 256), null).copy(Bitmap.Config.ARGB_8888, false)) + "," + shot(id);
  }
  static final long[] AT = {0, 1000, 4000, 16000, 64000};
  /** 영상: 'V길이;화면;화면…'. 시작부터 같은 지점을 보므로 끝이 잘린 복사본도 비교된다. 못 읽은 지점은 '-' */
  String lookVideo(long id) {
    StringBuilder o = new StringBuilder(); long dur = 0; android.media.MediaMetadataRetriever r = new android.media.MediaMetadataRetriever();
    try (android.os.ParcelFileDescriptor fd = getContentResolver().openFileDescriptor(uri(id), "r")) {
      r.setDataSource(fd.getFileDescriptor());
      String d = r.extractMetadata(android.media.MediaMetadataRetriever.METADATA_KEY_DURATION); if (d != null) dur = Long.parseLong(d);
      for (long t : AT) { if (t > 0 && t > dur - 200) break; String s = "-";
        try { Bitmap b = r.getScaledFrameAtTime(t * 1000, android.media.MediaMetadataRetriever.OPTION_CLOSEST, 256, 256); if (b != null) s = sign(b.copy(Bitmap.Config.ARGB_8888, false)); } catch (Throwable ignored) {}
        o.append(';').append(s); }
    } catch (Throwable ignored) {} finally { try { r.release(); } catch (Throwable ignored) {} }
    return "V" + dur + (o.length() == 0 ? ";-" : o);
  }
  String sign(Bitmap t) {
    long h = 0, v = 0; int[] p = px(t, 9, 8), q = px(t, 8, 9), c = px(t, 4, 4), g = px(t, 128, 128);
    for (int y = 0; y < 8; y++) for (int x = 0; x < 8; x++) { h = h << 1 | (lum(p[y * 9 + x]) > lum(p[y * 9 + x + 1]) ? 1 : 0); v = v << 1 | (lum(q[y * 8 + x]) > lum(q[y * 8 + 8 + x]) ? 1 : 0); }
    double s = 0, s2 = 0; int n = 0;
    for (int y = 1; y < 127; y++) for (int x = 1; x < 127; x++) { int i = y * 128 + x; double l = 4 * lum(g[i]) - lum(g[i - 1]) - lum(g[i + 1]) - lum(g[i - 128]) - lum(g[i + 128]); s += l; s2 += l * l; n++; }
    StringBuilder o = new StringBuilder(String.format("%016x%016x,", h, v)); for (int k : c) o.append(String.format("%06x", k & 0xffffff));
    o.append(','); for (int k : px(t, 16, 16)) o.append(String.format("%02x", (int) lum(k)));
    t.recycle(); return o.append(',').append(Math.round(s2 / n - (s / n) * (s / n))).toString();
  }
  /** 사진 안에 적힌 촬영 시각. 시간대가 없으면 폰의 시간대로 본다. 안드로이드는 파일 날짜와 어긋나면 이 값을 버린다. */
  String shot(long id) {
    if (videos.contains(id)) return "";
    try (InputStream i = open(id)) { String d = new android.media.ExifInterface(i).getAttribute("DateTimeOriginal"); if (d == null || d.startsWith("0000")) return "";
      java.text.SimpleDateFormat f = new java.text.SimpleDateFormat("yyyy:MM:dd HH:mm:ss", Locale.US); long t = f.parse(d).getTime(); return t > 0 && t < System.currentTimeMillis() + 864e5 ? String.valueOf(t) : ""; } catch (Throwable e) { return ""; }
  }
  static double lum(int c) { return .299 * (c >> 16 & 255) + .587 * (c >> 8 & 255) + .114 * (c & 255); }
  static int[] px(Bitmap b, int w, int h) { // 영역 평균 축소
    int W = b.getWidth(), H = b.getHeight(); int[] a = new int[W * H], o = new int[w * h]; b.getPixels(a, 0, W, 0, 0, W, H);
    for (int y = 0; y < h; y++) for (int x = 0; x < w; x++) { int x0 = x * W / w, x1 = Math.max(x0 + 1, (x + 1) * W / w), y0 = y * H / h, y1 = Math.max(y0 + 1, (y + 1) * H / h); long r = 0, g = 0, bl = 0; int n = 0;
      for (int j = y0; j < Math.min(y1, H); j++) for (int i = x0; i < Math.min(x1, W); i++) { int c = a[j * W + i]; r += c >> 16 & 255; g += c >> 8 & 255; bl += c & 255; n++; }
      if (n > 0) o[y * w + x] = (int) (r / n) << 16 | (int) (g / n) << 8 | (int) (bl / n); }
    return o;
  }

  // ---- 저장 파일 ----
  File file(String n) { return new File(getFilesDir(), n.replaceAll("[^a-z0-9_.-]", "")); }
  synchronized void write(String n, String t) throws IOException { File f = file(n), x = new File(f.getPath() + ".tmp"); try (FileOutputStream o = new FileOutputStream(x)) { o.write(t.getBytes(StandardCharsets.UTF_8)); o.getFD().sync(); } if (!x.renameTo(f)) throw new IOException("save"); }
  synchronized String read(String n) { try (FileInputStream i = new FileInputStream(file(n))) { ByteArrayOutputStream o = new ByteArrayOutputStream(); byte[] b = new byte[1 << 16]; int k; while ((k = i.read(b)) > 0) o.write(b, 0, k); return new String(o.toByteArray(), StandardCharsets.UTF_8); } catch (IOException e) { return ""; } }

  // ---- 바꾸기: 휴지통, 복원, 이동 ----
  void begin(String kind, JSONArray ids, JSONObject mv) {
    if (busy) { emit("busy", new JSONObject()); return; }
    busy = true; op = kind; moves = mv; doneIds = new JSONArray(); failed = new JSONArray(); queue.clear();
    List<Uri> l = new ArrayList<>();
    for (int i = 0; i < ids.length(); i++) { long id = ids.optLong(i); if (state(id) == null) failed.put(id); else l.add(uri(id)); if (l.size() == BATCH) { queue.add(l); l = new ArrayList<>(); } }
    if (!l.isEmpty()) queue.add(l);
    runOnUiThread(this::next);
  }
  void next() {
    current = queue.poll();
    if (current == null) { finishOp(false); return; }
    try {
      PendingIntent p = op.equals("trash") ? MediaStore.createTrashRequest(getContentResolver(), current, true) : op.equals("restore") ? MediaStore.createTrashRequest(getContentResolver(), current, false) : MediaStore.createWriteRequest(getContentResolver(), current);
      startIntentSenderForResult(p.getIntentSender(), 7, null, 0, 0, 0);
    } catch (Throwable e) { for (Uri u : current) failed.put(ContentUris.parseId(u)); next(); }
  }
  @Override protected void onActivityResult(int rq, int rs, Intent d) {
    super.onActivityResult(rq, rs, d);
    if (rq != 7 || current == null) return;
    if (rs != RESULT_OK) { current = null; queue.clear(); finishOp(true); return; }
    final List<Uri> now = current;
    io.execute(() -> {
      for (Uri u : now) { long id = ContentUris.parseId(u); boolean ok = false;
        try {
          if (op.equals("move")) {
            JSONArray to = moves.getJSONArray(String.valueOf(id)); Object[] was = state(id);
            ContentValues v = new ContentValues(); v.put("relative_path", to.getString(0)); if (to.length() > 1) v.put("_display_name", to.getString(1));
            getContentResolver().update(u, v, null, null);
            Object[] is = state(id); ok = is != null && was != null && is[0].equals(to.getString(0)) && is[2].equals(was[2]);
          } else { Object[] is = state(id); ok = is != null && ((Integer) is[3] == 1) == op.equals("trash"); }
        } catch (Throwable ignored) {}
        if (ok) doneIds.put(id); else failed.put(id);
        if (doneIds.length() % 50 == 0) try { emit("opProgress", new JSONObject().put("n", doneIds.length())); } catch (JSONException ignored) {}
      }
      runOnUiThread(this::next);
    });
  }
  void finishOp(boolean cancelled) { try { JSONObject o = new JSONObject().put("op", op).put("done", doneIds).put("failed", failed).put("cancelled", cancelled); busy = false; current = null; emit("opDone", o); } catch (JSONException ignored) {} }

  class Bridge {
    @JavascriptInterface public String info() { try { return new JSONObject().put("access", access()).put("manage", Build.VERSION.SDK_INT >= 31 && MediaStore.canManageMedia(Main.this)).put("canManage", Build.VERSION.SDK_INT >= 31).put("sdk", Build.VERSION.SDK_INT).put("model", Build.MODEL).put("version", getPackageManager().getPackageInfo(getPackageName(), 0).versionName).toString(); } catch (Exception e) { return "{}"; } }
    @JavascriptInterface public void ask() { runOnUiThread(() -> requestPermissions(Build.VERSION.SDK_INT >= 34 ? new String[]{"android.permission.READ_MEDIA_IMAGES", "android.permission.READ_MEDIA_VIDEO", "android.permission.READ_MEDIA_VISUAL_USER_SELECTED", Manifest.permission.ACCESS_MEDIA_LOCATION} : Build.VERSION.SDK_INT == 33 ? new String[]{"android.permission.READ_MEDIA_IMAGES", "android.permission.READ_MEDIA_VIDEO", Manifest.permission.ACCESS_MEDIA_LOCATION} : new String[]{Manifest.permission.READ_EXTERNAL_STORAGE, Manifest.permission.ACCESS_MEDIA_LOCATION}, 1)); }
    @JavascriptInterface public void settings() { startActivity(new Intent(Settings.ACTION_APPLICATION_DETAILS_SETTINGS, Uri.parse("package:" + getPackageName()))); }
    @JavascriptInterface public void manage() { if (Build.VERSION.SDK_INT >= 31) startActivity(new Intent(Settings.ACTION_REQUEST_MANAGE_MEDIA, Uri.parse("package:" + getPackageName()))); }
    @JavascriptInterface public void stop() { stop = true; }
    /** kind: sha | look */
    @JavascriptInterface public void scan(String kind, String idsJson) {
      stop = false;
      new Thread(() -> { try {
        JSONArray ids = new JSONArray(idsJson); int n = ids.length(); List<Future<String>> f = new ArrayList<>(); JSONObject out = new JSONObject(); int sent = 0;
        for (int i = 0; i < n; i++) { long id = ids.getLong(i); f.add(pool.submit(() -> { if (stop) return null; try { return kind.equals("sha") ? sha(id) : look(id); } catch (Throwable e) { return ""; } })); }
        for (int i = 0; i < n; i++) { String r = f.get(i).get(); if (r != null) out.put(ids.getString(i), r); if (++sent % 40 == 0 || i == n - 1) { emit("scan", new JSONObject().put("kind", kind).put("n", i + 1).put("of", n).put("r", out)); out = new JSONObject(); } }
        emit("scanDone", new JSONObject().put("kind", kind).put("stopped", stop));
      } catch (Throwable e) { js("onNative('scanDone',{kind:'" + kind + "',stopped:true})"); } }).start();
    }
    @JavascriptInterface public void trash(String ids) { io.execute(() -> { try { begin("trash", new JSONArray(ids), null); } catch (JSONException ignored) {} }); }
    @JavascriptInterface public void restore(String ids) { io.execute(() -> { try { begin("restore", new JSONArray(ids), null); } catch (JSONException ignored) {} }); }
    /** {"id":["Pictures/…/", "이름(선택)"]} */
    @JavascriptInterface public void move(String map) { io.execute(() -> { try { JSONObject m = new JSONObject(map); JSONArray a = new JSONArray(); for (Iterator<String> k = m.keys(); k.hasNext(); ) a.put(Long.parseLong(k.next())); begin("move", a, m); } catch (JSONException ignored) {} }); }
    @JavascriptInterface public String states(String ids) { try { JSONArray a = new JSONArray(ids); JSONObject o = new JSONObject(); for (int i = 0; i < a.length(); i++) { Object[] s = state(a.getLong(i)); if (s != null) o.put(a.getString(i), new JSONArray().put(s[0]).put(s[1]).put(s[2]).put(s[3])); } return o.toString(); } catch (JSONException e) { return "{}"; } }
    @JavascriptInterface public boolean save(String n, String t) { try { write(n, t); return true; } catch (IOException e) { return false; } }
    @JavascriptInterface public String get(String n) { return read(n); }
    @JavascriptInterface public void awake(boolean on) { runOnUiThread(() -> { if (on) getWindow().addFlags(WindowManager.LayoutParams.FLAG_KEEP_SCREEN_ON); else getWindow().clearFlags(WindowManager.LayoutParams.FLAG_KEEP_SCREEN_ON); }); }
    @JavascriptInterface public void play(String id) { runOnUiThread(() -> { try { startActivity(new Intent(Intent.ACTION_VIEW).setDataAndType(uri(Long.parseLong(id)), videos.contains(Long.parseLong(id)) ? "video/*" : "image/*").addFlags(Intent.FLAG_GRANT_READ_URI_PERMISSION)); } catch (Throwable ignored) {} }); }
    @JavascriptInterface public void copy(String t) { runOnUiThread(() -> ((ClipboardManager) getSystemService(CLIPBOARD_SERVICE)).setPrimaryClip(ClipData.newPlainText("진단", t))); }
  }
}
