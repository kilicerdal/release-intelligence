package ri;

import org.junit.jupiter.api.Test;
import static org.junit.jupiter.api.Assertions.*;

public class BoundaryTest {
    @Test void boundary() {
        assertTrue(Refund.accept(10_000, 6_000, 4_000));
        assertFalse(Refund.accept(10_000, 6_000, 4_001));
        assertFalse(Refund.accept(Long.MAX_VALUE, Long.MAX_VALUE, 1));
    }
}
