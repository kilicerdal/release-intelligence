package ri;

import com.fasterxml.jackson.databind.ObjectMapper;
import io.restassured.response.Response;
import org.junit.jupiter.api.AfterAll;
import org.junit.jupiter.api.BeforeAll;
import org.junit.jupiter.params.ParameterizedTest;
import org.junit.jupiter.params.provider.CsvSource;

import java.nio.file.Files;
import java.nio.file.Path;
import java.time.Instant;
import java.util.ArrayList;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;

import static io.restassured.RestAssured.given;
import static org.junit.jupiter.api.Assertions.*;

class SettlementTest {
    private static final List<Map<String, Object>> observations = new ArrayList<>();
    private static final Path output = Path.of(System.getenv().getOrDefault("RI_ASSERTIONS", "target/assertions.json"));
    private static final String suite = System.getenv().getOrDefault("RI_SUITE_REVISION", "");
    private static final String endpoint = "/repaired/accounts";
    private static String revision;
    private static final String host = "http://127.0.0.1:" +
        Integer.parseInt(System.getenv().getOrDefault("RI_API_PORT", "8114"));

    @BeforeAll
    static void identifyBuild() throws Exception {
        Files.deleteIfExists(output);
        revision = given().get(host + "/revision").then().statusCode(200).extract().as(String.class).replace("\"", "");
    }

    @ParameterizedTest(name = "{0}_{1}")
    @CsvSource({"timeout,2500", "high,50001", "high,100000", "exact,100000"})
    void payment(String scenario, int amount) throws Exception {
        String root = host + endpoint;
        String id = given().post(root).then().statusCode(200).extract().path("id");
        String account = root + "/" + id;
        String payment = given().contentType("application/json").body(Map.of("amount", amount))
            .post(account + "/payments").then().statusCode(200).extract().path("id");
        String path = account + "/payments/" + payment + "/settle";
        List<Map<String, Object>> calls = new ArrayList<>();
        boolean retry = !"exact".equals(scenario);
        if (retry) {
            int status = given().queryParam("timeout", true).post(path).statusCode();
            calls.add(Map.of("payment", 1, "timeout", true, "status", status));
        }
        int status = given().post(path).statusCode();
        calls.add(Map.of("payment", 1, "timeout", false, "status", status));
        Response snapshot = given().get(account).then().statusCode(200).extract().response();
        int balance = snapshot.path("balance");
        int debits = snapshot.jsonPath().getList("debits").size();
        String state = snapshot.jsonPath().getString("transfers.'" + payment + "'.state");
        Map<String, Object> proof = new LinkedHashMap<>();
        proof.put("name", scenario + "_" + amount);
        proof.put("source", "ri.SettlementTest.payment");
        proof.put("amount", amount);
        proof.put("scenario", scenario);
        proof.put("calls", calls);
        proof.put("payment", 1);
        proof.put("balance", balance);
        proof.put("debits", debits);
        proof.put("state", state);
        proof.put("checked", List.of("balance", "debits", "state"));
        observations.add(proof);
        System.out.println("RI-PROOF " + revision + " " + suite + " " + new ObjectMapper().writeValueAsString(proof));
        assertAll(
            () -> { if (retry) assertEquals(504, calls.get(0).get("status")); },
            () -> assertEquals(200, status),
            () -> assertEquals(100000 - amount, balance),
            () -> assertEquals(1, debits),
            () -> assertEquals("settled", state)
        );
    }

    @AfterAll
    static void save() throws Exception {
        assertEquals("\"" + revision + "\"", given().get(host + "/revision").asString());
        new ObjectMapper().writerWithDefaultPrettyPrinter().writeValue(output.toFile(),
            Map.of("version", 1, "revision", revision, "suite_revision", suite,
                "endpoint", endpoint, "ended", Instant.now().toString(), "proofs", observations));
    }
}
