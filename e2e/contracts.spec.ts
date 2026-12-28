import { test, expect } from "@playwright/test";
import { acceptsReceipt } from "../app/portal/contract";
for (const version of ["v1", "v2"])
  for (const name of ["success", "optional", "error", "wrong-unit"]) {
    test(
      "TypeScript receipt validator · " + version + " · " + name,
      async ({ request }) => {
        const res = await request.get(
          "/api/lab/contracts/" + version + "/" + name,
        );
        expect(res.status()).toBe(name === "error" ? 409 : 200);
        expect(acceptsReceipt(res.status(), await res.json())).toBe(
          name !== "wrong-unit",
        );
      },
    );
  }
