"""Reviewed templates use validated numbers and fixed routes, never generated code."""

from assurance.blind.drafts import qualify
from assurance.lab.scenarios import Scenario


def drafts(s: Scenario):
    import json

    e = s.expected()
    if set(e) != set(s.checks):
        raise ValueError("All assertions required for a regression draft")
    data = json.dumps(s.model_dump(), separators=(",", ":"))
    bundle = {
        "pytest": f"""import json
from assurance.lab.scenarios import Scenario, execute, corrected

def test_regression():
    case = Scenario.model_validate(json.loads('{data}'))
    actual = execute(corrected, case)["actual"]
    assert actual == {e!r}
""",
        "Playwright": f'''import {{ test, expect }} from "@playwright/test";

test("settlement regression", async ({{ request }}) => {{
  const root = "http://127.0.0.1:8114/repaired/accounts";
  const account = root + "/" + (await (await request.post(root)).json()).id;
  const payment = (await (await request.post(account + "/payments",
    {{ data: {{ amount: {s.amount} }} }})).json()).id;
  const statuses = [];
  for (const timeout of {json.dumps(s.timeouts)}) {{
    const response = await request.post(account + "/payments/" + payment + "/settle", {{ params: {{timeout}} }});
    statuses.push(response.status());
    if (response.ok()) expect(await response.json()).toMatchObject({{id:payment, amount:{s.amount}}});
  }}
  expect(statuses).toEqual({e["statuses"]});
  const result = await (await request.get(account)).json();
  expect(result.balance).toBe({e["balance"]});
  expect(result.debits).toEqual(Array({e["debits"]}).fill(payment));
  expect(result.transfers[payment].state).toBe("{e["state"]}");
}});
''',
        "REST Assured": f'''package ri;
import org.junit.jupiter.api.Test;
import java.util.*;
import static io.restassured.RestAssured.given;
import static org.junit.jupiter.api.Assertions.*;

class DraftTest {{
  @Test void settle() {{
    String root = "http://127.0.0.1:8114/repaired/accounts";
    String id = given().post(root).then().statusCode(200).extract().path("id");
    String account = root + "/" + id;
    String payment = given().contentType("application/json").body(Map.of("amount",{s.amount}))
        .post(account+"/payments").then().statusCode(200).extract().path("id");
    List<Integer> statuses = new ArrayList<>();
    for (boolean timeout : List.of({", ".join(str(b).lower() for b in s.timeouts)})) {{
      var r = given().queryParam("timeout",timeout).post(account+"/payments/"+payment+"/settle");
      statuses.add(r.statusCode());
      if (r.statusCode()==200) {{
        assertEquals(payment,r.jsonPath().getString("id"));
        assertEquals({s.amount},r.jsonPath().getInt("amount"));
      }}
    }}
    assertEquals(List.of({", ".join(map(str, e["statuses"]))}),statuses);
    var result = given().get(account).then().statusCode(200).extract().jsonPath();
    assertEquals({e["balance"]},result.getInt("balance"));
    assertEquals(Collections.nCopies({e["debits"]},payment),result.getList("debits"));
    assertEquals("{e["state"]}",result.getString("transfers.'"+payment+"'.state"));
  }}
}}
''',
    }
    return qualify(s, bundle)
