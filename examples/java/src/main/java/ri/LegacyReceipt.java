package ri;

/** Contract used by a client that knows only the first settlement vocabulary. */
public final class LegacyReceipt {
    private LegacyReceipt() {}

    public static boolean accepts(int status, Integer amount, String unit, String state, String error) {
        if (status == 409) return "INSUFFICIENT".equals(error);
        return status == 200 && amount != null && amount == 2500
                && "cent".equals(unit) && "settled".equals(state);
    }
}
