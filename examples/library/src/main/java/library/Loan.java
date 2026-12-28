package library;

import java.time.LocalDate;

public record Loan(LocalDate dueDate) {
    public boolean overdue(LocalDate today) {
        return today.isAfter(dueDate);
    }
}
