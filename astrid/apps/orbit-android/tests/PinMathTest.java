import org.astrid.orbit.PinMath;

public class PinMathTest {
  public static void main(String[] args) {
    assert PinMath.gesture(120, 400).equals("toggle");
    assert PinMath.gesture(120, 200).equals("mark");
    assert PinMath.gesture(730, 400).equals("voice");
    byte[] p = PinMath.magicPacket("02:01:02:03:04:05");
    assert p.length == 102;
    for (int i = 0; i < 6; i++) assert p[i] == -1;
    for (int i = 0; i < 16; i++) assert p[6 + i * 6] == 2;
    for (String s :
        new String[] {
          "1.1.1.1", "127.0.0.1", "224.0.0.1", "10.0.256.1", "example.com", "169.254.1.1"
        }) {
      boolean fail = false;
      try {
        PinMath.lanAddress(s);
      } catch (IllegalArgumentException ex) {
        fail = true;
      }
      assert fail;
    }
    assert PinMath.lanAddress("192.168.1.255")[3] == -1;
    System.out.println("PASS: button timing, LAN-only literal, magic packet; no packet sent");
  }
}
