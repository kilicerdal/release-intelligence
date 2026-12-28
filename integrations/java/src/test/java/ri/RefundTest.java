package ri;

import java.math.BigInteger;
import net.jqwik.api.ForAll;
import net.jqwik.api.Property;
import net.jqwik.api.constraints.LongRange;

import static org.junit.jupiter.api.Assertions.*;

public class RefundTest {
    @Property(tries = 2000, seed = "7519")
    void conservation(
        @ForAll @LongRange(min = -100, max = 1000000) long original,
        @ForAll @LongRange(min = -100, max = 1000000) long spent,
        @ForAll @LongRange(min = -100, max = 1000000) long refund
    ) {
        var total = BigInteger.valueOf(spent).add(BigInteger.valueOf(refund));
        boolean expected = original > 0 && spent >= 0 && refund > 0
            && total.compareTo(BigInteger.valueOf(original)) <= 0;
        assertEquals(expected, Refund.accept(original, spent, refund));
    }

    @Property(tries = 1000, seed = "7522")
    void split(
        @ForAll @LongRange(min = 2, max = 1000000) long original,
        @ForAll @LongRange(min = 1, max = 1000000) long first,
        @ForAll @LongRange(min = 1, max = 1000000) long second
    ) {
        boolean combined = Refund.accept(original, 0, first + second);
        assertEquals(combined,
            Refund.accept(original, 0, first) && Refund.accept(original, first, second));
        assertEquals(combined,
            Refund.accept(original, 0, second) && Refund.accept(original, second, first));
    }
}
