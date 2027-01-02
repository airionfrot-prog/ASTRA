package org.astrid.orbit;

public final class PinMath {
  private PinMath() {}

  public static String gesture(long hold, long gap) {
    if (hold < 0 || gap < 0) throw new IllegalArgumentException("clock");
    return hold >= 650 ? "voice" : gap <= 320 ? "mark" : "toggle";
  }

  public static byte[] magicPacket(String mac) {
    if (mac == null || !mac.matches("(?i)[0-9a-f]{2}([:-][0-9a-f]{2}){5}"))
      throw new IllegalArgumentException("MAC");
    String digits = mac.replace(":", "").replace("-", "");
    byte[] addr = new byte[6], out = new byte[102];
    for (int i = 0; i < 6; i++)
      addr[i] = (byte) Integer.parseInt(digits.substring(i * 2, i * 2 + 2), 16);
    if ((addr[0] & 1) != 0) throw new IllegalArgumentException("multicast MAC");
    for (int i = 0; i < 6; i++) out[i] = (byte) 255;
    for (int i = 0; i < 16; i++) System.arraycopy(addr, 0, out, 6 + 6 * i, 6);
    return out;
  }

  public static byte[] lanAddress(String ip) {
    if (ip == null || !ip.matches("[0-9]{1,3}(\\.[0-9]{1,3}){3}"))
      throw new IllegalArgumentException("IPv4");
    String[] x = ip.split("\\.");
    int[] v = new int[4];
    byte[] out = new byte[4];
    for (int i = 0; i < 4; i++) {
      v[i] = Integer.parseInt(x[i]);
      if (v[i] > 255) throw new IllegalArgumentException("IPv4");
      out[i] = (byte) v[i];
    }
    if (!(v[0] == 10 || v[0] == 192 && v[1] == 168 || v[0] == 172 && v[1] >= 16 && v[1] <= 31))
      throw new IllegalArgumentException("private LAN only");
    return out;
  }
}
