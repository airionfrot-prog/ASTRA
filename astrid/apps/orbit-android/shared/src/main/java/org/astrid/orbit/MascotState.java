package org.astrid.orbit;
import java.util.*;
/** Original 18 named assets. Visible status from actual device/operation evidence, not inferred feelings. */
public final class MascotState {
 public static final Set<String> STATES=Collections.unmodifiableSet(new HashSet<>(Arrays.asList("idle","wink","listen","talk","think","search","load","curious","done","error","sad","sleep","happy","love","shy","angry","tired","wow")));
 public static String select(boolean visible,boolean recording,boolean offline,boolean working,boolean approval,boolean error){return select(visible,recording,offline,working,approval,error,false,false,false,"");}
 public static String select(boolean visible,boolean recording,boolean offline,boolean working,boolean approval,boolean error,boolean paused,boolean thinking,boolean searching,String receipt){
  if(!visible)return "sleep";if(recording)return "listen";if(offline)return "sad";if(error)return "error";if(approval)return "curious";if(paused)return "tired";if(receipt.equals("tired")||receipt.equals("angry")||receipt.equals("shy"))return receipt;if(thinking)return "think";if(searching)return "search";if(working)return "load";return STATES.contains(receipt)?receipt:"idle";
 }
 public static String title(String state){switch(state){
  case "sleep":return "Окно неактивно";case "listen":return "Записывается звук / диктовка";case "sad":return "Нет подтверждённой связи";case "error":return "Ошибка действия";case "curious":return "Нужно подтверждение";case "load":return "Ожидается результат";case "wink":return "Приветствие по нажатию";case "talk":return "Получена диктовка";case "think":return "Подготовка ответа";case "search":return "Поиск фактических данных";case "done":return "Действие подтверждено";case "happy":return "Повторение отмечено";case "love":return "Явный выбор сохранён";case "shy":return "Данные оставлены закрытыми";case "angry":return "Действие запрещено";case "tired":return "Пауза или занятый ресурс";case "wow":return "Получен проверяемый результат";default:return "Ожидание";
 }}
 private MascotState(){}
}
