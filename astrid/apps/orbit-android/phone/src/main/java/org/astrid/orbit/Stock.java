package org.astrid.orbit;

import android.content.*;
import android.database.*;
import android.database.sqlite.*;
import java.util.UUID;
import org.json.*;

/** Private per-install database. Audio originals are never removed by projection updates. */
final class Stock extends SQLiteOpenHelper {
  Stock(Context c) {
    super(c, "orbit.sqlite", null, 2);
  }

  public void onCreate(SQLiteDatabase d) {
    d.execSQL(
        "CREATE TABLE entry(id TEXT PRIMARY KEY,kind TEXT NOT NULL,title TEXT NOT NULL,body TEXT"
            + " NOT NULL,stamp INTEGER NOT NULL,parent TEXT,ms INTEGER DEFAULT 0,file TEXT,state"
            + " TEXT)");
    d.execSQL("CREATE INDEX relations ON entry(parent,ms)");
    d.execSQL("CREATE TABLE received(key TEXT PRIMARY KEY, stamp INTEGER NOT NULL)");
    addDrillTables(d);
  }

  public void onUpgrade(SQLiteDatabase d, int x, int y) {
    if(x==1&&y==2){addDrillTables(d);return;}throw new IllegalStateException("Unsupported migration");
  }

  static void addDrillTables(SQLiteDatabase d){
    d.execSQL("CREATE TABLE IF NOT EXISTS drill_deck(id TEXT PRIMARY KEY,data TEXT NOT NULL,created INTEGER NOT NULL)");
    d.execSQL("CREATE TABLE IF NOT EXISTS drill_review(deck_id TEXT NOT NULL,card_id TEXT NOT NULL,due INTEGER NOT NULL,interval INTEGER NOT NULL,updated INTEGER NOT NULL,known INTEGER NOT NULL,PRIMARY KEY(deck_id,card_id))");
  }
  void putDrill(JSONObject deck)throws Exception{
    String id=UUID.fromString(deck.getString("id")).toString();JSONObject old=drillDeck(id);if(old!=null){if(!old.toString().equals(deck.toString()))throw new IllegalArgumentException("Колода с этим ID изменилась");return;}
    ContentValues v=new ContentValues();v.put("id",id);v.put("data",deck.toString());v.put("created",System.currentTimeMillis());getWritableDatabase().insertOrThrow("drill_deck",null,v);
  }
  JSONObject drillDeck(String id){try(Cursor c=getReadableDatabase().rawQuery("SELECT data FROM drill_deck WHERE id=?",new String[]{id})){if(c.moveToFirst())try{return new JSONObject(c.getString(0));}catch(JSONException e){throw new IllegalStateException(e);}return null;}}
  JSONArray drillDecks(){JSONArray out=new JSONArray();try(Cursor c=getReadableDatabase().rawQuery("SELECT data FROM drill_deck ORDER BY created DESC LIMIT 100",null)){while(c.moveToNext())try{out.put(new JSONObject(c.getString(0)));}catch(JSONException e){throw new IllegalStateException(e);}}return out;}
  long drillDue(String deck,String card){try(Cursor c=getReadableDatabase().rawQuery("SELECT due FROM drill_review WHERE deck_id=? AND card_id=?",new String[]{deck,card})){return c.moveToFirst()?c.getLong(0):0;}}
  int drillInterval(String deck,String card){try(Cursor c=getReadableDatabase().rawQuery("SELECT interval FROM drill_review WHERE deck_id=? AND card_id=?",new String[]{deck,card})){return c.moveToFirst()?c.getInt(0):1;}}
  JSONArray futureReviews(){JSONArray out=new JSONArray();try(Cursor c=getReadableDatabase().rawQuery("SELECT deck_id,card_id,due FROM drill_review WHERE due>0 ORDER BY due LIMIT 1000",null)){while(c.moveToNext())try{out.put(new JSONObject().put("deckId",c.getString(0)).put("cardId",c.getString(1)).put("due",c.getLong(2)));}catch(JSONException e){throw new IllegalStateException(e);}}return out;}
  void reviewDrill(String receipt,String deck,String card,long at,boolean known)throws Exception{
    if(!UUID.fromString(receipt).toString().equals(receipt)||!UUID.fromString(deck).toString().equals(deck))throw new IllegalArgumentException("Некорректный ID");long now=System.currentTimeMillis();if(at<now-366L*86400000L||at>now+5*60000L)throw new IllegalArgumentException("Время повторения недостоверно");JSONObject doc=drillDeck(deck);if(doc==null)throw new IllegalArgumentException("Нет колоды");JSONArray arr=doc.getJSONArray("cards");boolean found=false;for(int i=0;i<arr.length();i++)if(card.equals(arr.getJSONObject(i).getString("id")))found=true;if(!found)throw new IllegalArgumentException("Нет карточки");
    SQLiteDatabase db=getWritableDatabase();db.beginTransaction();try{ContentValues marker=new ContentValues();marker.put("key","drill:"+receipt);marker.put("stamp",now);if(db.insertWithOnConflict("received",null,marker,SQLiteDatabase.CONFLICT_IGNORE)==-1){db.setTransactionSuccessful();return;}
      int interval=1;long previous=0;try(Cursor c=db.rawQuery("SELECT interval,updated FROM drill_review WHERE deck_id=? AND card_id=?",new String[]{deck,card})){if(c.moveToFirst()){interval=c.getInt(0);previous=c.getLong(1);}}
      if(at>=previous){int next=DrillMath.interval(interval,known);ContentValues v=new ContentValues();v.put("deck_id",deck);v.put("card_id",card);v.put("updated",at);v.put("known",known?1:0);v.put("interval",next);v.put("due",DrillMath.due(at,next));db.insertWithOnConflict("drill_review",null,v,SQLiteDatabase.CONFLICT_REPLACE);}db.setTransactionSuccessful();
    }finally{db.endTransaction();}
  }
  String add(
      String kind, String title, String body, String parent, long ms, String file, String state) {
    String id = UUID.randomUUID().toString();
    ContentValues v = new ContentValues();
    v.put("id", id);
    v.put("kind", kind);
    v.put("title", title);
    v.put("body", body);
    v.put("stamp", System.currentTimeMillis());
    v.put("parent", parent);
    v.put("ms", ms);
    v.put("file", file);
    v.put("state", state);
    getWritableDatabase().insertOrThrow("entry", null, v);
    return id;
  }

