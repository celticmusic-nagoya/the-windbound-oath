// The display contract carries status enums only.
const runStates = ["queued", "in_progress", "completed", "requested", "waiting", "pending"];
const runResults = ["success", "failure", "cancelled", "skipped", "timed_out",
  "action_required", "neutral", "stale", "startup_failure"];

export function validateStatus(value) {
  if (!value || Object.getPrototypeOf(value) !== Object.prototype ||
      Object.keys(value).length !== 2 ||
      !Object.hasOwn(value, "status") || !Object.hasOwn(value, "conclusion") ||
      !runStates.includes(value.status) ||
      (value.status === "completed"
        ? !runResults.includes(value.conclusion)
        : value.conclusion !== null)) {
    throw new Error("Invalid QA status");
  }
  return { status: value.status, conclusion: value.conclusion };
}
