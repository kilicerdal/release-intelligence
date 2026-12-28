package ri;

/** Integer minor units only. Keep the comparison safe even near Long.MAX_VALUE. */
public final class Refund {
    private Refund() {}

    public static boolean accept(long original, long spent, long refund) {
        return original > 0 && spent >= 0 && spent <= original
            && refund > 0 && refund <= original - spent;
    }
}
