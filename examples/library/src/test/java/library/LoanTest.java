package library;

import java.time.LocalDate;
import org.junit.jupiter.api.Test;
import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertTrue;

class LoanTest {
    private final LocalDate due = LocalDate.of(2028, 2, 29);
    private final Loan loan = new Loan(due);

    @Test void earlyReturn() {
        assertFalse(loan.overdue(due.minusDays(1)));
    }

    @Test void dueDayIsInclusive() {
        assertFalse(loan.overdue(due));
    }

    @Test void firstLateDay() {
        assertTrue(loan.overdue(due.plusDays(1)));
    }
}
