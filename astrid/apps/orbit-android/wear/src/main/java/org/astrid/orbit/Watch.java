package org.astrid.orbit;

import android.app.*;
import android.content.*;
import android.graphics.Color;
import android.os.*;
import android.speech.*;
import android.view.*;
import android.widget.*;
import com.google.android.gms.wearable.*;
import java.nio.charset.StandardCharsets;
import java.util.*;
import org.json.*;

public class Watch extends Activity implements MessageClient.OnMessageReceivedListener {
  TextView status; ImageView face; WatchDrill drill; String voiceSession="",voiceTitle="",voiceDraft="",voiceDraftId=""; boolean visible=false,off=false,approval=false,error=false; long lastReply=0,lastAttempt=0,pollUntil=0; String lastFace="", nodeId="",faceReceipt="",operation="";long faceUntil=0;boolean paused=false,thinking=false,planMode=false,contextAvailable=false,draftContext=false,draftPlan=false;
  LinearLayout body;
  String active = null;
  long elapsed = 0, stamp = 0;
  boolean running = false;
  Handler h = new Handler(Looper.getMainLooper());
  Runnable update =
      new Runnable() {
        public void run() {
          if(running && SystemClock.elapsedRealtime()-lastReply>15000){running=false;off=true;status.setText("Статус записи устарел · проверьте телефон");}
          updateFace(); if(active==null && !approval && (running||SystemClock.elapsedRealtime()<pollUntil) && SystemClock.elapsedRealtime()-lastAttempt>5000)send("status","");
          if (running)
            status.setText(
                "● REC "
                    + (elapsed + (SystemClock.elapsedRealtime() - stamp)) / 1000
                    + " с · телефон");
          h.postDelayed(this, 1000);
        }
      };

  int dp(int n) {
    return Math.round(n * getResources().getDisplayMetrics().density);
  }

  void presence(String state){if(!MascotState.STATES.contains(state))return;faceReceipt=state;faceUntil=SystemClock.elapsedRealtime()+2600;updateFace();h.postDelayed(this::updateFace,2630);}
  void updateFace(){if(face==null)return;String state=MascotState.select(visible,running,off,active!=null,approval,error,paused,thinking&&active==null,active!=null&&(operation.equals("status")||operation.endsWith("_status")||operation.equals("drill_deck")),faceUntil>SystemClock.elapsedRealtime()?faceReceipt:"");if(state.equals(lastFace))return;lastFace=state;face.setImageResource(getResources().getIdentifier("pixel_"+state,"drawable",getPackageName()));face.setContentDescription("Pixel Mini · "+MascotState.title(state));}
  void button(String t, Runnable fn) {
    Button b = new Button(this);
    b.setText(t);
    b.setAllCaps(false);
    b.setOnClickListener(v -> fn.run());
    body.addView(b);
  }

  public void onCreate(Bundle b) {
    super.onCreate(b);
    ScrollView sc = new ScrollView(this);
    body = new LinearLayout(this);
    body.setOrientation(1);
    int edge = (int) (getResources().getDisplayMetrics().widthPixels * .17);
    body.setPadding(edge, dp(20), edge, dp(22));
    body.setGravity(Gravity.CENTER_HORIZONTAL);
    sc.setBackgroundColor(Color.BLACK);
    sc.addView(body);
    setContentView(sc);
    status = new TextView(this);
    status.setTextColor(Color.WHITE);
    status.setText("ASTRID · Статус не получен");
    body.addView(status);face=new ImageView(this);face.setScaleType(ImageView.ScaleType.FIT_CENTER);face.setOnClickListener(v->presence("wink"));body.addView(face,new LinearLayout.LayoutParams(dp(64),dp(54)));updateFace();
    button("Статус", () -> send("status", ""));
    button("OmniChat: выбранный сеанс",()->send("voice_status",""));
    button("OmniChat: текст",()->voiceEditor(""));
    button("OmniChat: диктовка",()->{if(voiceSession.isEmpty()){status.setText("Сначала проверьте сеанс на телефоне");return;}new AlertDialog.Builder(this).setTitle("Системная диктовка") .setMessage("Системная служба может использовать сеть. Запрос отправляется после отдельного подтверждения текста.").setNegativeButton("Отмена",null).setPositiveButton("Диктовать",(d,w)->{try{startActivityForResult(new Intent(RecognizerIntent.ACTION_RECOGNIZE_SPEECH).putExtra(RecognizerIntent.EXTRA_LANGUAGE_MODEL,RecognizerIntent.LANGUAGE_MODEL_FREE_FORM).putExtra(RecognizerIntent.EXTRA_PREFER_OFFLINE,true),6);}catch(ActivityNotFoundException e){status.setText("Диктовка не установлена");}}).show();});
    button("Запись на телефоне", () -> send("start", ""));
    button("Отметка", () -> send("mark", ""));
    button(
        "Завершить",
        () ->
            new AlertDialog.Builder(this)
                .setMessage("Остановить запись на телефоне?")
                .setPositiveButton("Да", (d, w) -> send("stop", ""))
                .setNegativeButton("Нет", null)
                .show());
    button("Ближайшее занятие", () -> send("lesson", ""));
    button("Ближайшие задачи", () -> send("plan", ""));
    button(
        "Голосовая заметка",
        () -> {
          try {
            startActivityForResult(
                new Intent(RecognizerIntent.ACTION_RECOGNIZE_SPEECH)
                    .putExtra(
                        RecognizerIntent.EXTRA_LANGUAGE_MODEL,
                        RecognizerIntent.LANGUAGE_MODEL_FREE_FORM),
                5);
          } catch (ActivityNotFoundException e) {
            status.setText("Диктовка не установлена");
          }
        });
  drill=new WatchDrill(this);drill.attach(body);
  }

