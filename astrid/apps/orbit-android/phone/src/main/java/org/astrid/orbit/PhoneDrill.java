package org.astrid.orbit;
import android.app.*;import android.content.*;import android.net.Uri;import android.widget.*;import java.io.*;import java.util.*;import org.json.*;
/** Offline deck import is opt-in. Answers are source-provided; grading is self-assessment. */
final class PhoneDrill {
 final Phone p;JSONObject current=null;boolean revealed=false;String shownId="";
 PhoneDrill(Phone p){this.p=p;}
 static JSONObject validated(JSONObject d)throws Exception{
  if(!"astrid-drill-v1".equals(d.getString("schema")))throw new IOException("Неизвестный формат колоды");
  String id=UUID.fromString(d.getString("id")).toString(),subject=d.getString("subject");
  if(subject.trim().isEmpty()||subject.length()>300)throw new IOException("Название дисциплины");
  JSONArray cards=d.getJSONArray("cards"),out=new JSONArray();if(cards.length()<1||cards.length()>100)throw new IOException("От 1 до 100 карточек");
  Set<String> seen=new HashSet<>();for(int i=0;i<cards.length();i++){JSONObject v=cards.getJSONObject(i);String k=v.getString("id"),question=v.getString("question"),answer=v.getString("answer"),source=v.getString("source");
   if(k.isEmpty()||k.length()>180||!seen.add(k)||question.trim().isEmpty()||question.length()>1000||answer.trim().isEmpty()||answer.length()>2000||source.trim().isEmpty()||source.length()>500||v.getInt("revision")<1)throw new IOException("Некорректная карточка");
   out.put(new JSONObject().put("id",k).put("revision",v.getInt("revision")).put("question",question).put("answer",answer).put("source",source));}
  return new JSONObject().put("schema","astrid-drill-v1").put("id",id).put("subject",subject).put("cards",out);
 }
 void importFile(Uri uri){try{JSONObject deck=validated(new JSONObject(new String(OrbitTransfer.read(p.getContentResolver().openInputStream(uri),128*1024),"UTF-8")));
  new AlertDialog.Builder(p).setTitle("Сохранить офлайн-колоду?").setMessage(deck.getString("subject")+" · "+deck.getJSONArray("cards").length()+" карточек. Эталоны не генерируются.").setNegativeButton("Отмена",null).setPositiveButton("Импортировать",(d,w)->{
   try{p.db.putDrill(deck);p.presence("wow");OrbitNotice.post(p,"materials","deck-"+deck.getString("id"),"Сохранена выбранная офлайн-колода");current=null;shownId="";p.render();}catch(Exception e){p.note("Не удалось сохранить колоду");}
  }).show();
 }catch(Exception e){p.note("Некорректный файл колоды");}}
 void display(){p.body.addView(p.text("Офлайн-повторение",21));p.btn(p.body,"Импортировать выбранную колоду",()->p.startActivityForResult(new Intent(Intent.ACTION_OPEN_DOCUMENT).setType("application/json").addCategory(Intent.CATEGORY_OPENABLE),42));
  JSONArray decks=p.db.drillDecks();if(decks.length()==0){p.body.addView(p.text("Добавьте экспорт вопросов из Study. Без сети.",14));return;}
  for(int i=0;i<decks.length();i++){JSONObject deck=decks.optJSONObject(i);if(deck==null)continue;p.btn(p.body,deck.optString("subject")+' '+deck.optJSONArray("cards").length()+" карточек",()->{current=deck;shownId="";revealed=false;p.render();});}
  if(current==null)return;String id=current.optString("id");JSONArray cards=current.optJSONArray("cards");JSONObject next=null;long earliest=Long.MAX_VALUE,now=System.currentTimeMillis();for(int i=0;i<cards.length();i++){JSONObject c=cards.optJSONObject(i);long due=p.db.drillDue(id,c.optString("id"));if(due<=now&&due<earliest){next=c;earliest=due;}}
  p.body.addView(p.text(current.optString("subject"),18));for(String label:new String[]{"Разрешить текущую колоду для часов","Отозвать колоду с часов"})p.btn(p.body,label,()->{
   if(label.startsWith("Отозвать")){p.getSharedPreferences("prefs",0).edit().remove("watchDrillDeck").apply();p.presence("shy");p.note("Новые копии не выдаются; старую копию удалите на часах");return;}
   if(!p.getSharedPreferences("prefs",0).getBoolean("watch",false)){p.note("Сначала разрешите свои часы");return;}
   new AlertDialog.Builder(p).setTitle("Выдать до 8 карточек выбранной колоды своим часам?").setMessage(current.optString("subject")+"\nЧасы смогут хранить их офлайн.").setNegativeButton("Отмена",null).setPositiveButton("Разрешить",(d,w)->{p.getSharedPreferences("prefs",0).edit().putString("watchDrillDeck",id).apply();p.presence("love");p.note("Колода разрешена для новых запросов часов");}).show();
  });
  if(next==null){p.body.addView(p.text("На данный момент нет карточек к повторению",15));return;}
  String cardId=next.optString("id");if(!cardId.equals(shownId)){shownId=cardId;revealed=false;}JSONObject chosen=next;
  p.body.addView(p.text(chosen.optString("question"),19));
  if(!revealed){p.btn(p.body,"Показать эталон",()->{revealed=true;p.render();});return;}
  p.body.addView(p.text(chosen.optString("answer"),16));p.body.addView(p.text("Источник: "+chosen.optString("source"),12));for(String grade:new String[]{"Повторить","Знаю"})p.btn(p.body,grade,()->{boolean known=grade.equals("Знаю");try{p.db.reviewDrill(UUID.randomUUID().toString(),id,cardId,System.currentTimeMillis(),known);Remind.drillSchedule(p,id,cardId,p.db.drillDue(id,cardId));p.presence(known?"happy":"done");revealed=false;shownId="";p.render();}catch(Exception e){p.note("Повторение не сохранено");}});
 }
 static JSONObject forWatch(Context c,Stock db)throws Exception{
  String id=c.getSharedPreferences("prefs",0).getString("watchDrillDeck","");
  JSONObject deck=db.drillDeck(id);if(deck==null)throw new IOException("Колода не разрешена");JSONArray source=deck.getJSONArray("cards"),out=new JSONArray();
  long now=System.currentTimeMillis();for(int i=0;i<source.length()&&out.length()<8;i++){JSONObject v=source.getJSONObject(i);if(db.drillDue(id,v.getString("id"))>now)continue;out.put(new JSONObject(v.toString()).put("interval",db.drillInterval(id,v.getString("id"))));if(out.toString().getBytes("UTF-8").length>5500){out.remove(out.length()-1);break;}}
  return new JSONObject().put("schema","astrid-drill-v1").put("id",id).put("subject",deck.getString("subject")).put("cards",out);
 }
 static void syncWatch(Context c,Stock db,JSONObject q)throws Exception{
  String id=q.getString("deckId"),approved=c.getSharedPreferences("prefs",0).getString("watchDrillDeck","");if(!id.equals(approved)||db.drillDeck(id)==null)throw new IOException("Колода больше не разрешена");
  JSONArray rows=q.getJSONArray("reviews");if(rows.length()>50)throw new IOException("Лимит");for(int i=0;i<rows.length();i++){JSONObject v=rows.getJSONObject(i);db.reviewDrill(v.getString("id"),id,v.getString("cardId"),v.getLong("at"),v.getBoolean("known"));Remind.drillSchedule(c,id,v.getString("cardId"),db.drillDue(id,v.getString("cardId")));}
 }
}
