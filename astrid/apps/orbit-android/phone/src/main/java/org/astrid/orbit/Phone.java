package org.astrid.orbit;

import android.Manifest;
import android.app.*;
import android.content.*;
import android.content.pm.*;
import android.graphics.Color;
import android.media.*;
import android.net.*;
import android.os.*;
import android.provider.*;
import android.view.*;
import android.widget.*;
import java.io.*;
import java.util.*;
import org.json.*;

public class Phone extends Activity {
  static volatile boolean front = false;
  Stock db; PhoneVoice voice; PhoneDrill drill; PhoneRecords records;
  String tab = "Устройство";
  LinearLayout root, body;
  TextView rec, signal; ImageView face; String lastFace="",faceReceipt=""; long faceUntil=0; boolean micApproval=false;
  Handler handler = new Handler(Looper.getMainLooper());
  Runnable tick =
      new Runnable() {
        public void run() {
          if (rec != null)
            rec.setText(
                Capture.current == null
                    ? ("Запись не идёт" + (Capture.reason.isEmpty() ? "" : " · " + Capture.reason))
                    : ((Capture.paused ? "Ⅱ " : "● REC  ")
                        + String.format(
                            Locale.ROOT,
                            "%02d:%02d",
                            Capture.ms() / 60000,
                            (Capture.ms() / 1000) % 60)));
          if (signal != null)
            signal.setText(
                Capture.current == null ? "Источник остановлен" : "Пик сигнала: " + Capture.peak);
          updateFace();
          handler.postDelayed(this, 500);
        }
      };
  File exporting;
  String parent;
  long stamp;

  int dp(int n) {
    return Math.round(getResources().getDisplayMetrics().density * n);
  }

  TextView text(String s, int size) {
    TextView v = new TextView(this);
    v.setText(s);
    v.setTextSize(size);
    v.setTextColor(Color.WHITE);
    v.setPadding(0, dp(6), 0, dp(4));
    return v;
  }

  void note(String s) {
    Toast.makeText(this, s, Toast.LENGTH_LONG).show();
  }

  void btn(LinearLayout l, String s, Runnable a) {
    Button b = new Button(this);
    b.setText(s);
    b.setAllCaps(false);
    b.setOnClickListener(v -> a.run());
    l.addView(b);
  }

  public void onCreate(Bundle b) {
    super.onCreate(b);
    db = new Stock(this);
    if (Capture.current == null) db.recover();
    Capture.channels(this);
    voice=new PhoneVoice(this);drill=new PhoneDrill(this);records=new PhoneRecords(this);OrbitNotice.channels(this);
    render();
  }

  protected void onResume() {
    super.onResume();
    front = true;
    if(voice!=null)voice.resume();
    handler.post(tick);
  }

  protected void onPause() {
    front = false; if(voice!=null)voice.pause(); updateFace();
    handler.removeCallbacks(tick);
    super.onPause();
  }

  protected void onDestroy() {
    if(voice!=null)voice.destroy();if(records!=null)records.destroy();db.close();
    super.onDestroy();
  }

  void edit(String title, java.util.function.Consumer<String> save) {
    EditText e = new EditText(this);
    e.setMaxLines(6);
    new AlertDialog.Builder(this)
        .setTitle(title)
        .setView(e)
        .setPositiveButton(
            "Сохранить",
            (d, i) -> {
              String s = e.getText().toString().trim();
              if (!s.isEmpty()) {
                save.accept(s);
                render();
              }
            })
        .setNegativeButton("Отмена", null)
        .show();
  }

  void command(String op) {
    Intent i = new Intent(this, Capture.class).setAction(op);
    if (op.equals("start")) {
      if (checkSelfPermission(Manifest.permission.RECORD_AUDIO)
          != PackageManager.PERMISSION_GRANTED) {
        micApproval=true; updateFace(); requestPermissions(new String[] {Manifest.permission.RECORD_AUDIO}, 10);
        return;
      }
      startForegroundService(i);
    } else if (Capture.current != null) startService(i);
    handler.postDelayed(this::render, 350);
  }

