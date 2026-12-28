import rewards.Rebate;

public final class RebateSweep {
    public static void main(String[] args) {
        for (int cents = 0; cents <= 10_000; cents++) {
            System.out.println(cents + " " + Rebate.cents(cents));
        }
    }
}