  void state(String id, String state, long ms) {
    ContentValues v = new ContentValues();
    v.put("state", state);
    v.put("ms", ms);
    getWritableDatabase().update("entry", v, "id=?", new String[] {id});
  }

  boolean fresh(String id) {
    ContentValues v = new ContentValues();
    v.put("key", id);
    v.put("stamp", System.currentTimeMillis());
    return getWritableDatabase()
            .insertWithOnConflict("received", null, v, SQLiteDatabase.CONFLICT_IGNORE)
        != -1;
  }

  JSONArray list(String kind) {
    JSONArray out = new JSONArray();
    String sql =
        "SELECT id,kind,title,body,stamp,parent,ms,file,state FROM entry "
            + (kind == null ? "" : "WHERE kind=? ")
            + "ORDER BY stamp DESC LIMIT 100";
    try (Cursor c =
        getReadableDatabase().rawQuery(sql, kind == null ? null : new String[] {kind})) {
      while (c.moveToNext()) {
        JSONObject o = new JSONObject();
        try {
          for (int j = 0; j < c.getColumnCount(); j++)
            if (!c.isNull(j))
              o.put(
                  c.getColumnName(j),
                  c.getType(j) == Cursor.FIELD_TYPE_INTEGER ? c.getLong(j) : c.getString(j));
        } catch (JSONException e) {
          throw new IllegalStateException(e);
        }
        out.put(o);
      }
    }
    return out;
  }

  JSONArray recordingMarks(String parent) {
    JSONArray out = new JSONArray();
    try (Cursor c =
        getReadableDatabase()
            .rawQuery(
                "SELECT id,kind,ms,file,body FROM entry WHERE parent=? AND kind IN"
                    + " ('Bookmark','Photo') ORDER BY ms,id LIMIT 501",
                new String[] {parent})) {
      while (c.moveToNext()) {
        try {
          JSONObject row = new JSONObject();
          row.put("id", c.getString(0));
          row.put("kind", c.getString(1));
          row.put("ms", c.getLong(2));
          row.put("file", c.getString(3));
          row.put("body", c.getString(4));
          out.put(row);
        } catch (JSONException e) {
          throw new IllegalStateException(e);
        }
      }
    }
    return out;
  }

  java.util.List<JSONObject> openReminders() {
    java.util.List<JSONObject> out = new java.util.ArrayList<>();
    try (Cursor c =
        getReadableDatabase()
            .rawQuery(
                "SELECT id,title,ms,state FROM entry WHERE kind='Task' AND state<>'done' AND ms>0"
                    + " ORDER BY ms LIMIT 2000",
                null)) {
      while (c.moveToNext())
        try {
          out.add(
              new JSONObject()
                  .put("id", c.getString(0))
                  .put("title", c.getString(1))
                  .put("ms", c.getLong(2))
                  .put("state", c.getString(3)));
        } catch (JSONException e) {
          throw new IllegalStateException(e);
        }
    }
    return out;
  }

  JSONObject findTask(String id) {
    try (Cursor c =
        getReadableDatabase()
            .rawQuery(
                "SELECT id,title,ms,state FROM entry WHERE kind='Task' AND id=?",
                new String[] {id})) {
      if (c.moveToFirst())
        try {
          return new JSONObject()
              .put("id", c.getString(0))
              .put("title", c.getString(1))
              .put("ms", c.getLong(2))
              .put("state", c.getString(3));
        } catch (JSONException e) {
          throw new IllegalStateException(e);
        }
      return null;
    }
  }

  void recover() {
    getWritableDatabase()
        .execSQL(
            "UPDATE entry SET state='interrupted' WHERE kind='Recording' AND state='capturing'");
  }
}