  public void onRequestPermissionsResult(int req, String[] ps, int[] res) {
    super.onRequestPermissionsResult(req, ps, res); if(req==10){micApproval=false;updateFace();}
    if(req==41){if(voice!=null)voice.permissionResult(res.length>0&&res[0]==PackageManager.PERMISSION_GRANTED);return;}
    if (req == 10 && res.length > 0 && res[0] == PackageManager.PERMISSION_GRANTED)
      command("start");
    else if (req == 10) {presence("angry");note("Доступ к микрофону не предоставлен");}
    else if (req == 31 && res.length > 0 && res[0] == PackageManager.PERMISSION_GRANTED)
      calendarConsent();
  }

  void presence(String state){if(!MascotState.STATES.contains(state))return;faceReceipt=state;faceUntil=SystemClock.elapsedRealtime()+2600;updateFace();handler.postDelayed(this::updateFace,2630);}
  void updateFace(){ if(face==null)return; String state=MascotState.select(front,(Capture.current!=null&&!Capture.paused)||(voice!=null&&voice.listening),voice!=null&&voice.offline,voice!=null&&voice.busy,micApproval||(voice!=null&&voice.approval),!Capture.reason.isEmpty()||(voice!=null&&voice.error),Capture.current!=null&&Capture.paused,voice!=null&&voice.hasPending()&&!voice.busy,voice!=null&&voice.searching,faceUntil>SystemClock.elapsedRealtime()?faceReceipt:""); if(state.equals(lastFace))return;lastFace=state;face.setImageResource(getResources().getIdentifier("pixel_"+state,"drawable",getPackageName()));face.setContentDescription("Pixel Mini · "+MascotState.title(state)); }

  void render() {
    signal = null;
    root = new LinearLayout(this);
    root.setOrientation(1);
    root.setPadding(dp(16), dp(10), dp(16), dp(7));
    root.setBackgroundColor(Color.rgb(17, 18, 19));
    if (Build.VERSION.SDK_INT >= 30)
      root.setOnApplyWindowInsetsListener(
          (v, i) -> {
            android.graphics.Insets a = i.getInsets(WindowInsets.Type.systemBars());
            v.setPadding(a.left + dp(16), a.top + dp(8), a.right + dp(16), a.bottom + dp(8));
            return i;
          });
    setContentView(root);
    LinearLayout header=new LinearLayout(this);header.setGravity(Gravity.CENTER_VERTICAL);header.addView(text("A S T R I D   /   O R B I T",12), new LinearLayout.LayoutParams(0,-2,1));face=new ImageView(this);face.setScaleType(ImageView.ScaleType.FIT_CENTER);face.setOnClickListener(v->presence("wink"));header.addView(face,new LinearLayout.LayoutParams(dp(54),dp(45)));root.addView(header);lastFace="";updateFace();
    root.addView(text(tab, 29));
    ScrollView sc = new ScrollView(this);
    root.addView(sc, new LinearLayout.LayoutParams(-1, 0, 1));
    body = new LinearLayout(this);
    body.setOrientation(1);
    sc.addView(body);
    if (tab.equals("Устройство")) device();
    else if (tab.equals("История")) items(null);
    else if(tab.equals("Учёба")){drill.display();}
    else if (tab.equals("Память")) {
      btn(
          body,
          "Запомнить мысль",
          () -> edit("Мысль", s -> db.add("Note", s, "", null, 0, null, "local")));
      items("Note");
    } else if (tab.equals("Органайзер")) {
      btn(body,"Выбранные записи ПК · ORBIT",()->records.open());
      btn(
          body,
          "Новое поручение",
          () -> edit("Поручение", s -> db.add("Task", s, "", null, 0, null, "open")));
      btn(
          body,
          "Событие в календаре телефона",
          () -> {
            try {
              startActivity(
                  new Intent(Intent.ACTION_INSERT).setData(CalendarContract.Events.CONTENT_URI));
            } catch (Exception x) {
              note("Календарь не установлен");
            }
          });
      btn(body, "Выбрать календарь расписания для часов", this::calendarConsent);
      btn(
          body,
          "Не показывать расписание часам",
          () -> {
            getSharedPreferences("prefs", 0).edit().remove("watchCalendarId").apply();
            note("Расписание убрано");
          });
      items("Task");
    } else {
      if(voice!=null)voice.display();
      android.widget.ImageView pic = new android.widget.ImageView(this);
      pic.setImageResource(R.drawable.pixel_mini_idle);
      pic.setContentDescription("Pixel Mini");
      body.addView(pic, new LinearLayout.LayoutParams(-1, dp(100)));
      btn(
          body,
          "Открыть сопряжённый ASTRID",
          () -> {
            String url = getPreferences(0).getString("remote", "");
            if (url.isEmpty()) {
              remote();
              return;
            }
            try {
              startActivity(new Intent(Intent.ACTION_VIEW, Uri.parse(url)));
            } catch (Exception e) {
              note("Нет приложения для HTTPS");
            }
          });
      btn(body, "Адрес рабочего пространства", this::remote);
      btn(body, "Получить выбранный файл с ПК", () -> pair(null));
      body.addView(
          text(
              "Используется вход на вашем HTTPS-сервере. Приложение не хранит ключи и не открывает"
                  + " порт ПК.",
              15));
    }
    rec = text("", 17);
    root.addView(rec);
    rec.setOnClickListener(
        v -> {
          tab = "Устройство";
          render();
        });
    HorizontalScrollView nav = new HorizontalScrollView(this);
    LinearLayout bar = new LinearLayout(this);
    nav.addView(bar);
    root.addView(nav);
    for (String t : new String[] {"Устройство", "История", "ASTRID", "Память", "Органайзер", "Учёба"})
      btn(
          bar,
          t,
          () -> {
            tab = t;
            render();
          });
  }

