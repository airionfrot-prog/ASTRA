package org.astrid.orbit;
/** Source-independent local review spacing; no automatic grading of spoken answers. */
public final class DrillMath {
 public static int interval(int prior,boolean known){return known?(int)Math.min(90L,Math.max(3L,Math.max(1L,(long)prior)*2L)):1;}
 public static long due(long time,int days){if(time<0||days<1||days>90)throw new IllegalArgumentException();return Math.addExact(time,days*86400000L);}
 private DrillMath(){}
}
