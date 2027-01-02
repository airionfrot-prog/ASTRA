package org.astrid.orbit;
import android.Manifest;import android.app.*;import android.content.*;import android.content.pm.PackageManager;import android.os.Build;
/** Actual local event categories. No fake cloud push, no content on lock screen. */
final class OrbitNotice {
 static final String[] IDS={"agent-results","materials","study-review","tasks"};
 static final String[] TITLES={"Ответы ASTRID","Полученные материалы","Повторение","Напоминания о задачах"};
 static void channels(Context ctx){NotificationManager n=ctx.getSystemService(NotificationManager.class);for(int i=0;i<IDS.length;i++)n.createNotificationChannel(new NotificationChannel(IDS[i],TITLES[i],NotificationManager.IMPORTANCE_DEFAULT));}
 static boolean allowed(Context c,String kind){return c.getSharedPreferences("prefs",0).getBoolean("notify-"+kind,"tasks".equals(kind))&&(Build.VERSION.SDK_INT<33||c.checkSelfPermission(Manifest.permission.POST_NOTIFICATIONS)==PackageManager.PERMISSION_GRANTED);}
 static void post(Context c,String kind,String id,String message){if(!allowed(c,kind))return;channels(c);NotificationManager n=c.getSystemService(NotificationManager.class);
  Notification pub=new Notification.Builder(c,kind).setSmallIcon(android.R.drawable.ic_popup_reminder).setContentTitle("ASTRID · событие").build();
  n.notify(id,1,new Notification.Builder(c,kind).setSmallIcon(android.R.drawable.ic_popup_reminder).setContentTitle("ASTRID").setContentText(message).setVisibility(Notification.VISIBILITY_PRIVATE).setPublicVersion(pub).setContentIntent(Capture.open(c)).setAutoCancel(true).build());
 }
}