  long lastUp = -10000;
  Runnable pendingToggle;

  public boolean dispatchKeyEvent(KeyEvent e) {
    int k = e.getKeyCode();
    if (!front
        || !getSharedPreferences("prefs", 0).getBoolean("pin", false)
        || (k != KeyEvent.KEYCODE_HEADSETPHOOK && k != KeyEvent.KEYCODE_MEDIA_PLAY_PAUSE))
      return super.dispatchKeyEvent(e);
    if (e.getAction() != KeyEvent.ACTION_UP) return true;
    long now = e.getEventTime(), gap = Math.max(0, now - lastUp);
    lastUp = now;
    String gesture = PinMath.gesture(Math.max(0, now - e.getDownTime()), gap);
    if (pendingToggle != null) handler.removeCallbacks(pendingToggle);
    if (gesture.equals("voice")) {
      try {
        startActivityForResult(
            new Intent(android.speech.RecognizerIntent.ACTION_RECOGNIZE_SPEECH)
                .putExtra(
                    android.speech.RecognizerIntent.EXTRA_LANGUAGE_MODEL,
                    android.speech.RecognizerIntent.LANGUAGE_MODEL_FREE_FORM),
            24);
      } catch (Exception ex) {
        note("Системная диктовка недоступна");
      }
    } else if (gesture.equals("mark")) {
      if (Capture.current != null) command("mark");
      else note("Нет активной записи для отметки");
    } else {
      pendingToggle =
          () -> {
            if (front) command(Capture.current == null ? "start" : "stop");
          };
      handler.postDelayed(pendingToggle, 340);
    }
    return true;
  }

  void wol() {
    EditText ip = new EditText(this), mac = new EditText(this);
    ip.setHint("Адрес в локальной сети");
    mac.setHint("MAC сетевой карты ПК");
    LinearLayout v = new LinearLayout(this);
    v.setOrientation(1);
    v.addView(ip);
    v.addView(mac);
    new AlertDialog.Builder(this)
        .setTitle("Разбудить свой ПК по LAN")
        .setMessage(
            "Отправить один magic packet на UDP 9? Без настройки BIOS и локальной сети ПК может не"
                + " включиться.")
        .setView(v)
        .setNegativeButton("Отмена", null)
        .setPositiveButton(
            "Отправить",
            (d, w) -> {
              try {
                byte[] target = PinMath.lanAddress(ip.getText().toString().trim()),
                    bytes = PinMath.magicPacket(mac.getText().toString().trim());
                new Thread(
                        () -> {
                          try (java.net.DatagramSocket sock = new java.net.DatagramSocket()) {
                            sock.setBroadcast(true);
                            sock.send(
                                new java.net.DatagramPacket(
                                    bytes,
                                    bytes.length,
                                    java.net.InetAddress.getByAddress(target),
                                    9));
                            runOnUiThread(
                                () -> note("Пакет отправлен. Включение ПК не подтверждено."));
                          } catch (Exception ex) {
                            runOnUiThread(() -> note("Сеть недоступна"));
                          }
                        })
                    .start();
              } catch (IllegalArgumentException ex) {
                note("Проверьте локальный IPv4 и MAC");
              }
            })
        .show();
  }

