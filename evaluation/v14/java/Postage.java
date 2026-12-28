package parcel;

public final class Postage {
    public static int cents(int grams) {
        if (grams < 1 || grams > 1000) {
            throw new IllegalArgumentException("Weight must be 1 to 1000 grams");
        }
        return grams <= 500 ? 500 : 800;
    }
}
