import { validateStatus } from "./status.mjs";

const fixtures = {
  pending: { status: "queued", conclusion: null },
  passed: { status: "completed", conclusion: "success" },
  failed: { status: "completed", conclusion: "failure" },
};
const labels = { queued: "待機中", success: "成功", failure: "失敗" };
const picker = document.querySelector("select");
const output = document.querySelector("output");

function render() {
  const { status, conclusion } = validateStatus(fixtures[picker.value]);
  output.textContent = labels[conclusion ?? status];
}

picker.addEventListener("change", render);
render();