  protected void onResume() {
    super.onResume(); visible=true; lastReply=0;running=false;off=true;active=null;
    Wearable.getMessageClient(this).addListener(this);
    h.post(update);
    send("status", "");
  }

  protected void onPause() {
    Wearable.getMessageClient(this).removeListener(this);
    h.removeCallbacks(update);
    visible=false;updateFace();super.onPause();
  }

  void voiceEditor(String text){if(voiceSession.isEmpty()){status.setText("Проверьте выбранный сеанс");return;}EditText input=new EditText(this);input.setText(text);input.setMaxLines(5);LinearLayout f=new LinearLayout(this);f.setOrientation(1);f.addView(input);CheckBox use=new CheckBox(this),plan=new CheckBox(this);use.setText("Контекст ПК");use.setEnabled(contextAvailable);plan.setText("Черновик плана");plan.setEnabled(planMode);f.addView(use);f.addView(plan);new AlertDialog.Builder(this).setTitle(voiceTitle).setView(f).setNegativeButton("Отмена",null).setPositiveButton("Проверить",(d,w)->{String value=input.getText().toString().trim();if(value.isEmpty()||value.length()>3500){status.setText("Запрос 1–3500 знаков");return;}String expected=voiceSession;new AlertDialog.Builder(this).setTitle("Передать в выбранный сеанс?").setMessage(voiceTitle+"\n"+value+(use.isChecked()?"\nС контекстом":"\nБез контекста")+(plan.isChecked()?"\nЧерновик плана (принятие на ПК)":"")).setNegativeButton("Отмена",null).setPositiveButton("Отправить",(v,i)->{if(!expected.equals(voiceSession))return;if(!voiceDraft.equals(value)||voiceDraftId.isEmpty()||draftContext!=use.isChecked()||draftPlan!=plan.isChecked())voiceDraftId=UUID.randomUUID().toString();voiceDraft=value;draftContext=use.isChecked();draftPlan=plan.isChecked();send("voice_turn",value);}).show();}).show();}
  void send(String op, String text) {
    if(active!=null){presence("tired");status.setText("Предыдущий запрос ещё не подтверждён");return;}
    operation=op;lastAttempt=SystemClock.elapsedRealtime(); final String locating=UUID.randomUUID().toString();active=locating;error=false;approval=false;updateFace();
    if(op.equals("start")||op.equals("stop"))pollUntil=lastAttempt+20000;
    h.postDelayed(()->{if(locating.equals(active)){active=null;running=false;off=true;updateFace();status.setText("Сопряжение не подтверждено");}},8000);
    Wearable.getNodeClient(this)
        .getConnectedNodes()
        .addOnSuccessListener(
            nodes -> {
              if(!locating.equals(active)||!visible)return;
              if (nodes.size() != 1) {active=null;running=false;off=true;updateFace();
                status.setText(
                    nodes.isEmpty()
                        ? "Телефон не подключён"
                        : "Несколько узлов: оставьте нужный телефон");
                return;
              }
              try {
                String id = UUID.randomUUID().toString();nodeId=nodes.get(0).getId();
                active = id;
                JSONObject q = new JSONObject().put("id", id).put("op", op).put("text", text);if(op.equals("voice_turn"))q.put("sessionId",voiceSession).put("clientTurnId",voiceDraftId).put("useContext",draftContext).put("intent",draftPlan?"plan":"chat");if(op.equals("drill_sync")){try{JSONObject batch=drill.payload();q.put("deckId",batch.getString("deckId")).put("reviews",batch.getJSONArray("reviews"));}catch(Exception ex){active=null;error=true;updateFace();status.setText("Нет данных повторения");return;}}
                status.setText("Ожидаю телефон…");updateFace();
                Wearable.getMessageClient(this)
                    .sendMessage(
                        nodes.get(0).getId(),
                        "/astrid/v1/request",
                        q.toString().getBytes(StandardCharsets.UTF_8))
                    .addOnFailureListener(e -> {if(id.equals(active)){active=null;running=false;off=true;updateFace();status.setText("Нет подтверждения доставки");}});
                h.postDelayed(
                    () -> {
                      if (id.equals(active)) {
                        active=null;running = false;off=true;updateFace();
                        status.setText("Телефон не подтвердил действие");
                      }
                    },
                    op.startsWith("voice_")?30000:8000);
              } catch (JSONException e) {
                active=null;error=true;updateFace();status.setText("Действие не подготовлено");
              }
            })
        .addOnFailureListener(e -> {if(locating.equals(active)){active=null;running=false;off=true;updateFace();status.setText("Служба сопряжения недоступна");}});
  }