  void remote() {
    edit(
        "Адрес ASTRID (HTTPS)",
        s -> {
          Uri u = Uri.parse(s);
          if (!"https".equals(u.getScheme()) || u.getHost() == null || u.getUserInfo() != null) {
            note("Нужен HTTPS-адрес без логина в ссылке");
            return;
          }
          getPreferences(0).edit().putString("remote", s).apply();
        });
  }

  void device() {
    body.addView(text("Уведомления по событиям",18));for(int i=0;i<OrbitNotice.IDS.length;i++){String key=OrbitNotice.IDS[i];CheckBox opt=new CheckBox(this);opt.setText(OrbitNotice.TITLES[i]);opt.setTextColor(Color.WHITE);opt.setChecked(getSharedPreferences("prefs",0).getBoolean("notify-"+key,"tasks".equals(key)));opt.setOnCheckedChangeListener((v,checked)->{getSharedPreferences("prefs",0).edit().putBoolean("notify-"+key,checked).apply();if(checked&&Build.VERSION.SDK_INT>=33&&checkSelfPermission(Manifest.permission.POST_NOTIFICATIONS)!=PackageManager.PERMISSION_GRANTED)requestPermissions(new String[]{Manifest.permission.POST_NOTIFICATIONS},43);});body.addView(opt);}body.addView(text("Только локальные реальные события. Удалённые push-уведомления без сопряжённого сеанса не обещаются.",13));
    btn(body, "Wake-on-LAN", this::wol);
    CheckBox pin = new CheckBox(this);
    pin.setText("Кнопка петлички (если ОС передаёт событие)");
    pin.setChecked(getSharedPreferences("prefs", 0).getBoolean("pin", false));
    pin.setOnCheckedChangeListener(
        (vv, on) -> getSharedPreferences("prefs", 0).edit().putBoolean("pin", on).apply());
    body.addView(pin);
    body.addView(text("Источники звука", 18));
    AudioManager a = getSystemService(AudioManager.class);
    for (AudioDeviceInfo d : a.getDevices(AudioManager.GET_DEVICES_INPUTS))
      btn(
          body,
          (d.getId() == getSharedPreferences("prefs", 0).getInt("mic", -1) ? "● " : "")
              + d.getProductName()
              + " · "
              + d.getType(),
          () -> {
            getSharedPreferences("prefs", 0).edit().putInt("mic", d.getId()).apply();
            render();
          });
    btn(
        body,
        "Системный микрофон",
        () -> {
          getSharedPreferences("prefs", 0).edit().remove("mic").apply();
          render();
        });
    if (Capture.current != null) {
      signal = text("Пик сигнала: " + Capture.peak, 14);
      body.addView(signal);
    }
    body.addView(text("Заряд петлички: нет телеметрии", 14));
    btn(
        body,
        Capture.current == null ? "Начать запись" : "Завершить запись",
        () -> command(Capture.current == null ? "start" : "stop"));
    if (Capture.current != null) {
      btn(
          body,
          Capture.paused ? "Продолжить" : "Пауза",
          () -> command(Capture.paused ? "resume" : "pause"));
      btn(body, "Отметка времени", () -> command("mark"));
      btn(
          body,
          "Фото к фрагменту",
          () -> {
            parent = Capture.current;
            stamp = Capture.ms();
            startActivityForResult(
                new Intent(Intent.ACTION_OPEN_DOCUMENT)
                    .setType("image/*")
                    .addCategory(Intent.CATEGORY_OPENABLE),
                21);
          });
    }
    CheckBox w = new CheckBox(this);
    w.setText("Разрешить команды моих часов");
    w.setChecked(getSharedPreferences("prefs", 0).getBoolean("watch", false));
    w.setOnCheckedChangeListener(
        (v, on) -> {getSharedPreferences("prefs", 0).edit().putBoolean("watch", on).apply();presence(on?"love":"shy");});
    body.addView(w);
    if (Build.VERSION.SDK_INT >= 33
        && checkSelfPermission(Manifest.permission.POST_NOTIFICATIONS)
            != PackageManager.PERMISSION_GRANTED)
      btn(
          body,
          "Разрешить уведомления",
          () -> requestPermissions(new String[] {Manifest.permission.POST_NOTIFICATIONS}, 11));
  }

