package org.astrid.orbit;

import android.app.*;
import android.content.*;
import android.media.*;
import android.os.*;
import java.io.*;
import java.util.UUID;

public class Capture extends Service {
  static volatile String current = null, reason = "";
  static volatile long start = 0, held = 0;
  static volatile boolean paused = false;
  static volatile int peak = 0;
  Handler meter = new Handler(Looper.getMainLooper());
  Runnable poll =
      new Runnable() {
        public void run() {
          if (recorder != null)
            try {
              peak = recorder.getMaxAmplitude();
            } catch (RuntimeException ignored) {
            }
          meter.postDelayed(this, 450);
        }
      };
  int selectedDevice = -1;
  AudioDeviceCallback disconnect =
      new AudioDeviceCallback() {
        @Override
        public void onAudioDevicesRemoved(AudioDeviceInfo[] old) {
          if (current == null || selectedDevice < 0) return;
          for (AudioDeviceInfo d : old)
            if (d.getId() == selectedDevice) {
              reason =
                  "Выбранный микрофон отключён; исходник сохранён. Выберите другой микрофон"
                      + " вручную.";
              finish("interrupted");
              return;
            }
        }
      };
  MediaRecorder recorder;
  Stock db;
  File file;

  static long ms() {
    return current == null
        ? 0
        : held + (paused ? 0 : Math.max(0, SystemClock.elapsedRealtime() - start));
  }

  public IBinder onBind(Intent i) {
    return null;
  }

  public void onCreate() {
    super.onCreate();
    db = new Stock(this);
    db.recover();
    channels(this);
    getSystemService(AudioManager.class).registerAudioDeviceCallback(disconnect, meter);
  }

  static void channels(Context ctx) {
    NotificationManager n = ctx.getSystemService(NotificationManager.class);
    n.createNotificationChannel(
        new NotificationChannel("rec", "Запись и управление", NotificationManager.IMPORTANCE_LOW));
    n.createNotificationChannel(
        new NotificationChannel("ask", "Запрос часов", NotificationManager.IMPORTANCE_DEFAULT));
  }

  static PendingIntent open(Context c) {
    return PendingIntent.getActivity(
        c,
        3,
        new Intent(c, Phone.class).setFlags(Intent.FLAG_ACTIVITY_SINGLE_TOP),
        PendingIntent.FLAG_IMMUTABLE | PendingIntent.FLAG_UPDATE_CURRENT);
  }

  Notification showRec() {
    return new Notification.Builder(this, "rec")
        .setSmallIcon(android.R.drawable.ic_btn_speak_now)
        .setContentTitle(paused ? "ASTRID · пауза" : "ASTRID · запись")
        .setContentText("Открыть управление записью")
        .setOngoing(true)
        .setContentIntent(open(this))
        .addAction(
            new Notification.Action.Builder(
                    null,
                    "Завершить",
                    PendingIntent.getService(
                        this,
                        4,
                        new Intent(this, Capture.class).setAction("stop"),
                        PendingIntent.FLAG_IMMUTABLE))
                .build())
        .build();
  }

  public int onStartCommand(Intent i, int flags, int seq) {
    String op = i == null ? "" : i.getAction();
    try {
      if ("start".equals(op) && current == null) {
        startForeground(73, showRec());
        file = new File(getFilesDir(), "audio-" + UUID.randomUUID() + ".m4a");
        recorder = Build.VERSION.SDK_INT >= 31 ? new MediaRecorder(this) : new MediaRecorder();
        recorder.setAudioSource(MediaRecorder.AudioSource.MIC);
        int pref = getSharedPreferences("prefs", 0).getInt("mic", -1);
        selectedDevice = pref;
        if (pref != -1) {
          AudioDeviceInfo selected = null;
          for (AudioDeviceInfo d :
              getSystemService(AudioManager.class).getDevices(AudioManager.GET_DEVICES_INPUTS))
            if (d.getId() == pref) selected = d;
          if (selected == null || !recorder.setPreferredDevice(selected))
            throw new IOException("selected microphone unavailable");
        }
        recorder.setOutputFormat(MediaRecorder.OutputFormat.MPEG_4);
        recorder.setAudioEncoder(MediaRecorder.AudioEncoder.AAC);
        recorder.setAudioSamplingRate(44100);
        recorder.setAudioEncodingBitRate(96000);
        recorder.setOutputFile(file.getAbsolutePath());
        recorder.setOnErrorListener((m, w, x) -> finish("interrupted"));
        recorder.prepare();
        recorder.start();
        meter.post(poll);
        String title = i.getStringExtra("title");
        current =
            db.add(
                "Recording",
                title == null || title.trim().isEmpty() ? "Полевая запись" : title,
                "",
                null,
                0,
                file.getName(),
                "capturing");
        start = SystemClock.elapsedRealtime();
        held = 0;
        paused = false;
        reason = "";
      } else if ("stop".equals(op)) {
        finish("stopped");
      } else if ("pause".equals(op) && current != null && !paused) {
        recorder.pause();
        held = ms();
        paused = true;
        getSystemService(NotificationManager.class).notify(73, showRec());
      } else if ("resume".equals(op) && current != null && paused) {
        recorder.resume();
        start = SystemClock.elapsedRealtime();
        paused = false;
        getSystemService(NotificationManager.class).notify(73, showRec());
      } else if ("mark".equals(op) && current != null) {
        String text = i.getStringExtra("text");
        db.add("Bookmark", "Отметка", text == null ? "" : text, current, ms(), null, "local");
      }
    } catch (Exception e) {
      reason = "Ошибка источника: " + e.getClass().getSimpleName();
      finish("interrupted");
    }
    return START_NOT_STICKY;
  }

  void finish(String state) {
    meter.removeCallbacks(poll);
    peak = 0;
    String id = current;
    long duration = ms();
    if (recorder != null) {
      try {
        recorder.stop();
      } catch (RuntimeException e) {
        state = "interrupted";
      }
      try {
        recorder.release();
      } catch (Exception ignored) {
      }
      recorder = null;
    }
    if (id != null) db.state(id, state, duration);
    current = null;
    paused = false;
    held = 0;
    stopForeground(STOP_FOREGROUND_REMOVE);
    stopSelf();
  }

  public void onDestroy() {
    getSystemService(AudioManager.class).unregisterAudioDeviceCallback(disconnect);
    if (recorder != null) finish("interrupted");
    db.close();
    super.onDestroy();
  }
}
