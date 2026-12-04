#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "${BASH_SOURCE[0]}")/../../.."

pilot=tools/production_qa/harness_p0_pilot
workflow=.github/workflows/two-harness-p0.yml
eslint=("$pilot/node_modules/.bin/eslint" --config "$pilot/eslint.config.mjs" --max-warnings 0)
ruff=(ruff check --isolated --no-cache --select 'E9,F63,F7,F82')
python3 -B -m unittest discover -s "$pilot" -p 'test_*.py' -v
python3 -B "$pilot/preflight.py" --root . \
  "$pilot/preflight.py" "$pilot/test_preflight.py" "$pilot/package.json" \
  "$pilot/package-lock.json" "$pilot/eslint.config.mjs" "$pilot/run.sh"

"${eslint[@]}" js/runtime-environment.js \
  tools/production_qa/reviewed_launch_contract.cjs "$pilot/eslint.config.mjs"
"${ruff[@]}" "$pilot/preflight.py" "$pilot/test_preflight.py"
shellcheck "$pilot/run.sh"
actionlint "$workflow"

# Require each executable to reject validly delivered fixtures for the intended rule.
fixtures=$(mktemp -d)
trap 'rm -rf -- "$fixtures"' EXIT
expect_diagnostic() {
  local expected=$1 status=0
  shift
  "$@" > "$fixtures/result" 2>&1 || status=$?
  if [[ $status != 1 ]] || ! grep -Fq -- "$expected" "$fixtures/result"; then
    cat "$fixtures/result" >&2
    printf 'Expected diagnostic %s and exit 1, got exit %s\n' "$expected" "$status" >&2
    return 1
  fi
  printf 'Detected %s\n' "$expected"
}
check_globals() {
  local extension=$1 allowed=$2 forbidden=$3
  local lint_stdin=("${eslint[@]}" --stdin --stdin-filename "fixture.$extension")
  "${lint_stdin[@]}" <<< "$allowed"
  printf 'Accepted fixture.%s globals\n' "$extension"
  expect_diagnostic "'$forbidden' is not defined" "${lint_stdin[@]}"     <<< "void $forbidden;"
}
check_globals js 'window.document.getElementById("status");' process
check_globals mjs 'export const bytes = Buffer.from(process.version);' require
check_globals cjs 'module.exports = require("node:path").basename(__filename);' document
# An ignored explicit target must not silently pass with a warning.
printf 'void 0;\n' > "$fixtures/ignored.js"
expect_diagnostic 'File ignored' "${eslint[@]}" "$fixtures/ignored.js"
printf 'print(missing_reference)\n' > "$fixtures/invalid.py"
expect_diagnostic F821 "${ruff[@]}" "$fixtures/invalid.py"
cat > "$fixtures/invalid.sh" <<'SHELL'
#!/usr/bin/env bash
printf '%s\n' $unquoted
SHELL
expect_diagnostic SC2086 shellcheck "$fixtures/invalid.sh"
cat > "$fixtures/invalid.yml" <<'YAML'
on: push
jobs:
  sample:
    runs-on: ubuntu-24.04
    needs: missing-job
    steps:
      - run: 'true'
YAML
expect_diagnostic missing-job actionlint "$fixtures/invalid.yml"
