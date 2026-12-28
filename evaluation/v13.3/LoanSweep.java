import java.time.LocalDate;
import library.Loan;

public final class LoanSweep {
    public static void main(String[] args) {
        for (int n = 1; n <= 366; n++) {
            LocalDate due = LocalDate.ofYearDay(2028, n);
            Loan loan = new Loan(due);
            for (int offset = -1; offset <= 1; offset++) {
                LocalDate returned = due.plusDays(offset);
                System.out.println(due + " " + returned + " " + loan.overdue(returned));
            }
        }
    }
}
