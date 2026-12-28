package ri;

import org.junit.jupiter.api.Test;
import static org.junit.jupiter.api.Assertions.*;

class LegacyReceiptTest {
    @Test void verifiesMoneyAndState() {
        assertTrue(LegacyReceipt.accepts(200, 2500, "cent", "settled", null));
        assertFalse(LegacyReceipt.accepts(200, 2500, "dollar", "settled", null));
        assertFalse(LegacyReceipt.accepts(200, 25, "cent", "settled", null));
        assertFalse(LegacyReceipt.accepts(200, null, "cent", "settled", null));
        assertFalse(LegacyReceipt.accepts(200, 2500, "cent", "posted", null));
        assertFalse(LegacyReceipt.accepts(500, 2500, "cent", "settled", null));
    }

    @Test void recognizesOnlyDocumentedErrors() {
        assertTrue(LegacyReceipt.accepts(409, null, null, null, "INSUFFICIENT"));
        assertFalse(LegacyReceipt.accepts(409, null, null, null, "LIMIT"));
        assertFalse(LegacyReceipt.accepts(422, null, null, null, "INSUFFICIENT"));
    }
}