  void remind(JSONObject task) {
    java.util.Calendar at = java.util.Calendar.getInstance();
    at.add(java.util.Calendar.MINUTE, 30);
    new DatePickerDialog(
            this,
            (d, y, m, day) -> {
              at.set(y, m, day);
              new TimePickerDialog(
                      this,
                      (t, h, min) -> {
                        at.set(java.util.Calendar.HOUR_OF_DAY, h);
                        at.set(java.util.Calendar.MINUTE, min);
                        at.set(java.util.Calendar.SECOND, 0);
                        at.set(java.util.Calendar.MILLISECOND, 0);
                        long when = at.getTimeInMillis();
                        try {
                          Remind.schedule(this, task.optString("id"), when);
                          db.state(task.optString("id"), "open", when);
                          note("Сохранено. Android может доставить чуть позже выбранного времени.");
                          render();
                        } catch (RuntimeException e) {
                          note(e.getMessage());
                        }
                      },
                      at.get(java.util.Calendar.HOUR_OF_DAY),
                      at.get(java.util.Calendar.MINUTE),
                      true)
                  .show();
            },
            at.get(java.util.Calendar.YEAR),
            at.get(java.util.Calendar.MONTH),
            at.get(java.util.Calendar.DAY_OF_MONTH))
        .show();
  }

  void calendarConsent() {
    if (checkSelfPermission(Manifest.permission.READ_CALENDAR)
        != PackageManager.PERMISSION_GRANTED) {
      new AlertDialog.Builder(this)
          .setTitle("Показать ближайшее занятие на часах?")
          .setMessage(
              "После разрешения вы сами выберете один календарь. На часы пойдут только время и"
                  + " название ближайшего непомеченного личным события.")
          .setPositiveButton(
              "Выбрать",
              (d, x) -> requestPermissions(new String[] {Manifest.permission.READ_CALENDAR}, 31))
          .setNegativeButton("Отмена", null)
          .show();
      return;
    }
    java.util.ArrayList<String> names = new java.util.ArrayList<>();
    java.util.ArrayList<Long> ids = new java.util.ArrayList<>();
    try (android.database.Cursor cur =
        getContentResolver()
            .query(
                CalendarContract.Calendars.CONTENT_URI,
                new String[] {
                  CalendarContract.Calendars._ID, CalendarContract.Calendars.CALENDAR_DISPLAY_NAME
                },
                CalendarContract.Calendars.VISIBLE + "=1",
                null,
                null)) {
      if (cur != null)
        while (cur.moveToNext()) {
          ids.add(cur.getLong(0));
          names.add(cur.getString(1));
        }
    } catch (RuntimeException e) {
      note("Список календарей недоступен");
      return;
    }
    if (ids.isEmpty()) {
      note("Нет видимых календарей");
      return;
    }
    new AlertDialog.Builder(this)
        .setTitle("Разрешённый календарь")
        .setItems(
            names.toArray(new String[0]),
            (d, n) -> {
              getSharedPreferences("prefs", 0)
                  .edit()
                  .putLong("watchCalendarId", ids.get(n))
                  .apply();
              note("Для часов выбран календарь: " + names.get(n));
            })
        .show();
  }

