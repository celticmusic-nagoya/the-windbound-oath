import assert from "node:assert/strict";
import { test } from "node:test";
import { runTests } from "./test.mjs";
import { validateStatus } from "./status.mjs";

const rows = await runTests();
assert.equal(rows.length, 15);
for (const row of rows) {
  test(row.name, () => assert.equal(row.pass, true, row.error));
}

const completed = { status: "completed", conclusion: "success" };
test("accepts a coherent public status and copies only the display fields", () => {
  assert.deepEqual(validateStatus(completed), completed);
  assert.notEqual(validateStatus(completed), completed);
  assert.deepEqual(validateStatus({ status: "queued", conclusion: null }),
    { status: "queued", conclusion: null });
});

for (const [name, invalid] of Object.entries({
  metadata: { ...completed, metadata: {} },
  endpoint: { ...completed, endpoint: "https://example.invalid" },
  identity: { ...completed, identity: "fixture-user" },
  inherited: Object.create(completed),
  before_completion: { ...completed, status: "queued" },
  missing_conclusion: { status: "completed", conclusion: null },
  unknown_result: { ...completed, conclusion: "arbitrary" },
  unexpected_input: null,
})) {
  test("rejects " + name, () => assert.throws(() => validateStatus(invalid), /Invalid QA status/));
}
