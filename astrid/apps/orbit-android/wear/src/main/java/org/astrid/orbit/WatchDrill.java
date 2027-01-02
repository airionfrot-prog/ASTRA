package org.astrid.orbit;
import android.app.*;import android.content.*;import android.graphics.Color;import android.widget.*;import java.util.*;import org.json.*;
/** Selected cached cards are usable without phone/network; reviews can be confirmed later. */
final class WatchDrill {
 final Watch w;final SharedPreferences prefs;LinearLayout panel;JSONObject deck;JSONArray reviews;boolean revealed=false;String shown="";final Set<String> awaiting=new HashSet<>();
 WatchDrill(Watch watch){w=watch;prefs=w.getSharedPreferences("offline-drill",0);try{deck=new JSONObject(prefs.getString("deck","{}"));reviews=new JSONArray(prefs.getString("reviews","[]"));}catch(JSONException ex){deck=new JSONObject();reviews=new JSONArray();}}
 void attach(LinearLayout body){panel=new LinearLayout(w);panel.setOrientation(1);body.addView(panel);render();}
 void text(String v){TextView t=new TextView(w);t.setTextColor(Color.WHITE);t.setText(v);panel.addView(t);}
 void btn(String title,Runnable run){Button b=new Button(w);b.setAllCaps(false);b.setText(title);b.setOnClickListener(v->run.run());panel.addView(b);}
 void persist(){prefs.edit().putString("deck",deck.toString()).putString("reviews",reviews.toString()).apply();}
 void install(JSONObject d)throws Exception{
  if(!"astrid-drill-v1".equals(d.getString("schema"))||d.toString().getBytes("UTF-8").length>7000)throw new IllegalArgumentException("Некорректная колода");UUID.fromString(d.getString("id"));JSONArray cards=d.getJSONArray("cards");if(cards.length()>8)throw new IllegalArgumentException("До 8 карточек");
  if(!deck.optString("id").isEmpty()&&!deck.optString("id").equals(d.getString("id"))){for(int i=0;i<reviews.length();i++)if(!reviews.getJSONObject(i).optBoolean("synced"))throw new IllegalStateException("Сначала передайте старые повторения или удалите колоду вручную");reviews=new JSONArray();}
  Set<String> unique=new HashSet<>();for(int i=0;i<cards.length();i++){JSONObject c=cards.getJSONObject(i);String id=c.getString("id");if(id.isEmpty()||id.length()>180||!unique.add(id)||c.getString("question").length()>1000||c.getString("answer").length()>2000||c.getString("source").isEmpty()||c.getString("source").length()>500)throw new IllegalArgumentException("Некорректная карточка");}
  deck=d;revealed=false;shown="";persist();w.presence("wow");render();
 }
 JSONObject last(String card){JSONObject out=null;for(int i=0;i<reviews.length();i++){JSONObject v=reviews.optJSONObject(i);if(v!=null&&card.equals(v.optString("cardId"))&&(out==null||v.optLong("at")>=out.optLong("at")))out=v;}return out;}
 void render(){if(panel==null)return;panel.removeAllViews();text("Офлайн-карточки");btn("Получить выбранную колоду",()->{new AlertDialog.Builder(w).setTitle("Сохранить до 8 карточек на часах?").setNegativeButton("Отмена",null).setPositiveButton("Получить",(d,i)->w.send("drill_deck","")).show();});
  if(!deck.has("cards")){text("Нет сохранённой колоды");return;}text(deck.optString("subject"));btn("Передать повторения телефону",()->{
   try{if(w.active!=null){text("Дождитесь предыдущей квитанции");return;}JSONObject data=payload();if(data.getJSONArray("reviews").length()==0){text("Нет неподтверждённых повторений");return;}w.send("drill_sync","");}catch(Exception e){text("Невозможно подготовить повторения");}});
  btn("Удалить колоду с часов",()->new AlertDialog.Builder(w).setTitle("Удалить локальную колоду и ещё не переданные повторения?").setNegativeButton("Нет",null).setPositiveButton("Удалить",(d,i)->{deck=new JSONObject();reviews=new JSONArray();awaiting.clear();persist();w.presence("shy");render();}).show());
  JSONArray a=deck.optJSONArray("cards");JSONObject chosen=null;int n=a==null?0:a.length();long now=System.currentTimeMillis();for(int i=0;i<n;i++){JSONObject c=a.optJSONObject(i);if(c==null)continue;JSONObject v=last(c.optString("id"));if(v==null||v.optLong("due")<=now){chosen=c;break;}}
  if(chosen==null){text("Нет карточек к повторению сейчас");return;}final JSONObject card=chosen;String id=card.optString("id");if(!id.equals(shown)){shown=id;revealed=false;}text(card.optString("question"));
  if(!revealed){btn("Эталон",()->{revealed=true;render();});return;}text(card.optString("answer"));text("Источник: "+card.optString("source"));
  for(String value:new String[]{"Повторить","Знаю"})btn(value,()->{try{
   JSONObject prev=last(id);int prior=prev==null?card.optInt("interval",1):prev.optInt("interval",1),interval=DrillMath.interval(prior,value.equals("Знаю"));long at=System.currentTimeMillis();
   if(reviews.length()>=300){outer:for(int k=0;k<reviews.length();k++){JSONObject older=reviews.optJSONObject(k);if(!older.optBoolean("synced"))continue;for(int j=k+1;j<reviews.length();j++)if(older.optString("cardId").equals(reviews.optJSONObject(j).optString("cardId"))){reviews.remove(k);break outer;}}}
   if(reviews.length()>=300){text("Сначала синхронизируйте повторения");return;}
   reviews.put(new JSONObject().put("id",UUID.randomUUID().toString()).put("cardId",id).put("at",at).put("known",value.equals("Знаю")).put("interval",interval).put("due",DrillMath.due(at,interval)).put("synced",false));persist();w.presence(value.equals("Знаю")?"happy":"done");revealed=false;shown="";render();
  }catch(Exception e){text("Повторение не сохранено");}});
 }
 JSONObject payload()throws Exception{
  JSONArray pending=new JSONArray();awaiting.clear();for(int i=0;i<reviews.length()&&pending.length()<20;i++){JSONObject r=reviews.getJSONObject(i);if(r.optBoolean("synced"))continue;pending.put(new JSONObject().put("id",r.getString("id")).put("cardId",r.getString("cardId")).put("at",r.getLong("at")).put("known",r.getBoolean("known")));awaiting.add(r.getString("id"));}
  return new JSONObject().put("deckId",deck.getString("id")).put("reviews",pending);
 }
 void acknowledged(){for(int i=0;i<reviews.length();i++){JSONObject r=reviews.optJSONObject(i);if(r!=null&&awaiting.contains(r.optString("id")))try{r.put("synced",true);}catch(JSONException ignored){}}awaiting.clear();persist();w.presence("done");render();}
}
