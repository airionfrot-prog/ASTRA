package org.astrid.orbit;
import android.Manifest;
import android.app.*;
import android.content.*;
import android.content.pm.PackageManager;
import android.os.*;
import android.speech.*;
import android.text.InputType;
import android.widget.*;
import java.util.*;
import org.json.*;

/** Native UI for exactly one owner-confirmed voice conversation. */
final class PhoneVoice {
 final Phone p; VoiceLink link;static volatile VoiceLink watchLink=null;
 boolean busy=false,listening=false,approval=false,offline=false,error=false,searching=false; final Set<String> seenResults=new HashSet<>();
 String message="Сеанс не выбран";JSONArray items=new JSONArray(),plans=new JSONArray();SpeechRecognizer recognizer;
 Handler handler=new Handler(Looper.getMainLooper());
 final Runnable poll=new Runnable(){public void run(){if(!p.isDestroyed()&&Phone.front&&"ASTRID".equals(p.tab)&&link!=null&&!busy&&hasPending())fetch(false);handler.postDelayed(this,4500);}};
 PhoneVoice(Phone phone){p=phone;}
 boolean hasPending(){for(int i=0;i<items.length();i++){JSONObject t=items.optJSONObject(i);if(t==null)continue;String s=t.optString("status");if("queued".equals(s)||"running".equals(s))return true;}return false;}
 void resume(){handler.removeCallbacks(poll);handler.postDelayed(poll,1200);}
 void pause(){handler.removeCallbacks(poll);if(recognizer!=null){recognizer.destroy();recognizer=null;}listening=false;approval=false;p.updateFace();}
 void destroy(){pause();if(watchLink==link)watchLink=null;link=null;}
 void display(){
  p.body.addView(p.text("OmniChat · отдельный сеанс",21));p.body.addView(p.text(message,15));
  if(link==null){p.btn(p.body,"Сопрячь открытый на ПК OmniChat",this::pair);return;}
  p.body.addView(p.text(link.title+" · "+link.sessionId+(link.localOnly?" · локальная модель":" · разрешена внешняя модель"),13));
  p.btn(p.body,"Написать запрос",()->draft(""));
  p.btn(p.body,"Диктовать локально",this::beginSpeech);
  p.btn(p.body,"Обновить ответы",()->fetch(true));
  p.btn(p.body,watchLink==link?"Отключить голосовой сеанс на часах":"Разрешить текущий сеанс часам",()->{
   if(watchLink==link){watchLink=null;p.presence("shy");p.render();return;}
   if(!p.getSharedPreferences("prefs",0).getBoolean("watch",false)){p.note("Сначала разрешите свои часы в разделе Устройство");return;}
   new AlertDialog.Builder(p).setTitle("Открыть только этот сеанс сопряжённым часам?").setMessage(link.title+" · "+link.sessionId+"\nТокен ПК часам не передаётся.").setNegativeButton("Отмена",null).setPositiveButton("Разрешить",(d,w)->{watchLink=link;p.presence("love");p.render();}).show();
  });
  p.btn(p.body,"Отключить сеанс",()->{if(watchLink==link)watchLink=null;link=null;items=new JSONArray();plans=new JSONArray();message="Сеанс отключён";offline=false;error=false;p.presence("shy");p.render();});
  for(int i=0;i<items.length();i++){
    JSONObject turn=items.optJSONObject(i);if(turn==null)continue;p.body.addView(p.text(turn.optString("text"),16));p.body.addView(p.text("Статус: "+turn.optString("status"),12));JSONObject plan=turn.optJSONObject("planDraft");if(plan!=null)p.body.addView(p.text("Черновик плана: "+plan.optString("title")+" · "+plan.optString("state")+". Проверка и принятие только на ПК.",13));String answer=turn.optString("answer","");if(!answer.isEmpty())p.body.addView(p.text(answer,16));
  }
  if(link.remoteRunControl){
   p.body.addView(p.text("Принятые планы этого сеанса · управление разрешено на ПК",14));
   for(int i=0;i<plans.length();i++){JSONObject plan=plans.optJSONObject(i);if(plan==null||!plan.optBoolean("remoteControl"))continue;String state=plan.optString("state"),id=plan.optString("id");p.body.addView(p.text(plan.optString("title")+" · "+state,15));if("paused".equals(state))p.btn(p.body,"Продолжить этот план",()->controlPlan(id,"resume"));if("queued".equals(state)||"running".equals(state))p.btn(p.body,"Пауза этого плана",()->controlPlan(id,"pause"));if("paused".equals(state)||"queued".equals(state)||"running".equals(state))p.btn(p.body,"Отменить этот план",()->controlPlan(id,"cancel"));}
   JSONArray drafts=p.db.list("VoiceDraft");for(int i=0;i<items.length();i++){JSONObject t=items.optJSONObject(i);if(t==null||!("queued".equals(t.optString("status"))||"running".equals(t.optString("status"))))continue;String tid=t.optString("clientTurnId");for(int j=0;j<drafts.length();j++){JSONObject d=drafts.optJSONObject(j);if(d!=null&&link.sessionId.equals(d.optString("parent"))&&tid.equals(d.optString("id"))){p.btn(p.body,"Отменить мой запрос "+tid.substring(0,Math.min(8,tid.length())),()->cancelTurn(tid));break;}}}
  }
  JSONArray pending=p.db.list("VoiceDraft");
  for(int i=0;i<pending.length();i++){JSONObject q=pending.optJSONObject(i);if(q==null||!link.sessionId.equals(q.optString("parent"))||"synced".equals(q.optString("state")))continue;
    p.body.addView(p.text("Черновик: "+q.optString("body"),14));p.btn(p.body,"Повторить неподтверждённый запрос",(()->submit(q.optString("id"),q.optString("body"))));
  }
 }
 void pair(){
  if(busy)return;EditText url=new EditText(p),key=new EditText(p);url.setHint("https://имя-вашего-ПК:9448");url.setSingleLine(true);key.setHint("Одноразовый токен текущего сеанса");key.setInputType(InputType.TYPE_CLASS_TEXT|InputType.TYPE_TEXT_VARIATION_PASSWORD);
  LinearLayout fields=new LinearLayout(p);fields.setOrientation(1);fields.addView(url);fields.addView(key);
  new AlertDialog.Builder(p).setTitle("Проверить выбранный HTTPS-сеанс").setView(fields).setMessage("ПК должен открыть ровно один новый OmniChat, не прошлые чаты.").setNegativeButton("Отмена",null).setPositiveButton("Проверить",(d,w)->{
   String a=url.getText().toString().trim(),b=key.getText().toString().trim();key.getText().clear();busy=true;message="Проверяю конкретный сеанс";p.updateFace();p.render();
   new Thread(()->{try{VoiceLink candidate=VoiceLink.inspect(a,b);p.runOnUiThread(()->{
    if(p.isDestroyed())return;busy=false;approval=true;p.updateFace();
    new AlertDialog.Builder(p).setTitle("Выбрать этот сеанс?").setMessage(candidate.title+"\n"+candidate.sessionId+(candidate.localOnly?"\nЛокальная модель":"\nРазрешена внешняя модель")).setNegativeButton("Отмена",(v,i)->{approval=false;message="Сеанс не выбран";p.presence("shy");p.render();}).setOnCancelListener(v->{approval=false;p.updateFace();}).setPositiveButton("Подключить",(v,i)->{approval=false;if(watchLink==link)watchLink=null;link=candidate;message="Выбран сеанс "+candidate.title;error=false;offline=false;seenResults.clear();p.presence("love");p.render();fetch(true);}).show();
   });}catch(Exception e){failure("Сопряжение не подтверждено");}}).start();
  }).show();
 }
 void failure(String label){p.runOnUiThread(()->{if(p.isDestroyed())return;busy=false;searching=false;error=true;offline=true;message=label+"; локальный черновик не удалён";p.render();});}
 void fetch(boolean explicit){
  VoiceLink current=link;if(current==null)return;if(busy){p.presence("tired");return;}busy=true;searching=explicit;p.updateFace();
  new Thread(()->{try{JSONObject r=current.refresh();JSONArray list=r.getJSONArray("items"),actualPlans=current.plans();p.runOnUiThread(()->{
   if(p.isDestroyed()||link!=current)return;busy=false;searching=false;offline=false;error=false;message="Получены подтверждённые состояния сеанса";items=list;plans=actualPlans;if(explicit)p.presence("done");
   JSONArray drafts=p.db.list("VoiceDraft");for(int i=0;i<list.length();i++){JSONObject t=list.optJSONObject(i);if(t==null)continue;String turnId=t.optString("id");if("completed".equals(t.optString("status"))&&!turnId.isEmpty()&&seenResults.add(turnId))p.presence("wow");if("completed".equals(t.optString("status"))&&!turnId.isEmpty()&&OrbitNotice.allowed(p,"agent-results")&&p.db.fresh("voice-result:"+current.sessionId+":"+turnId))OrbitNotice.post(p,"agent-results","voice-"+turnId,"Получен ответ выбранного сеанса OmniChat");for(int j=0;j<drafts.length();j++){JSONObject d=drafts.optJSONObject(j);if(d!=null&&current.sessionId.equals(d.optString("parent"))&&d.optString("id").equals(t.optString("clientTurnId"))&&d.optString("body").equals(t.optString("text")))p.db.state(d.optString("id"),"synced",0);}}
   if("ASTRID".equals(p.tab))p.render();else p.updateFace();
  });}catch(Exception e){failure("Нет подтверждения от выбранного ПК");}}).start();
 }
 void controlPlan(String id,String command){
  VoiceLink current=link;if(current==null||busy||!current.remoteRunControl)return;
  new AlertDialog.Builder(p).setTitle("Управлять только выбранным планом?").setMessage(current.title+"\n"+id+" · "+command).setNegativeButton("Отмена",null).setPositiveButton("Подтвердить",(d,w)->{
   if(link!=current)return;busy=true;p.updateFace();String rid=UUID.randomUUID().toString();
   new Thread(()->{try{JSONObject receipt=current.control(id,command,rid);p.runOnUiThread(()->{if(p.isDestroyed()||link!=current)return;busy=false;message="ПК подтвердил состояние: "+receipt.optString("state");fetch(true);});}catch(Exception e){failure("Состояние плана не подтверждено; обновите список");}}).start();
  }).show();
 }
 void cancelTurn(String id){
  VoiceLink current=link;if(current==null||busy||!current.remoteRunControl)return;
  new AlertDialog.Builder(p).setTitle("Запросить отмену своего ответа?").setMessage(current.title+"\n"+id).setNegativeButton("Отмена",null).setPositiveButton("Подтвердить",(d,w)->{
   if(link!=current)return;busy=true;p.updateFace();new Thread(()->{try{JSONObject receipt=current.cancelOwnTurn(id);p.runOnUiThread(()->{if(p.isDestroyed()||link!=current)return;busy=false;message="Подтверждён статус запроса: "+receipt.optString("status");fetch(true);});}catch(Exception e){failure("Отмена запроса не подтверждена");}}).start();
  }).show();
 }
 void draft(String text){
  if(link==null){p.note("Сначала сопрягите сеанс");return;}EditText input=new EditText(p);input.setText(text);input.setMaxLines(6);LinearLayout fields=new LinearLayout(p);fields.setOrientation(1);fields.addView(input);CheckBox context=new CheckBox(p),plan=new CheckBox(p);context.setText("Использовать разрешённый на ПК контекст");context.setEnabled(link.contextAvailable);plan.setText("Только черновик плана; принять можно на ПК");plan.setEnabled(link.planMode);fields.addView(context);fields.addView(plan);
  new AlertDialog.Builder(p).setTitle("Проверить запрос · "+link.title).setView(fields).setNegativeButton("Отмена",null).setPositiveButton("Передать",(d,w)->{
   String value=input.getText().toString().trim();if(value.isEmpty()||value.length()>3500){p.note("От 1 до 3500 знаков");return;}String id=p.db.add("VoiceDraft","Запрос OmniChat",value,link.sessionId,(context.isChecked()?1:0)+(plan.isChecked()?2:0),null,"unsent");submit(id,value);
  }).show();
 }
 void submit(String id,String value){
  VoiceLink current=link;if(current==null||busy)return;long opts=0;JSONArray drafts=p.db.list("VoiceDraft");for(int i=0;i<drafts.length();i++){JSONObject z=drafts.optJSONObject(i);if(z!=null&&id.equals(z.optString("id")))opts=z.optLong("ms");}final boolean useContext=(opts&1)!=0;final String intent=(opts&2)!=0?"plan":"chat";
  new AlertDialog.Builder(p).setTitle("Передать именно этот запрос?").setMessage(current.title+"\n"+value+(useContext?"\nКонтекст разрешённого окна":"\nБез контекста")+("plan".equals(intent)?"\nТолько черновик плана":"")+(current.localOnly?"":"\nВ сеансе разрешена внешняя модель")).setNegativeButton("Отмена",null).setPositiveButton("Отправить",(d,w)->{
   if(link!=current)return;busy=true;error=false;offline=false;message="Отправляю запрос "+id;p.render();
   new Thread(()->{try{JSONObject r=current.submit(id,value,useContext,intent);p.runOnUiThread(()->{
    if(p.isDestroyed()||link!=current)return;p.db.state(id,"synced",0);busy=false;p.presence("done");message="ПК подтвердил ID запроса; статус "+r.optString("status");p.render();fetch(true);
   });}catch(Exception e){failure("Ответ на отправку не получен; повтор использует тот же ID");}}).start();
  }).show();
 }
 void beginSpeech(){
  if(link==null||busy||Capture.current!=null){p.note("Сначала выберите сеанс и завершите запись");return;}
  if(Build.VERSION.SDK_INT<31||!SpeechRecognizer.isOnDeviceRecognitionAvailable(p)){p.note("Локальная диктовка Android не установлена. Введите текст вручную.");return;}
  if(p.checkSelfPermission(Manifest.permission.RECORD_AUDIO)!=PackageManager.PERMISSION_GRANTED){approval=true;p.updateFace();p.requestPermissions(new String[]{Manifest.permission.RECORD_AUDIO},41);return;}
  if(recognizer!=null)recognizer.destroy();
  recognizer=SpeechRecognizer.createOnDeviceSpeechRecognizer(p);recognizer.setRecognitionListener(new RecognitionListener(){
   public void onReadyForSpeech(Bundle params){listening=true;approval=false;p.updateFace();}
   public void onBeginningOfSpeech(){listening=true;p.updateFace();}
   public void onRmsChanged(float v){}
   public void onBufferReceived(byte[] bytes){}
   public void onEndOfSpeech(){listening=false;busy=true;p.updateFace();}
   public void onError(int code){listening=false;busy=false;error=true;p.note("Локальная диктовка прервана: "+code);p.updateFace();}
   public void onResults(Bundle b){listening=false;busy=false;ArrayList<String> result=b.getStringArrayList(SpeechRecognizer.RESULTS_RECOGNITION);p.updateFace();if(result!=null&&!result.isEmpty()){p.presence("talk");draft(result.get(0));}else p.note("Текст не распознан");}
   public void onPartialResults(Bundle b){}
   public void onEvent(int type,Bundle b){}
  });
  Intent intent=new Intent(RecognizerIntent.ACTION_RECOGNIZE_SPEECH).putExtra(RecognizerIntent.EXTRA_LANGUAGE_MODEL,RecognizerIntent.LANGUAGE_MODEL_FREE_FORM).putExtra(RecognizerIntent.EXTRA_LANGUAGE,"ru-RU").putExtra(RecognizerIntent.EXTRA_PREFER_OFFLINE,true);
  try{recognizer.startListening(intent);}catch(RuntimeException e){p.note("Локальная диктовка недоступна");error=true;p.updateFace();}
 }
 void permissionResult(boolean granted){approval=false;p.updateFace();if(granted)beginSpeech();else {p.presence("angry");p.note("Доступ к микрофону не предоставлен");}}
 static JSONObject watch(JSONObject q)throws Exception{
  VoiceLink l=watchLink;if(l==null)throw new java.io.IOException("На телефоне не разрешён сеанс для часов");
  String op=q.getString("op");JSONObject r=new JSONObject().put("sessionId",l.sessionId).put("sessionTitle",l.title);
  if(op.equals("voice_turn")){if(!l.sessionId.equals(q.optString("sessionId")))throw new java.io.IOException("Сеанс часов изменился");JSONObject t=l.submit(q.getString("clientTurnId"),q.getString("text"),q.optBoolean("useContext"),q.optString("intent","chat"));return r.put("message","ПК подтвердил запрос").put("voiceState",t.optString("status")).put("planMode",l.planMode).put("contextAvailable",l.contextAvailable);}
  JSONObject state=l.refresh();r.put("planMode",l.planMode).put("contextAvailable",l.contextAvailable);JSONArray arr=state.getJSONArray("items");JSONObject latest=arr.length()==0?null:arr.optJSONObject(arr.length()-1);
  if(latest==null)return r.put("message","Сеанс открыт; запросов нет");
  String answer=latest.optString("answer","");JSONObject draft=latest.optJSONObject("planDraft");if(draft!=null)answer="Черновик плана: "+draft.optString("title")+" · "+draft.optString("state")+". Принятие только на ПК.";return r.put("voiceState",latest.optString("status")).put("message",answer.isEmpty()?"Статус: "+latest.optString("status"):answer.substring(0,Math.min(1200,answer.length())));
 }
}
