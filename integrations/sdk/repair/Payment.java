package ri;

public final class Payment {
    public static String receipt(Long id) {
        return id.toString();
    }

    public static String receipt(long id) {
        return receipt(Long.valueOf(id));
    }
}
