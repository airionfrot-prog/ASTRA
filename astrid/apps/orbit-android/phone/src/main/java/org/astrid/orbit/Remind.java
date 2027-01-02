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

  static PendingIntent drillIntent(Context c,String deck,String card){return PendingIntent.getBroadcast(c,0,new Intent(c,Remind.class).setAction("org.astrid.orbit.DRILL").setData(new Uri.Builder().scheme("astrid-drill").authority("alarm").appendPath(deck).appendPath(card).build()),PendingIntent.FLAG_IMMUTABLE|PendingIntent.FLAG_UPDATE_CURRENT);}
  static void drillSchedule(Context c,String deck,String card,long when){if(when>System.currentTimeMillis())c.getSystemService(AlarmManager.class).setAndAllowWhileIdle(AlarmManager.RTC_WAKEUP,when,drillIntent(c,deck,card));}
  public void onReceive(Context c, Intent i) {
    try (Stock db = new Stock(c)) {
      if (Intent.ACTION_BOOT_COMPLETED.equals(i.getAction())) {
        for (JSONObject r : db.openReminders())
          if (r.optLong("ms") > System.currentTimeMillis())
            schedule(c, r.optString("id"), r.optLong("ms"));
        JSONArray reviews=db.futureReviews();for(int k=0;k<reviews.length();k++){JSONObject review=reviews.optJSONObject(k);if(review!=null)drillSchedule(c,review.optString("deckId"),review.optString("cardId"),review.optLong("due"));}
        return;
      }
      if("org.astrid.orbit.DRILL".equals(i.getAction())&&i.getData()!=null){java.util.List<String> parts=i.getData().getPathSegments();if(parts.size()!=2)return;long due=db.drillDue(parts.get(0),parts.get(1));if(due>0&&due<=System.currentTimeMillis()&&OrbitNotice.allowed(c,"study-review")&&db.fresh("drill-reminder:"+parts.get(0)+":"+parts.get(1)+":"+due))OrbitNotice.post(c,"study-review","drill-"+due,"Подошёл срок повторения выбранной карточки");return;}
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
      if (c.getSharedPreferences("prefs",0).getBoolean("notify-tasks",true) && (Build.VERSION.SDK_INT < 33
          || c.checkSelfPermission(android.Manifest.permission.POST_NOTIFICATIONS)
              == android.content.pm.PackageManager.PERMISSION_GRANTED))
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
