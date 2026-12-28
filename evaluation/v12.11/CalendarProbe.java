import java.time.LocalDate;
import library.Loan;

class CalendarProbe {
    public static void main(String[] args) {
        for (String day : args) {
            LocalDate due = LocalDate.parse(day);
            Loan loan = new Loan(due);
            System.out.println(day + " " + loan.overdue(due.minusDays(1)) + " "
                    + loan.overdue(due) + " " + loan.overdue(due.plusDays(1)));
        }
    }
}