  static String nextClass(Context c) {
    long id = c.getSharedPreferences("prefs", 0).getLong("watchCalendarId", -1);
    if (id < 0
        || c.checkSelfPermission(Manifest.permission.READ_CALENDAR)
            != PackageManager.PERMISSION_GRANTED)
      return "Сначала выберите календарь в Органайзере телефона";
    long now = System.currentTimeMillis();
    android.net.Uri.Builder b = CalendarContract.Instances.CONTENT_URI.buildUpon();
    ContentUris.appendId(b, now);
    ContentUris.appendId(b, now + 14L * 86400000L);
    String[] cols = {CalendarContract.Instances.TITLE, CalendarContract.Instances.BEGIN};
    try (android.database.Cursor q =
        c.getContentResolver()
            .query(
                b.build(),
                cols,
                "calendar_id=? AND accessLevel NOT IN (?,?) AND begin>=?",
                new String[] {
                  Long.toString(id),
                  Integer.toString(CalendarContract.Events.ACCESS_PRIVATE),
                  Integer.toString(CalendarContract.Events.ACCESS_CONFIDENTIAL),
                  Long.toString(now)
                },
                CalendarContract.Instances.BEGIN + " ASC")) {
      if (q != null && q.moveToFirst())
        return android.text.format.DateFormat.format("dd.MM HH:mm", q.getLong(1))
            + " · "
            + q.getString(0);
    } catch (RuntimeException ignored) {
      return "Выбранный календарь недоступен";
    }
    return "В ближайшие две недели занятий нет";
  }

  void pair(JSONObject recording) {
    final EditText site = new EditText(this), key = new EditText(this);
    site.setSingleLine(true);
    site.setHint("https://имя-вашего-ПК:9448");
    site.setText(getPreferences(0).getString("inbox", ""));
    key.setSingleLine(true);
    key.setInputType(
        android.text.InputType.TYPE_CLASS_TEXT
            | android.text.InputType.TYPE_TEXT_VARIATION_PASSWORD);
    key.setHint("Одноразовый код с экрана ПК");
    LinearLayout l = new LinearLayout(this);
    l.setOrientation(1);
    l.addView(site);
    l.addView(key);
    new AlertDialog.Builder(this)
        .setTitle(recording == null ? "Получить выбранный файл?" : "Передать запись на свой ПК?")
        .setMessage(
            recording == null
                ? "Получается только файл, явно открытый владельцем ПК."
                : "На указанный ПК будут переданы аудио, все отметки и фото только этой записи: "
                    + recording.optString("title"))
        .setView(l)
        .setNegativeButton("Отмена", null)
        .setPositiveButton(
            recording == null ? "Получить" : "Передать",
            (dialog, index) -> {
              final String url = site.getText().toString().trim();
              final OrbitTransfer session;
              try {
                session = new OrbitTransfer(url, key.getText().toString().trim());
              } catch (Exception e) {
                note(e.getMessage());
                return;
              }
              key.getText().clear();
              getPreferences(0).edit().putString("inbox", url).apply();
              final JSONArray marks =
                  recording == null ? null : db.recordingMarks(recording.optString("id"));
              note("Подключаюсь к выбранному ПК…");
              new Thread(
                      () -> {
                        try {
                          if (recording != null) {
                            JSONObject receipt =
                                session.push(getApplicationContext(), recording, marks);
                            try (Stock persistent = new Stock(getApplicationContext())) {
                              persistent.state(
                                  recording.getString("id"), "synced", recording.getLong("ms"));
                            }
                            runOnUiThread(
                                () -> {
                                  if (!isDestroyed()) {
                                    note(
                                        "ПК проверил оригинал: "
                                            + receipt.optLong("size")
                                            + " байт");
                                    render();
                                  }
                                });
                          } else {
                            File f = session.receive(getApplicationContext());
                            runOnUiThread(
                                () -> {
                                  if (isDestroyed()) {
                                    f.delete();
                                    return;
                                  }
                                  exporting = f;
                                  startActivityForResult(
                                      new Intent(Intent.ACTION_CREATE_DOCUMENT)
                                          .setType("application/octet-stream")
                                          .putExtra(Intent.EXTRA_TITLE, "ASTRID-share.bin"),
                                      22);
                                });
                          }
                        } catch (Exception e) {
                          runOnUiThread(
                              () -> {
                                if (!isDestroyed()) note("Перенос не завершён: " + e.getMessage());
                              });
                        }
                      })
                  .start();
            })
        .show();
  }

