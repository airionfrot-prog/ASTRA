package org.astrid.orbit;
public final class DrillMathTest {public static void main(String[] args){if(DrillMath.interval(1,true)!=3||DrillMath.interval(3,true)!=6||DrillMath.interval(89,true)!=90||DrillMath.interval(20,false)!=1||DrillMath.due(3,2)!=172800003L)throw new AssertionError();System.out.println("Offline repetition math PASS");}}