  public void onMessageReceived(MessageEvent m) {
    if (!m.getPath().equals("/astrid/v1/reply")||!m.getSourceNodeId().equals(nodeId)) return;
    try {
      JSONObject r = new JSONObject(new String(m.getData(), StandardCharsets.UTF_8));
      if (active == null || !active.equals(r.optString("id"))) return;
      active = null;lastReply=SystemClock.elapsedRealtime();off=false;approval=!r.has("recording") || r.optBoolean("approvalRequired");error=false;
      elapsed = r.optLong("elapsed");
      stamp = SystemClock.elapsedRealtime();
      running = r.optBoolean("recording") && !r.optBoolean("paused");paused=r.optBoolean("recording")&&r.optBoolean("paused");String voiceState=r.optString("voiceState");thinking=voiceState.equals("queued")||voiceState.equals("running");if(voiceState.equals("completed"))presence("wow");else if(r.optBoolean("voiceError")||r.optBoolean("drillError"))presence("angry");else if(!approval&&!running&&!paused)presence("done");
      if(r.has("drillDeck")&&drill!=null){try{drill.install(r.getJSONObject("drillDeck"));}catch(Exception ex){status.setText("Колода не сохранена: "+ex.getMessage());return;}}if(r.optBoolean("drillReceipt")&&drill!=null)drill.acknowledged();if(r.optBoolean("voiceError")){voiceSession="";voiceTitle="";error=true;}else if(r.has("sessionId")){String next=r.optString("sessionId");if(!next.equals(voiceSession)){voiceDraftId="";voiceDraft="";}voiceSession=next;voiceTitle=r.optString("sessionTitle");planMode=r.optBoolean("planMode");contextAvailable=r.optBoolean("contextAvailable");if(operation.equals("voice_status")&&!next.isEmpty()&&!thinking)presence("love");if(r.has("voiceState")&&!r.optString("voiceState").isEmpty()&&r.optString("message").startsWith("ПК подтвердил")){voiceDraftId="";voiceDraft="";}}status.setText((r.has("sessionTitle")?r.optString("sessionTitle")+": ":"")+r.optString("message"));updateFace();
    } catch (JSONException ignored) {
    }
  }

  protected void onActivityResult(int rq, int c, Intent d) {
    super.onActivityResult(rq, c, d);
    if(rq==6&&c==RESULT_OK&&d!=null){ArrayList<String> v=d.getStringArrayListExtra(RecognizerIntent.EXTRA_RESULTS);if(v!=null&&!v.isEmpty()){presence("talk");voiceEditor(v.get(0));}return;}
    if (rq == 5 && c == RESULT_OK && d != null) {
      ArrayList<String> r = d.getStringArrayListExtra(RecognizerIntent.EXTRA_RESULTS);
      if (r != null && !r.isEmpty())
        new AlertDialog.Builder(this)
            .setMessage(r.get(0))
            .setPositiveButton("Сохранить на телефоне", (x, y) -> send("note", r.get(0)))
            .setNegativeButton("Нет", null)
            .show();
    }
  }
}
