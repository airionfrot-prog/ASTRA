package org.astrid.orbit;

import android.app.*;
import android.content.*;
import android.content.pm.PackageManager;
import com.google.android.gms.wearable.*;
import java.nio.charset.StandardCharsets;
import org.json.*;

public class Inbound extends WearableListenerService {
  void reply(MessageEvent m, JSONObject body) {
    Wearable.getMessageClient(this)
        .sendMessage(
            m.getSourceNodeId(),
            "/astrid/v1/reply",
            body.toString().getBytes(StandardCharsets.UTF_8));
  }

  public void onMessageReceived(MessageEvent m) {
    if (!m.getPath().equals("/astrid/v1/request") || m.getData().length > 8192) return;
    try (Stock db = new Stock(this)) {
      JSONObject q = new JSONObject(new String(m.getData(), StandardCharsets.UTF_8)),
          r = new JSONObject();
      String id = q.getString("id"), op = q.getString("op");
      if (!id.matches("[0-9a-fA-F-]{36}")) return;
      r.put("id", id);
      if (!getSharedPreferences("prefs", 0).getBoolean("watch", false)) {
        r.put("message", "Разрешите часы на телефоне");
        reply(m, r);
        return;
      }
      r.put("recording", Capture.current != null);
      r.put("elapsed", Capture.ms());
      r.put("paused", Capture.paused);
      if (op.equals("drill_deck")) {try{r.put("drillDeck",PhoneDrill.forWatch(this,db));r.put("message","Колода получена от телефона");}catch(Exception ex){r.put("drillError",true);r.put("message","Колода не разрешена");}}
      else if(op.equals("drill_sync")){try{PhoneDrill.syncWatch(this,db,q);r.put("drillReceipt",true);r.put("message","Повторения сохранены на телефоне");}catch(Exception ex){r.put("drillError",true);r.put("message","Не удалось подтвердить повторения");}}
      else if (op.equals("voice_status") || op.equals("voice_turn")) {
        try { JSONObject shared=PhoneVoice.watch(q);java.util.Iterator<String> keys=shared.keys();while(keys.hasNext()){String k=keys.next();r.put(k,shared.get(k));} }
        catch(Exception ex){r.put("message","Выбранный сеанс не подтверждён телефоном или ПК");r.put("voiceError",true);}
      } else if (op.equals("status")) {
        r.put("message", Capture.current == null ? "Запись не идёт" : "Запись на телефоне");
      } else if (!getSharedPreferences("prefs", 0).getBoolean("watch", false))
        r.put("message", "Включите управление с часов на телефоне");
      else if (!db.fresh(m.getSourceNodeId() + ":" + id)) r.put("message", "Запрос уже обработан");
      else if (op.equals("start") && Capture.current == null) {
        if (Phone.front
            && checkSelfPermission(android.Manifest.permission.RECORD_AUDIO)
                == PackageManager.PERMISSION_GRANTED) {
          startForegroundService(new Intent(this, Capture.class).setAction("start"));
          r.put("message", "Команда принята; проверьте статус");
        } else {
          Capture.channels(this);
          getSystemService(NotificationManager.class)
              .notify(
                  74,
                  new Notification.Builder(this, "ask")
                      .setSmallIcon(android.R.drawable.ic_btn_speak_now)
                      .setContentTitle("ASTRID · запрос с часов")
                      .setContentText("Откройте телефон и подтвердите начало записи")
                      .setContentIntent(Capture.open(this))
                      .setAutoCancel(true)
                      .build());
          r.put("approvalRequired",true); r.put("message", "Начните запись на открытом телефоне");
        }
      } else if ((op.equals("mark") || op.equals("stop")) && Capture.current != null) {
        startService(new Intent(this, Capture.class).setAction(op));
        r.put("message", "Команда принята");
      } else if (op.equals("note")) {
        String text = q.optString("text", "").trim();
        if (text.isEmpty() || text.length() > 2000) return;
        db.add("Note", "С часов", text, null, 0, null, "local");
        r.put("message", "Заметка сохранена на телефоне");
      } else if (op.equals("lesson")) {
        r.put("message", Phone.nextClass(this));
      } else if (op.equals("plan")) {
        JSONArray all = db.list("Task");
        StringBuilder s = new StringBuilder();
        for (int j = 0; j < Math.min(3, all.length()); j++)
          s.append(all.getJSONObject(j).optString("title")).append("\n");
        r.put("message", s.length() == 0 ? "Поручений на телефоне нет" : s.toString());
      } else r.put("message", "Действие неприменимо");
      reply(m, r);
    } catch (Exception e) {
      try {
        reply(m, new JSONObject().put("message", "Телефон не подтвердил действие"));
      } catch (Exception ignored) {
      }
    }
  }
}
