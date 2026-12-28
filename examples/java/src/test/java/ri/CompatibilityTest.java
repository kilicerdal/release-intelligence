package ri;

import org.junit.jupiter.params.ParameterizedTest;
import org.junit.jupiter.params.provider.CsvSource;
import static io.restassured.RestAssured.given;
import static org.junit.jupiter.api.Assertions.*;

class CompatibilityTest {
    @ParameterizedTest(name="{0} / {1}")
    @CsvSource({"v1,success,true","v1,optional,true","v1,wrong-unit,false","v1,error,true",
                "v2,success,false","v2,optional,false","v2,wrong-unit,false","v2,error,false"})
    void matrix(String version, String example, boolean compatible) {
        int port = Integer.parseInt(System.getenv().getOrDefault("RI_API_PORT", "8114"));
        var response = given().get("http://127.0.0.1:" + port + "/lab/contracts/"+version+"/"+example);
        var data = response.jsonPath();
        assertEquals("error".equals(example) ? 409 : 200, response.statusCode());
        assertEquals(compatible,LegacyReceipt.accepts(response.statusCode(), data.get("amount"),
                data.getString("unit"), data.getString("state"), data.getString("error")));
    }
}
