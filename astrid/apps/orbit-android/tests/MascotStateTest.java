package org.astrid.orbit;
public final class MascotStateTest {
 public static void main(String[] args) {
  String[] expect={"sleep","listen","sad","error","curious","load","idle"};
  boolean[][] cases={{false,true,false,false,false,false},{true,true,true,true,true,true},{true,false,true,false,false,false},{true,false,false,false,false,true},{true,false,false,false,true,false},{true,false,false,true,false,false},{true,false,false,false,false,false}};
  for(int i=0;i<cases.length;i++){boolean[] v=cases[i];String s=MascotState.select(v[0],v[1],v[2],v[3],v[4],v[5]);if(!s.equals(expect[i])||MascotState.title(s).isEmpty())throw new AssertionError(s);}
  String[] additional={"wink","talk","think","search","done","happy","love","shy","angry","tired","wow"};
  for(String state:additional){String got=MascotState.select(true,false,false,false,false,false,false,"think".equals(state),"search".equals(state),state);if(!state.equals(got)||MascotState.title(got).isEmpty())throw new AssertionError(got);}
  if(MascotState.STATES.size()!=18)throw new AssertionError("all original states");
  System.out.println("MascotState: all 18 evidence states passed");
 }
}
