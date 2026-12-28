package rewards;

import java.math.BigDecimal;
import java.math.RoundingMode;

public final class Rebate {
    public static int cents(int paid) {
        return (int) ((paid + 5L) / 10);
    }
}
