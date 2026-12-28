package ri;

// Source-compatible through autoboxing. The old JVM descriptor has disappeared.
public final class Payment {
    public static String receipt(Long id) {
        return id.toString();
    }
}
