package org.astrid.orbit;
/** Same named presence states as the browser. Evidence, not an emotion generator. */
public final class MascotState {
 public static String select(boolean visible,boolean recording,boolean offline,boolean working,boolean approval,boolean error){
  if(!visible)return "sleep"; if(recording)return "listen"; if(offline)return "sad";
  if(error)return "error"; if(approval)return "curious"; if(working)return "load"; return "idle";
 }
 public static String title(String state){switch(state){case "sleep":return "Окно неактивно";case "listen":return "Записывается звук";case "sad":return "Нет подтверждённой связи";case "error":return "Ошибка действия";case "curious":return "Нужно подтверждение";case "load":return "Ожидается результат";default:return "Ожидание";}}
 private MascotState(){}
}
