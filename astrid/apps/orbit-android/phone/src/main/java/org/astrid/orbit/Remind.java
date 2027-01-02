package org.astrid.orbit;

import android.app.*;
import android.content.*;
import android.net.Uri;
import android.os.Build;
import org.json.*;

/**
 * User-scheduled local alarms; explicit component, immutable intent, private lock-screen content.
 */
public class Remind extends BroadcastReceiver {
  static PendingIntent intent(Context c, String id) {
    return PendingIntent.getBroadcast(
        c,
        0,
        new Intent(c, Remind.class)
            .setAction("org.astrid.orbit.TASK")
            .setData(
                new Uri.Builder().scheme("astrid-task").authority("alarm").appendPath(id).build()),
        PendingIntent.FLAG_IMMUTABLE | PendingIntent.FLAG_UPDATE_CURRENT);
  }

  static void schedule(Context c, String id, long when) {
    if (when <= System.currentTimeMillis())
      throw new IllegalArgumentException("Нужно будущее время");
    c.getSystemService(AlarmManager.class)
        .setAndAllowWhileIdle(AlarmManager.RTC_WAKEUP, when, intent(c, id));
  }

  static void cancel(Context c, String id) {
    c.getSystemService(AlarmManager.class).cancel(intent(c, id));
  }

  public void onReceive(Context c, Intent i) {
    try (Stock db = new Stock(c)) {
      if (Intent.ACTION_BOOT_COMPLETED.equals(i.getAction())) {
        for (JSONObject r : db.openReminders())
          if (r.optLong("ms") > System.currentTimeMillis())
            schedule(c, r.optString("id"), r.optLong("ms"));
        return;
      }
      if (i.getData() == null || !"org.astrid.orbit.TASK".equals(i.getAction())) return;
      String id = i.getData().getLastPathSegment();
      JSONObject r = db.findTask(id);
      if (r == null || "done".equals(r.optString("state")) || r.optLong("ms") <= 0) return;
      NotificationManager n = c.getSystemService(NotificationManager.class);
      n.createNotificationChannel(
          new NotificationChannel(
              "tasks", "Напоминания о задачах", NotificationManager.IMPORTANCE_DEFAULT));
      Notification publicNotice =
          new Notification.Builder(c, "tasks")
              .setSmallIcon(android.R.drawable.ic_popup_reminder)
              .setContentTitle("ASTRID · напоминание")
              .build();
      if (Build.VERSION.SDK_INT < 33
          || c.checkSelfPermission(android.Manifest.permission.POST_NOTIFICATIONS)
              == android.content.pm.PackageManager.PERMISSION_GRANTED)
        n.notify(
            id,
            1,
            new Notification.Builder(c, "tasks")
                .setSmallIcon(android.R.drawable.ic_popup_reminder)
                .setContentTitle("Пора вернуться к задаче")
                .setContentText(r.optString("title"))
                .setVisibility(Notification.VISIBILITY_PRIVATE)
                .setPublicVersion(publicNotice)
                .setAutoCancel(true)
                .setContentIntent(Capture.open(c))
                .build());
    } catch (RuntimeException ignored) {
      /* no visibility or invalid local alarm; do not retry an external action */
    }
  }
}
