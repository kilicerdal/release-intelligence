import ri.Payment;

public final class Client {
    public static void main(String[] ids) {
        for (String id : ids) {
            System.out.println(Payment.receipt(Long.parseLong(id)));
        }
    }
}
