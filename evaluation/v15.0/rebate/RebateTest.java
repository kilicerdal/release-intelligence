package rewards;

import org.junit.jupiter.api.Test;
import static org.junit.jupiter.api.Assertions.assertEquals;

class RebateTest {
    @Test void belowHalfCent() {
        assertEquals(10, Rebate.cents(104));
    }

    @Test void aboveHalfCent() {
        assertEquals(11, Rebate.cents(106));
    }

    @Test void roundHalfUp() {
        int actual = Rebate.cents(105);
        System.out.println("RI_OBSERVED=" + actual);
        assertEquals(11, actual, "REBATE-7 rounds half a cent up");
    }
}
