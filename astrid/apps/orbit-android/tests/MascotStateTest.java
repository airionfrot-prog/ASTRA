package org.astrid.orbit;
public final class MascotStateTest {
 public static void main(String[] args) {
  String[] expect={"sleep","listen","sad","error","curious","load","idle"};
  boolean[][] cases={{false,true,false,false,false,false},{true,true,true,true,true,true},{true,false,true,false,false,false},{true,false,false,false,false,true},{true,false,false,false,true,false},{true,false,false,true,false,false},{true,false,false,false,false,false}};
  for(int i=0;i<cases.length;i++){boolean[] v=cases[i];String s=MascotState.select(v[0],v[1],v[2],v[3],v[4],v[5]);if(!s.equals(expect[i])||MascotState.title(s).isEmpty())throw new AssertionError(s);}
  System.out.println("MascotState: seven observed states passed");
 }
}
