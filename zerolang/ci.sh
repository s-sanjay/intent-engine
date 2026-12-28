#!/usr/bin/env bash
# Composite action for a standard GitHub-hosted Ubuntu 24.04 x64 runner.
set -euo pipefail
base=${1:?provide the base commit}
tools=$(mktemp -d "${RUNNER_TEMP:?}/zero-intent.XXXXXXXX")
(
  cd "$tools"
  curl --retry 3 -fsSL https://github.com/vercel-labs/zerolang/releases/download/v0.19.0/zero-linux-x64 -o zero
  echo 'd1e4181262f980f4904dc46b65aec801c55895042f4adae3497c5b8ef80cf2b0  zero' | sha256sum -c -
  chmod 755 zero
  curl --retry 3 -fsSL https://github.com/Z3Prover/z3/releases/download/z3-5.4.1/z3-5.4.1-x64-glibc-2.39.zip -o z3.zip
  echo 'b548bac48ef2452b4e09ea2945cf4b011d5f43fcf39e4799df268ee7e0769d85  z3.zip' | sha256sum -c -
  unzip -q z3.zip '*/bin/z3'
  install -m 755 z3-*/bin/z3 z3
  printf '{"z3":{"path":"%s/z3","sha256":"sha256:2bb3e9e79cf9e256ac703f5c7cfb5e68958bdb74a372275ecd59828446f4a59e"}}\n' "$tools" > solvers.json
)
export ZERO="$tools/zero" ZEROLANG_SOLVER_CONFIG="$tools/solvers.json"
# Keep imports and tools independent of the proposed checkout.
python3 -I "$GITHUB_ACTION_PATH/zero_intent.py" ci --base "$base"
