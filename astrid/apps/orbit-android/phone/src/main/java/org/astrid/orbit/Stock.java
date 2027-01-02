package org.astrid.orbit;

import android.content.*;
import android.database.*;
import android.database.sqlite.*;
import java.util.UUID;
import org.json.*;

/** Private per-install database. Audio originals are never removed by projection updates. */
final class Stock extends SQLiteOpenHelper {
  Stock(Context c) {
    super(c, "orbit.sqlite", null, 1);
  }

  public void onCreate(SQLiteDatabase d) {
    d.execSQL(
        "CREATE TABLE entry(id TEXT PRIMARY KEY,kind TEXT NOT NULL,title TEXT NOT NULL,body TEXT"
            + " NOT NULL,stamp INTEGER NOT NULL,parent TEXT,ms INTEGER DEFAULT 0,file TEXT,state"
            + " TEXT)");
    d.execSQL("CREATE INDEX relations ON entry(parent,ms)");
    d.execSQL("CREATE TABLE received(key TEXT PRIMARY KEY, stamp INTEGER NOT NULL)");
  }

  public void onUpgrade(SQLiteDatabase d, int x, int y) {
    throw new IllegalStateException("Unsupported migration");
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