  void items(String kind) {
    JSONArray arr = db.list(kind);
    if (arr.length() == 0) body.addView(text("Пока нет записей", 16));
    for (int i = 0; i < arr.length(); i++) {
      JSONObject o = arr.optJSONObject(i);
      String k = o.optString("kind"), f = o.optString("file");
      body.addView(text(o.optString("title") + " · " + o.optString("state"), 17));
      if (!o.optString("body").isEmpty()) body.addView(text(o.optString("body"), 14));
      if (k.equals("Task") && !"done".equals(o.optString("state"))) {
        btn(body, "Напомнить: " + o.optString("title"), () -> remind(o));
        if (o.optLong("ms") > 0)
          body.addView(
              text(
                  "Напоминание: "
                      + android.text.format.DateFormat.format("dd.MM HH:mm", o.optLong("ms")),
                  14));
      }
      if (k.equals("Bookmark") || k.equals("Photo"))
        body.addView(text("Отметка " + o.optLong("ms") / 1000 + " с", 13));
      if (k.equals("Recording") && !o.optString("state").equals("capturing"))
        btn(body, "На мой ПК: " + o.optString("title"), () -> pair(o));
      if (!f.isEmpty())
        btn(
            body,
            "Сохранить копию",
            () -> {
              exporting = new File(getFilesDir(), f);
              startActivityForResult(
                  new Intent(Intent.ACTION_CREATE_DOCUMENT)
                      .setType(k.equals("Recording") ? "audio/mp4" : "application/octet-stream")
                      .putExtra(Intent.EXTRA_TITLE, f),
                  22);
            });
      if (k.equals("Task") && !"done".equals(o.optString("state")))
        btn(
            body,
            "Выполнено",
            () -> {
              Remind.cancel(this, o.optString("id"));
              db.state(o.optString("id"), "done", 0);
              render();
            });
    }
  }

  protected void onActivityResult(int code, int result, Intent data) {
    super.onActivityResult(code, result, data);
    if (result != RESULT_OK || data == null) return;
    if (code == 24) {
      java.util.ArrayList<String> qq =
          data.getStringArrayListExtra(android.speech.RecognizerIntent.EXTRA_RESULTS);
      if (qq != null && !qq.isEmpty())
        new AlertDialog.Builder(this)
            .setTitle("Сохранить голосовую мысль?")
            .setMessage(qq.get(0))
            .setPositiveButton(
                "Сохранить",
                (d, w) -> {
                  db.add("Note", "Голосовая мысль", qq.get(0), null, 0, null, "local");
                  render();
                })
            .setNegativeButton("Отмена", null)
            .show();
      return;
    }
    if (data.getData() == null) return;
    if(code==42){drill.importFile(data.getData());return;}
    Uri uri = data.getData();
    try {
      if (code == 22 && exporting != null) {
        try (InputStream in = new FileInputStream(exporting);
            OutputStream out = getContentResolver().openOutputStream(uri)) {
          copy(in, out, Long.MAX_VALUE);
        }
        note("Копия сохранена");
      }
      if (code == 21 && parent != null) {
        File photo = new File(getFilesDir(), "photo-" + UUID.randomUUID());
        try (InputStream in = getContentResolver().openInputStream(uri);
            OutputStream out = new FileOutputStream(photo)) {
          copy(in, out, 24L * 1024 * 1024);
        } catch (Exception e) {
          photo.delete();
          throw e;
        }
        db.add("Photo", "Фото к записи", "", parent, stamp, photo.getName(), "local");
        note("Фото привязано к моменту выбора");
      }
    } catch (Exception e) {
      note("Не сохранено: " + e.getMessage());
    }
    render();
  }

  static void copy(InputStream in, OutputStream out, long max) throws IOException {
    if (in == null || out == null) throw new IOException("Оригинал недоступен");
    byte[] b = new byte[32768];
    long count = 0;
    for (int n; (n = in.read(b)) != -1; ) {
      count += n;
      if (count > max) throw new IOException("Слишком большой файл");
      out.write(b, 0, n);
    }
  }
}
