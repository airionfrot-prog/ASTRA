package org.astrid.orbit;
import java.io.*;
import java.util.UUID;
import javax.net.ssl.HttpsURLConnection;
import org.json.*;

/** One short-lived, explicitly selected relay conversation. No token is persisted. */
final class VoiceLink {
 final OrbitTransfer transfer;
 final String sessionId,title;
 final boolean localOnly; boolean planMode=false,contextAvailable=false,remoteRunControl=false;
 private VoiceLink(OrbitTransfer transfer,JSONObject info)throws Exception{
  this.transfer=transfer;JSONObject s=info.getJSONObject("session");
  sessionId=UUID.fromString(s.getString("id")).toString();title=s.getString("title");
  if(title.isEmpty()||title.length()>300||!s.optBoolean("shared"))throw new IOException("Сеанс не разрешён");
  localOnly=s.optBoolean("localOnly");updateScope(s);
 }
 private void updateScope(JSONObject s){remoteRunControl=s.optBoolean("remoteRunControl");planMode=s.optBoolean("planMode");JSONObject c=s.optJSONObject("context");contextAvailable=c!=null&&c.optBoolean("available")&&c.optBoolean("shareWithCompanion");}
 static JSONObject request(OrbitTransfer transfer,String path,JSONObject body)throws Exception{
  HttpsURLConnection c=transfer.connect(path,body==null?"GET":"POST");
  c.setReadTimeout(12000);
  try{
   if(body!=null){byte[] data=body.toString().getBytes("UTF-8");if(data.length>20000)throw new IOException("Запрос слишком длинный");c.setDoOutput(true);c.setFixedLengthStreamingMode(data.length);c.setRequestProperty("Content-Type","application/json");try(OutputStream out=c.getOutputStream()){out.write(data);}}
   int code=c.getResponseCode();if(code!=200)throw new IOException("Сеанс не подтверждён: "+code);
   return new JSONObject(new String(OrbitTransfer.read(c.getInputStream(),600000),"UTF-8"));
  }finally{c.disconnect();}
 }
 static VoiceLink inspect(String url,String token)throws Exception{
  OrbitTransfer t=new OrbitTransfer(url,token);
  return new VoiceLink(t,request(t,"/v1/conversation",null));
 }
 JSONObject refresh()throws Exception{
  JSONObject r=request(transfer,"/v1/conversation",null),s=r.getJSONObject("session");
  if(!sessionId.equals(s.optString("id"))||!title.equals(s.optString("title"))||!s.optBoolean("shared"))throw new IOException("Выбранный сеанс изменился или закрыт");
  updateScope(s);return r;
 }
 JSONObject submit(String id,String text)throws Exception{return submit(id,text,false,"chat");}
 JSONObject submit(String id,String text,boolean useContext,String intent)throws Exception{
  UUID.fromString(id);if(text.trim().isEmpty()||text.length()>3500)throw new IOException("Запрос 1–3500 символов");
  refresh(); // Confirm same exact selected relay scope before sending.
  if(useContext&&!contextAvailable||"plan".equals(intent)&&!planMode||!"plan".equals(intent)&&!"chat".equals(intent))throw new IOException("Выбранный контекст или режим больше не разрешён");
  JSONObject r=request(transfer,"/v1/conversation/turn",new JSONObject().put("clientTurnId",id).put("text",text).put("useContext",useContext).put("intent",intent));
  JSONObject t=r.getJSONObject("turn");
  if(!id.equals(t.optString("clientTurnId")))throw new IOException("ID запроса не подтверждён");
  return t;
 }
 JSONArray plans()throws Exception{
  refresh();if(!remoteRunControl)return new JSONArray();
  JSONObject r=request(transfer,"/v1/conversation/runs",null);if(!r.optBoolean("remoteControl")){remoteRunControl=false;return new JSONArray();}
  JSONArray rows=r.getJSONArray("items");if(rows.length()>50)throw new IOException("Слишком много планов");for(int i=0;i<rows.length();i++){JSONObject item=rows.getJSONObject(i);UUID.fromString(item.getString("id"));if(!item.optBoolean("remoteControl"))throw new IOException("Управление не подтверждено");}
  return rows;
 }
 JSONObject control(String planId,String command,String requestId)throws Exception{
  UUID.fromString(planId);UUID.fromString(requestId);
  if(!"pause".equals(command)&&!"resume".equals(command)&&!"cancel".equals(command))throw new IOException("Неизвестная команда");
  JSONArray list=plans();boolean found=false;for(int i=0;i<list.length();i++)if(planId.equals(list.getJSONObject(i).optString("id")))found=true;
  if(!remoteRunControl||!found)throw new IOException("План не входит в разрешённую область");
  JSONObject r=request(transfer,"/v1/conversation/run",new JSONObject().put("planId",planId).put("command",command).put("requestId",requestId));JSONObject plan=r.getJSONObject("plan");
  if(!planId.equals(plan.optString("id")))throw new IOException("ID плана не подтверждён");return plan;
 }
 JSONObject cancelOwnTurn(String turnId)throws Exception{
  UUID.fromString(turnId);JSONObject current=refresh();if(!remoteRunControl)throw new IOException("Управление не разрешено");boolean found=false;JSONArray rows=current.getJSONArray("items");for(int i=0;i<rows.length();i++){JSONObject t=rows.getJSONObject(i);if(turnId.equals(t.optString("clientTurnId"))&&("queued".equals(t.optString("status"))||"running".equals(t.optString("status"))))found=true;}
  if(!found)throw new IOException("Запрос не подтверждён или завершён");
  JSONObject r=request(transfer,"/v1/conversation/run",new JSONObject().put("turnId",turnId).put("command","cancel"));JSONObject t=r.getJSONObject("turn");if(!turnId.equals(t.optString("clientTurnId")))throw new IOException("Отмена не подтверждена");return t;
 }

}
