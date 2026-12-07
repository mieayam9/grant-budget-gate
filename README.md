# Grant Budget Gate

Hosted comparison setup and receipts: [Studio Dev evidence](STUDIO-EVIDENCE.md).

A standalone GenLayer contract for grant programs that want a reproducible
budget screen **before** human review or disbursement. It neither holds
money nor makes payments. An approval means only that the published line
items fall within the stated numerical policy.

## Example

The sample grant has a 600-unit total cap and two funded categories:
equipment 300, travel 400. With equipment 310, travel 400, and a new
category of 50, the gate identifies all three failures: total over by 160,
equipment over by 10, and an unfunded category of 50. The owner opens revision
2, the publisher provides new figures (250 equipment, 350 travel), and the
gate records an approval while retaining revision 1's rejection.

## Consensus and state

- The deployer pins the publisher URL, grant identifier, currency label, total
  cap, and category caps. The initial review round is revision 1. Caps are
  integers in minor units; the program selects the currency and scale off-chain.
- A publisher releases a complete document with matching grant, currency,
  revision, and `status: submitted`. Anyone can call `review(expected_revision)`.
- The leader and validators independently fetch it and derive the full canonical
  decision: category totals, overall total, and sorted violation witnesses.
  They can agree even if a publisher splits an item or orders the lines
  differently. They do **not** agree on two different category allocations
  merely because the grand total matches. Duplicate line IDs make that
  observation unusable instead of being double-counted.
- A valid over-cap budget is **rejected** with reasons. A draft, wrong revision,
  malformed document, or unavailable source yields **no report** and keeps the
  same round open. Read the state after finalization; a successful transaction
  alone does not imply the budget was approved.
- A material result closes its round. Only the owner can cancel an open round
  or open the next after closure; neither can overwrite past reports. Outdated
  expected revisions stop replays. State is bounded at 24 rounds and the caps
  never change inside an instance.

| Method | Purpose |
|---|---|
| `get_policy()` | Read pinned identity, URL and cap rules as JSON. |
| `get_state()` | Read current revision and whether it is awaiting a result. |
| `get_report(revision)` | Read immutable verdict or cancellation; empty string if unavailable. |
| `review(expected_revision)` | Permissionless observation and review. |
| `cancel_round(expected_revision)` | Owner-only cancellation, not a rejection. |
| `open_next(expected_revision)` | Owner-only opening of the next bounded round. |

For an exact schema sample, see `fixtures/rejected.json` and
`fixtures/approved.json`. Top-level annotations and line descriptions are
ignored. Grant and category IDs are case-sensitive lower-case slugs. Line
amounts must be positive integers no greater than 10^12; booleans and floats
are not accepted. At most 64 lines and 16 configured categories are supported.
The 16 KiB bound limits parsing, not the network transfer itself.

## Reproduce

Python 3.12 and an official GenVM runner bundle:

```sh
python3.12 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements-test.txt
export GENVM_VERSION=v0.6.0-rc19
pytest -q
genvm-lint lint contracts/grant_budget_gate.py
python tools/export_abi.py > abi.reproduced.json
cmp abi.json abi.reproduced.json
bash tools/run_glsim.sh
```

The Direct Mode tests rerun the validator against regrouped lines, against
same-total but different-risk evidence, and against malformed/unavailable input.
The separate loopback-only GLSim replay checks finalized execution and state
reads across five simulated transactions. See `TEST-RESULTS.md`.
The two local modes are not substitutes for public network evidence.

## Trust boundaries

- One publisher is deliberately pinned: the gate verifies reproducibility
  of its published budget's numerical decision, not publisher ownership,
  feasibility, line-item truth, forecast accuracy, or real-world spending.
- Versions should be published as stable snapshots. If the source changes
  during a round, validators seeing materially different totals should
  disagree. Later edits never amend a finalized historical report.
- For production, choose a trusted HTTPS endpoint without redirects and query
  the exact intended revision. Do not publish beneficiary names, bank details,
  or other confidential data as fixture metadata; network readers can see what
  the endpoint serves even if the contract does not store it.
- Repeated transfer, approval for work orders, identity checks, and payments
  belong in a separate policy layer. No custody or disbursement is implemented.

Reference: [GenLayer Equivalence Principle](https://docs.genlayer.com/developers/intelligent-contracts/equivalence-principle).
