package org.astrid.orbit;

import android.app.AlertDialog;
import android.text.InputType;
import android.widget.*;
import java.util.*;
import org.json.*;

/** One explicitly paired, expiring selected-record scope. No token, snapshots
 * or remote draft are persisted to device storage. No direct mutation API. */
final class PhoneRecords {
 private final Phone p;
 private OrbitTransfer link;
 private String grantId="";
 private long expires=0;
 private JSONArray items=new JSONArray(),proposals=new JSONArray();
 private JSONObject pending;
 private boolean busy,fresh;
 private AlertDialog visible;
 private final android.os.Handler expiryTimer=new android.os.Handler(android.os.Looper.getMainLooper());
 private final Runnable expire=this::expireNow;
 private void expireNow(){destroy();p.note("Разрешение ORBIT истекло");}
 private void scheduleExpiry(long until){expiryTimer.removeCallbacks(expire);expiryTimer.postDelayed(expire,Math.max(1,(until-System.currentTimeMillis()/1000)*1000));}
 private void showDialog(AlertDialog dialog){visible=dialog;dialog.show();}
 private String status="Нет выбранного разрешения ПК.";
 PhoneRecords(Phone p){this.p=p;}
 void destroy(){expiryTimer.removeCallbacks(expire);if(visible!=null){visible.dismiss();visible=null;}link=null;pending=null;items=new JSONArray();proposals=new JSONArray();grantId="";expires=0;busy=false;fresh=false;}
 private TextView label(String s){TextView v=new TextView(p);v.setText(s);v.setTextSize(15);v.setPadding(p.dp(8),p.dp(5),p.dp(8),p.dp(5));return v;}
 private LinearLayout column(){LinearLayout l=new LinearLayout(p);l.setOrientation(1);l.setPadding(p.dp(12),p.dp(6),p.dp(12),p.dp(6));return l;}
 private ScrollView scroll(LinearLayout l){ScrollView s=new ScrollView(p);s.addView(l);return s;}
 private boolean active(){return link!=null&&expires>System.currentTimeMillis()/1000;}
 void open(){if(busy){p.note("Дождитесь ответа выбранного ПК");return;}if(!active()){destroy();pair();return;}show();}
 private void pair(){
  LinearLayout fields=column();EditText url=new EditText(p),token=new EditText(p);url.setHint("https://адрес-ПК:9448");url.setSingleLine(true);url.setInputType(InputType.TYPE_CLASS_TEXT|InputType.TYPE_TEXT_VARIATION_URI);token.setHint("Временный код выбранного relay");token.setSingleLine(true);token.setInputType(InputType.TYPE_CLASS_TEXT|InputType.TYPE_TEXT_VARIATION_PASSWORD);
  fields.addView(label("Разрешение создаётся владельцем на ПК. Используйте его настоящий HTTPS-адрес. Сертификат проверяется системой Android; код не сохраняется."));fields.addView(url);fields.addView(token);
  showDialog(new AlertDialog.Builder(p).setTitle("Выбранные записи ПК · ORBIT").setView(fields).setNegativeButton("Отмена",null).setPositiveButton("Проверить выбранный relay",(d,i)->{
   String a=url.getText().toString().trim(),b=token.getText().toString().trim();token.setText("");busy=true;
   new Thread(()->{try{OrbitTransfer candidate=new OrbitTransfer(a,b);JSONObject state=VoiceLink.request(candidate,"/v1/records",null);p.runOnUiThread(()->{
    if(p.isDestroyed())return;busy=false;
    try{install(candidate,state,true);}catch(Exception e){destroy();p.note("Разрешение не подтверждено");}
   });}catch(Exception e){fail("Не удалось подтвердить выбранный HTTPS relay");}}).start();
  }).create());
 }
 private void install(OrbitTransfer candidate,JSONObject state,boolean review)throws Exception{
  String id=UUID.fromString(state.getString("grantId")).toString();long until=state.getLong("expires");JSONArray rows=state.getJSONArray("items"),ops=state.getJSONArray("proposals");
  if(!state.optBoolean("reviewRequired")||until<=System.currentTimeMillis()/1000||until>System.currentTimeMillis()/1000+1200||rows.length()>20||ops.length()>64)throw new IllegalArgumentException();
  for(int n=0;n<rows.length();n++){JSONObject item=rows.getJSONObject(n);String kind=item.getString("kind"),key=item.getString("id"),hash=item.getString("digest");if(!Arrays.asList("native","calendar-event","calendar-task").contains(kind)||key.length()>180||item.getLong("revision")<1||!hash.matches("[a-f0-9]{64}")||item.getJSONObject("fields").toString().length()>28000)throw new IllegalArgumentException();}
  if(review){scheduleExpiry(until);showDialog(new AlertDialog.Builder(p).setTitle("Выбрать это разрешение ПК?").setMessage(id+"\n"+rows.length()+" выбранных карточек. На телефон передаются только они. Правки требуют подтверждения ПК.").setNegativeButton("Отмена",(d,i)->destroy()).setPositiveButton("Открыть",(d,i)->{link=candidate;grantId=id;expires=until;items=rows;proposals=ops;fresh=true;status="Разрешение подтверждено · правки только на проверку.";scheduleExpiry(until);show();}).create());}
  else{if(link!=candidate||!grantId.equals(id)||until>expires)throw new IllegalArgumentException();expires=until;scheduleExpiry(until);items=rows;proposals=ops;fresh=true;if(pending!=null){String wanted=pending.optString("requestId");for(int n=0;n<ops.length();n++){JSONObject x=ops.optJSONObject(n);if(x!=null&&wanted.equals(x.optString("proposalId"))){pending=null;break;}}}show();}
 }
 private void fail(String s){p.runOnUiThread(()->{if(p.isDestroyed())return;busy=false;status=s;fresh=false;items=new JSONArray();proposals=new JSONArray();p.note(s);if(active())show();});}
 private void show(){
  if(!active()){destroy();p.note("Разрешение завершилось. Создайте новое на ПК.");return;}LinearLayout l=column();l.addView(label(status));l.addView(label("Доступ до "+new java.text.SimpleDateFormat("HH:mm:ss",Locale.ROOT).format(new Date(expires*1000))+" · "+items.length()+" карточек."));
  final AlertDialog dialog=new AlertDialog.Builder(p).setTitle("Выбранные записи ORBIT").setView(scroll(l)).setNegativeButton("Закрыть",null).create();
  p.btn(l,"Обновить с выбранного ПК",()->{dialog.dismiss();refresh();});p.btn(l,"Отсоединить временное разрешение",()->{destroy();dialog.dismiss();p.note("Данные сеанса удалены из памяти телефона");});
  if(pending!=null){p.btn(l,"Повторить неподтверждённое предложение",()->{dialog.dismiss();submit(pending);});if(fresh)p.btn(l,"Отбросить локальный черновик",()->{dialog.dismiss();showDialog(new AlertDialog.Builder(p).setTitle("Отбросить только локальную копию?").setMessage("Это не отменяет предложение, если ПК уже получил его. Сначала проверьте список предложений ПК.").setNegativeButton("Отмена",(d,i)->show()).setPositiveButton("Отбросить",(d,i)->{pending=null;show();}).create());});}
  for(int n=0;n<items.length();n++){JSONObject item=items.optJSONObject(n);if(item==null)continue;JSONObject f=item.optJSONObject("fields");if(f==null)continue;String title=f.optString("title"),kind=item.optString("entityKind");
   l.addView(label(kind+" · "+title+" · v"+item.optLong("revision")));String body=f.optString("body",f.optString("description",""));if(!body.isEmpty())l.addView(label(body.substring(0,Math.min(body.length(),2000))+(body.length()>2000?"… (показано 2000 из "+body.length()+")":"")));
   if(f.has("date"))l.addView(label(f.optString("date")+" "+f.optString("time")));if(f.has("start"))l.addView(label(f.optString("start")+" – "+f.optString("end")));
   if(item.optBoolean("editable")&&pending==null)p.btn(l,"Предложить правку · "+title,()->{dialog.dismiss();edit(item);});else l.addView(label(item.optBoolean("editable")?"Сначала разрешите неподтверждённое предложение.":"Только просмотр (защищённое событие)"));
  }
  for(int n=0;n<proposals.length();n++){JSONObject q=proposals.optJSONObject(n);if(q!=null)l.addView(label("Предложение "+q.optString("proposalId").substring(0,Math.min(8,q.optString("proposalId").length()))+" · "+q.optString("status")));}
  showDialog(dialog);
 }
 private void refresh(){if(!active()||busy)return;OrbitTransfer from=link;busy=true;new Thread(()->{try{JSONObject state=VoiceLink.request(from,"/v1/records",null);p.runOnUiThread(()->{if(p.isDestroyed()||link!=from)return;busy=false;try{status="Получены актуальные выбранные редакции.";install(from,state,false);}catch(Exception e){destroy();p.note("Разрешение изменилось или истекло");}});}catch(Exception e){p.runOnUiThread(()->{if(p.isDestroyed()||link!=from)return;destroy();p.note("ПК не подтвердил действующее разрешение; локальный просмотр закрыт");});}}).start();}
 private static Set<String> allowed(String kind){if("native".equals(kind))return new LinkedHashSet<>(Arrays.asList("title","body","status"));if("calendar-task".equals(kind))return new LinkedHashSet<>(Arrays.asList("title","date","time","minutes","done"));return new LinkedHashSet<>(Arrays.asList("title","location","description","start","end","timezone","allDay"));}
 private static String labelField(String key){switch(key){case "title":return "Название";case "body":return "Текст";case "status":return "Статус (todo / doing / done)";case "location":return "Место";case "description":return "Описание";case "start":return "Начало ISO";case "end":return "Конец ISO";case "timezone":return "Часовой пояс";case "allDay":return "Весь день";case "date":return "Дата";case "time":return "Время HH:MM";case "minutes":return "Минуты";case "done":return "Выполнено";default:return key;}}
 private void edit(JSONObject item){
  if(!active()||!item.optBoolean("editable"))return;JSONObject f=item.optJSONObject("fields");if(f==null)return;LinearLayout form=column();Map<String,EditText> text=new LinkedHashMap<>();Map<String,CheckBox> flags=new LinkedHashMap<>();
  for(String k:allowed(item.optString("kind"))){if(!f.has(k))continue;Object value=f.opt(k);form.addView(label(labelField(k)));if(value instanceof Boolean){CheckBox box=new CheckBox(p);box.setChecked((Boolean)value);flags.put(k,box);form.addView(box);}else{EditText e=new EditText(p);e.setText(value==null||JSONObject.NULL.equals(value)?"":String.valueOf(value));e.setMaxLines("body".equals(k)||"description".equals(k)?8:2);if("minutes".equals(k))e.setInputType(InputType.TYPE_CLASS_NUMBER);text.put(k,e);form.addView(e);}}
  showDialog(new AlertDialog.Builder(p).setTitle("Предложить правку · "+f.optString("title")).setView(scroll(form)).setNegativeButton("Отмена",(d,i)->show()).setPositiveButton("Проверить изменения",(d,i)->{
   try{JSONObject changes=new JSONObject();for(Map.Entry<String,EditText> entry:text.entrySet()){String k=entry.getKey(),v=entry.getValue().getText().toString();Object old=f.opt(k),x="minutes".equals(k)?(v.trim().isEmpty()?JSONObject.NULL:Integer.valueOf(v)):v;if(v.length()>12000)throw new IllegalArgumentException();if(!Objects.equals(old,x)&&!(JSONObject.NULL.equals(old)&&v.isEmpty()))changes.put(k,x);}for(Map.Entry<String,CheckBox> entry:flags.entrySet())if(f.optBoolean(entry.getKey())!=entry.getValue().isChecked())changes.put(entry.getKey(),entry.getValue().isChecked());
    if(changes.length()==0){p.note("Нет изменений");show();return;}JSONObject q=new JSONObject().put("requestId",UUID.randomUUID().toString()).put("kind",item.getString("kind")).put("id",item.getString("id")).put("baseRevision",item.getLong("revision")).put("baseDigest",item.getString("digest")).put("fields",changes);
    showDialog(new AlertDialog.Builder(p).setTitle("Передать только это предложение?").setMessage("База v"+item.optLong("revision")+"\n"+changes.toString(2)+"\nПК должен отдельно принять изменения.").setNegativeButton("Отмена",(x,y)->show()).setPositiveButton("Предложить",(x,y)->{pending=q;submit(q);}).create());
   }catch(Exception e){p.note("Проверьте значения полей");show();}
  }).create());
 }
 private void submit(JSONObject q){if(!active()||busy||q==null)return;OrbitTransfer from=link;busy=true;fresh=false;new Thread(()->{try{JSONObject receipt=VoiceLink.request(from,"/v1/records/propose",q);if(!receipt.optBoolean("reviewRequired")||!q.getString("requestId").equals(receipt.getString("proposalId")))throw new IllegalArgumentException();p.runOnUiThread(()->{if(p.isDestroyed()||link!=from)return;busy=false;pending=null;status="Предложение подтверждено relay: "+receipt.optString("status")+". Ожидается проверка на ПК.";refresh();});}catch(Exception e){p.runOnUiThread(()->{if(p.isDestroyed()||link!=from)return;busy=false;status="Результат не подтверждён: обновите список или повторите тот же ID предложения";items=new JSONArray();proposals=new JSONArray();p.note(status);if(active())show();});}}).start();}
}
