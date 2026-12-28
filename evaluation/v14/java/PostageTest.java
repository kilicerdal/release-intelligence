package parcel;

import org.junit.jupiter.params.ParameterizedTest;
import org.junit.jupiter.params.provider.CsvSource;
import static org.junit.jupiter.api.Assertions.assertEquals;

class PostageTest {
    @ParameterizedTest
    @CsvSource({"499,500", "500,500", "502,800"})
    void postage(int grams, int expected) {
        int actual = Postage.cents(grams);
        System.out.println("RI_WEIGHT=" + grams + "," + expected + "," + actual);
        assertEquals(expected, actual);
    }
}
