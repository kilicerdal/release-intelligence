package rewards;

import java.math.BigDecimal;
import java.math.RoundingMode;

public final class Rebate {
    public static int cents(int paid) {
        return BigDecimal.valueOf(paid, 1).setScale(0, RoundingMode.HALF_EVEN).intValueExact();
    }
}
