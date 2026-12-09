import assert from "node:assert/strict";
import test from "node:test";
import { FmFiscalClient } from "../src/index.ts";

function fixture(environment = "HOMOLOGATION") {
  const requests = [];
  const transport = {
    async send(request) {
      requests.push(request);
      return { status: 200, body: "{}" };
    },
  };
  const client = new FmFiscalClient(transport, "synthetic", "synthetic-token", {
    hostNamespace: "fm.example", tenantId: "tenant-demo", unitId: "unit-demo", environment,
  });
  return { client, requests };
}

test("prepareService forwards normalized public Bridge headers", async () => {
  const { client, requests } = fixture();
  await client.prepareService('{"synthetic":true}', " trace ", " key ", " cause ");
  assert.equal(requests.length, 1);
  assert.equal(requests[0].path, "/v1/services/preparations");
  assert.equal(requests[0].method, "POST");
  assert.equal(requests[0].body, '{"synthetic":true}');
  assert.equal(requests[0].headers["X-FM-Environment"], "homologation");
  assert.equal(requests[0].headers["X-Correlation-Id"], "trace");
  assert.equal(requests[0].headers["Idempotency-Key"], "key");
  assert.equal(requests[0].headers["X-Causation-Id"], "cause");
});

test("blank, unknown and oversized headers fail before network", () => {
  const { client, requests } = fixture();
  for (const args of [
    [" ", "key"], ["unknown", "key"], ["c".repeat(257), "key"],
    ["trace", " "], ["trace", "k".repeat(257)],
    ["trace", "key", " "], ["trace", "key", "c".repeat(257)],
  ]) assert.throws(() => client.prepareService("{}", ...args));
  assert.equal(requests.length, 0);
});

test("256-character boundary is admitted; production is denied", async () => {
  const { client, requests } = fixture();
  await client.prepareService("{}", "c".repeat(256), "k".repeat(256));
  assert.equal(requests.length, 1);
  assert.equal(requests[0].headers["X-Causation-Id"], undefined);
  const production = fixture("PRODUCTION");
  assert.throws(() => production.client.prepareService("{}", "trace", "key"));
  assert.equal(production.requests.length, 0);
});
