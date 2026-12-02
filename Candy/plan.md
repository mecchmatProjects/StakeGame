# Candy Swipe: incremental mathematics implementation plan

**Date:** 30 November 2026  
**Status:** DRAFT; planning artifacts only; implementation gate **FAIL (missing approved rules/design inputs)**  
**Source:** [Candy-Swipe-Math-Milestones.pdf](Candy-Swipe-Math-Milestones.pdf), proposal v1, pages 1-4, as supplied in the conversation.  
**Companions:** [decision register](decisions.md); [LaTeX PAR and artifact specification](output/latex/candy_swipe_par_plan.tex).

**M1 review update (2 December 2026):** The [39-row reference matrix](output/catalog/coverage_matrix.csv), [review rulings and approval status](output/catalog/candy_swipe_rag_packet.md) and [eight seeded Standard replay vectors](output/fixtures/README.md) are now available. The gate statements below describe the original planning baseline. The new pack is a review candidate only: no signed rulings, v59 parity, production implementation approval or release tag.

## 1. Scope and authority

Build an original mathematical implementation of the specified player-visible rules, with original probability weights. Start with a deliberately reduced swipe model, then add one coherent feature slice and its PAR sheets at a time. A reduced prototype is never represented as the completed reference game.

This delivery creates the plan, reusable agent definitions and LaTeX documentation only. It does **not** create a game simulator, numerical PAR workbook, probability configuration, playable fixture, production export or measured RTP result.

The PDF overrides earlier chat assumptions: opening clears can pay; multipliers add; the maximum is 49,999.95 B; the paid modes are Standard / Extra Luck / Enhanced Moves / Ice Bonus Buy / Multi Mayhem, priced at 1 / 2 / 50 / 100 / 1,000 times B. Ice Buy is not a generic variation of three invented Ice buys.

Reference captures and a frozen rules specification, mathematical/state design and server contract are missing. P0 produces those upstream inputs through the appropriate roles; subsequent tasks are dependency-conditioned, not immediately authorized implementation. No migration architecture, project constitution or topology was supplied. This is a new mathematics package, not an application migration; migration transformation guidelines and G-group labels are not applicable.

## 2. Technical context and constraints

- Existing repository: Python-oriented mathematics tooling and a Math SDK. Language/runtime/library choices for the new package remain a P0 design decision; do not copy unrelated game probabilities or alter existing games.
- Working boundary: `Candy/` for game-specific work; `.github/agents/` for reusable roles.
- Human-readable source of truth: planned `Candy/output/catalog/candy_swipe_rag_packet.md`, with rule/capture provenance and decision versions. The supplied PDF need not be re-extracted during this planning task.
- Server/UI/wallet implementation belongs to the client. We supply the deterministic state/replay/export contract, mathematical source, fixtures and independent payout checks.
- Do not assume static lookup books can implement a payout-changing choice on an already visible board. D18 must establish platform support; keep generation/settlement logic independent of a publication adapter.
- Mathematical inputs use exact integers/rationals. Realized KRW awards, debit and cap order require D15 approval.
- One approved configuration per mode serves both policies. Do not select different weights for strong players, discard losing paths, or optimize policy-specific result books as if they were one live process.
- Numerical results must identify rules/source/config/RNG/export versions and run manifests; no filled-in result cells without evidence.

## 3. Agent roles and handoff protocol

These are reusable roles, not five agents that must run simultaneously.

| Role | Boundary and output | Must not do |
|---|---|---|
| [candy-coordinator](../.github/agents/candy-coordinator.agent.md) | Stage selection, task dependencies, milestone ledger, decisions/escalation, independent gate assignment | Approve its own work or silently freeze client rules |
| [candy-rules](../.github/agents/candy-rules.agent.md) | PDF/capture-to-rule matrix, rulings and acceptance cases (PM role) | Invent probabilities or implement source |
| [candy-math-design](../.github/agents/candy-math-design.agent.md) | State/probability model, event order, PAR formulas, policy/statistical and export design (architect role) | Change reference behavior or implement production source |
| [candy-implementer](../.github/agents/candy-implementer.agent.md) | Approved model/generator/simulator, workbook production, configs and focused unit tests (backend role) | Start a blocked stage or self-certify conformance |
| [candy-verifier](../.github/agents/candy-verifier.agent.md) | Independent payout oracle, replay/parity checks, strategy evidence and discrepancy reports (tester role) | Repair production logic or import the production payout function into the independent oracle |

For each task dispatch: give one stage/task ID, required approved input versions, exact allowed output paths, acceptance cases and stopping condition. Return changed files, actual commands/results, requirement/fixture IDs, unresolved decisions and next owner. Missing inputs or an unexplained mismatch stop the task. Approvals are evidence, not agent assertions.

Rules documentation and mathematical layout work can overlap only where inputs are independent. Shared state transitions, generator and workbook inputs have one writer at a time. Verification can run in parallel on a frozen revision, never against a changing config.

## 4. Milestones and scheduling

| PDF milestone | Deadline relative to confirmed kickoff | Acceptance package | PDF amount |
|---|---|---|---:|
| M1 | End of week 1 | All-mode rule matrix/open decisions; approved-path seeded fixtures for rejected swap, zero, paying opening and second refill with multiplier; expected boards/KRW at B=200 and B=200,000 
| M2 | End of week 3 | Runnable pre-Ice base model, base PAR, weights, simulator, schema/export, base strategy report, independently reproduced samples 
| M3 | End of week 5 | Natural Ice and all five paid entries integrated; complete playable/reconcilable examples and boundary fixtures 
| M4 | End of week 6 | Tuned five-mode release, final PAR/strategy/replay/independent checks and closed coverage/server findings 


Calendar dates are **TBD pending D19**; no developer availability is confirmed. First usable client fixture pack targets the end of week 1, not final balance. Obtain approved initial targets and reference access at kickoff. Holiday capacity must be accounted for before publishing dates.

The task order is more granular than the payment milestones. The draft M2 boundary includes shape payouts, multipliers, specials and shuffle; natural Ice and paid-mode integration follow in M3. Confirm this interpretation of "base" at M1. Until Ice is integrated, M2 return excludes natural Ice and is **not** the final Standard-mode RTP.

## 5. Progressive PAR approach

Maintain one editable master workbook, planned `Candy/output/excel/candy_swipe_rtp_parameters.xlsx`, plus immutable, versioned milestone snapshots. Use shared input/formula sheets and explicit per-mode/per-policy rows, not independent copied workbooks that can drift.

Every feature slice delivers, together:

1. Approved rule/state change and probability inputs.
2. Implementation and named deterministic fixtures.
3. New/updated editable PAR tabs and named parameter references.
4. Component/whole-round payout checks and replay expected values.
5. Evidence report identifying enabled features and exclusions.

Before full integration, disable not-yet-built features with explicitly labelled development configurations. Never claim these configurations reproduce production odds or the final 93% target. The detailed worksheet catalog, formulas and artifact contracts are in the LaTeX companion.

## 6. Implementation steps and tasks

Paths below are **planned artifacts**, not files already delivered. Tasks consume approved inputs; unresolved decisions block dependent tasks. Each task is one bounded authoring/implementation activity; checker tasks consume the frozen result, not a moving branch.

### P0. Rules, feasibility and approved design (M1)

Requirements: REQ-001 through REQ-030 (all-mode specification/design, not implementation).

- [ ] T001 [Plan:P0] **Rules**: author `Candy/output/catalog/candy_swipe_rag_packet.md` and `coverage_matrix.csv` in that directory. Map every requirement below and every observed combination to source page/capture, ruling, fixture ID and expected result; identify missing capture requests. Update `Candy/decisions.md` only with actual approvals.
- [ ] T002 [Plan:P0] **Math design**: after the relevant T001 rulings, write `Candy/output/design/math_contract.md` specifying state fields, approved event priority, independent initial/refill laws, RNG/key conventions, policy score/ties, exact settlement and server replay design. Record an RTP/strategy/2.5-rate/guarantee feasibility assessment and precision decision in `Candy/output/reports/m1_feasibility.md`. Do not invent missing architecture inputs or numerically claim feasibility.
- [ ] T003 [Plan:P0] **Implementer**: after T002 approval, create the approved schema in `Candy/output/schema/replay.schema.json`, the lockfile `Candy/requirements.lock`, and the documented single entry command in `Candy/reproduce.ps1`. Establish exact numeric ranges, platform adapter choice and run identities. Do not install dependencies during planning.
- [ ] T004 [Plan:P0] **Implementer**: after T003 and relevant P1/P2 slices, generate `Candy/output/fixtures/m1.jsonl` and `m1_expected.jsonl` from recorded seeds. Include rejected swap/no debit, zero, paying opening, second refill with multiplier, both stake limits, full intermediate boards and independently checkable awards. Label as initial test data, not tuned release.

M1 gate: client-approved rulings for all fixture paths, full open-rule matrix and feasibility/precision decision; client can consume the first pack. T004 may use a narrow P2 path before all P2/P3 work is complete, but cannot fake a complete base engine.

### P1. Minimal swap/cascade model (development slice; M1)

Requirements: REQ-004 through REQ-007, REQ-016, REQ-018, REQ-025, REQ-026.

- [ ] T005 [Plan:P1] **Implementer**, after T003: implement `Candy/src/board.py`, `Candy/src/swipe.py`, `Candy/src/cascade.py`, `Candy/src/payout.py` and `Candy/src/outcome_generator.py` for approved six-colour board law, canonical legal actions, invalid moves, plain three-piece lines, deduplicated clears, gravity/refill and exact chain counts. No specials, magic or Ice yet; clearly mark the reduced rule subset.
- [ ] T006 [Plan:P1] **Implementer**, after T005: create/update `Candy/src/par_workbook.py` and the master workbook's `ReadMe`, `RuleMatrix`, `Inputs`, `Modes`, `Symbols`, `InitialBoard`, `Refill`, `BaseCascade`, `Settlement`, `Fixtures` sheets. Add `Candy/tests/test_base.py`; verify per-step remainders are discarded and the initial clear can pay. Preserve full expected states in `Candy/output/fixtures/p1.jsonl`.

Exit: deterministic base state transitions, zero/debit boundary and arithmetic examples reconcile. Do not call ordinary match-3 behavior a complete implementation of PDF shape clears.

### P2. Full shape-clear rules and collected multipliers (M1-M2)

Requirements: REQ-006, REQ-007, REQ-018, REQ-025, REQ-026.

- [ ] T007 [Plan:P2] **Implementer**, after T006 and D05/D07: extend `Candy/src/cascade.py` for 4-line row/column clears, 5+ colour clears and L/T/+ rectangles; add `Candy/src/multipliers.py` for the approved collection law. Sum multiplier values, not products.
- [ ] T008 [Plan:P2] **Implementer**, after T007: add `ShapeClears` and `Multipliers` PAR sheets through `Candy/src/par_workbook.py`; add `Candy/tests/test_shapes_multipliers.py` and `Candy/output/fixtures/p2.jsonl`. Prove overlap union and the PDF example C=4, M=2+5 gives 1.35 B, plus paying opening and second-refill paths for T004.

Exit: all approved shape precedence cases and exact multiplier timing pass; development probabilities remain labelled provisional.

### P3. Rockets, bombs and shuffle; complete pre-Ice base (M2)

Requirements: REQ-008, REQ-009, REQ-016, REQ-018, REQ-025, REQ-026.

- [ ] T009 [Plan:P3] **Implementer**, after T008 and D06/D08: implement `Candy/src/specials.py` and shuffle transitions in `Candy/src/cascade.py`. Cover first-step swapped specials, next-step armed specials after gravity, persistent identity/coordinates, clipped bombs, overlap and immediate shuffle boundaries.
- [ ] T010 [Plan:P3] **Implementer**, after T009 and the base policy approval under D16: add `Specials`, `Shuffle` and preliminary `StrategyComparison` PAR tabs, `Candy/tests/test_specials_shuffle.py`, `Candy/output/fixtures/p3.jsonl`, base `Candy/src/policies.py` and `Candy/src/simulator.py`, and the pre-Ice base snapshot. Freeze the base configuration in `Candy/configs/base_development.json`; distinguish rule probabilities from observed rates. Include runnable, seeded base simulation and policy report generation for M2, without claiming final five-mode balance.
- [ ] T011 [Plan:P3] **Verifier**, after T010 and T004: implement `Candy/tests/independent_payout.py` from signed equations, not production payout calls; reconcile `Candy/output/reports/m2_base_verification.md` and a preliminary `m2_base_strategy.md` to the frozen workbook/config/export. Natural Ice and final Standard return are explicitly excluded.

Exit: M1/M2 samples independently reproduce; the client/server teams can consume the base schema. No final five-mode acceptance claim.

### P4. Meter and natural Ice (M3)

Requirements: REQ-010 through REQ-012, REQ-016, REQ-017, REQ-025, REQ-026.

- [ ] T012 [Plan:P4] **Implementer**, after T010 and D09/D10/D15: implement `Candy/src/meter.py` and `Candy/src/ice.py`. Track natural trigger, block identities/hit counters/visible and hidden values, bonus-wide chains, broken-ice multipliers and extra moves, including on the last move. Preserve root paid-entry attribution.
- [ ] T013 [Plan:P4] **Implementer**, after T012: extend `Candy/src/specials.py` with Ice stopping/hit interactions; add `Candy/tests/test_ice.py` and `Candy/output/fixtures/p4.jsonl` for zero ice broken, zero bonus, simultaneous hits, final block, extensions, expiry, shuffle interactions and capped natural trigger plus bonus. Add `Meter`, `Ice`, `NaturalBonus` PAR tabs.

Exit: the natural feature is one independently reconcilable component of its triggering paid round, not a second paid bet.

### P5. Extra Luck, 2 B (M3)

Requirements: REQ-002, REQ-013, REQ-016, REQ-020 through REQ-023.

- [ ] T014 [Plan:P5] **Implementer**, after T013 and D12: implement the approved parameterization in `Candy/configs/extra_luck.json` and mode selection in `Candy/src/modes.py`; add `ExtraLuck` PAR rows and `Candy/tests/test_extra_luck.py`. Record complete example `Candy/output/fixtures/p5.jsonl`.
- [ ] T015 [Plan:P5] **Verifier**, after T014: compare natural Ice entries per paid play with Standard in the approved persistent-session protocol. Record rates, ratio, uncertainty, meter initialization/reset/mode-switch schedule and feasibility in `Candy/output/reports/extra_luck_entry_rate.md`. Reject symbol-weight ratios as a proxy for the 2.5-times entry-rate requirement.

Exit: mode cost, reference behavior and approved rate tolerance are evidenced; final precision still belongs to M4.

### P6. Enhanced Moves, 50 B (M3)

Requirements: REQ-002, REQ-014, REQ-025, REQ-026.

- [ ] T016 [Plan:P6] **Implementer**, after T010/T014 and D13: add `Candy/configs/enhanced_moves.json`, `EnhancedMoves` PAR tab, `Candy/tests/test_enhanced_moves.py` and `Candy/output/fixtures/p6.jsonl`. Prove the multiplier-break guarantee over the supported board law and every legal action; give increased rocket/bomb frequencies, not just selected examples.

Exit: guaranteed multiplier break remains true on edge boards, with natural Ice integrated using P4 before M3 acceptance. P6's shared-mode integration also waits for T014 if it edits `Candy/src/modes.py`.

### P7. Ice Bonus Buy, 100 B (M3)

Requirements: REQ-002, REQ-012, REQ-015 through REQ-017, REQ-025, REQ-026.

- [ ] T017 [Plan:P7] **Implementer**, after T013/T014 and D11: add `Candy/configs/ice_buy.json`, entry/save/restore logic in `Candy/src/modes.py`, the `IceBuy` PAR tab, `Candy/tests/test_ice_buy.py` and `Candy/output/fixtures/p7.jsonl`. Begin with five moves and prove regular board/meter restoration, interruption recovery and no extra debit on free moves.

Exit: exact entry/completion/return snapshots and independent buy return denominator 100 B reconcile.

### P8. Multi Mayhem, 1,000 B (M3)

Requirements: REQ-002, REQ-015 through REQ-018, REQ-025, REQ-026.

- [ ] T018 [Plan:P8] **Implementer**, after T016/T017 and D14: implement `Candy/configs/multi_mayhem.json`, state/activation and refill behavior in `Candy/src/modes.py`, `MultiMayhem` PAR tab, `Candy/tests/test_multi_mayhem.py` and `Candy/output/fixtures/p8.jsonl`. Test the approved half-of-49 selection exactly and persistence boundaries.
- [ ] T019 [Plan:P8] **Implementer**, after T018: implement the agreed mathematical session transition/replay harness in `Candy/src/session.py`, not a live wallet/server. Add `Candy/tests/test_session.py`, `Candy/output/fixtures/session_boundaries.jsonl` and `StateTransitions` PAR rows for all mode toggles, B changes, exits/refreshes, duplicate/interrupted requests and zero/one-debit/one-award invariants.
- [ ] T020 [Plan:P8] **Verifier**, after T015/T019: reconcile a full example of every paid entry and natural Ice in `Candy/output/reports/m3_integration.md`; audit the coverage matrix, feature compositions and config/replay parity. Include zero/below/equal/above-cost, rare and capped classes where reachable; document evidence for any unreachable class.

Exit: M3 all-feature pack complete. No mode or rule is substituted by a generic bonus-buy approximation.

### P9. Final balancing, strategy and server handoff (M4)

Requirements: REQ-003, REQ-019 through REQ-030.

- [ ] T021 [Plan:P9] **Implementer**, after T020 and D16/D17: produce approved `Candy/src/policies.py`, `Candy/src/simulator.py` and RNG implementation; generate one frozen config per mode, the complete workbook, `Candy/output/reports/strategy_report.json` and `strategy_report.md`. Run at least 1,000,000 paired paid rounds per mode for the final config, with session-aware CIs and separately stated tail limitations. Export weights/configs, not just simulator seeds.
- [ ] T022 [Plan:P9] **Verifier**, after T021: produce `Candy/output/reports/independent_return.md`, `settlement_25_stakes.csv` and `par_reconciliation.json`; use an independent analytical/conditional-enumeration/renewal argument appropriate to the approved model, not the production simulator as its own theoretical proof. Reconcile all 25 stakes, cap boundaries, both policies and per-mode contribution totals.
- [ ] T023 [Plan:P9] **Implementer + verifier sequentially**, after T022: perform two consolidated tuning rounds and two server-comparison rounds. Store discrepancy expected/actual vectors and resolution evidence in `Candy/output/reports/server_comparison.csv`; regenerate affected fixtures, PAR, hashes and policy runs after each config/rule change. Agreed missing features remain defects, not optional extras.
- [ ] T024 [Plan:P9] **Coordinator**, after T023 and independent verification: assemble `Candy/output/releases/M4/manifest.json`, reproduction instructions, commercial component/license inventory and closed coverage. Obtain client approval; prepare a source tag only with authorization. Record ten-business-day/12-hour support allocation and 30-day signed-rule defect window, with dates confirmed under D19.

Exit: final checks pass independently, or M4 remains FAIL/awaiting decisions. A pooled RTP, favourable seed or config change after measurement cannot close acceptance.

## 7. Dependency graph

Dependencies are prerequisites, not merely list order:

```text
T001 -> T002 -> T003 -> T005 -> T006 -> T007 -> T008
T003 + T008 -> T004
T008 -> T009 -> T010
T004 + T010 -> T011
T010 -> T012 -> T013
T013 -> T014 -> T015
T010 + T014 -> T016
T013 + T014 -> T017
T016 + T017 -> T018 -> T019
T015 + T019 -> T020 -> T021 -> T022 -> T023
T011 + T023 -> T024
```

In addition, each task's Dxx decisions and approved design sections are prerequisites. T011 is required to accept M2 and must pass before M4 (T024); it can be checked against its frozen snapshot while P4 proceeds. Each implementer stage internally waits for its own focused verifier result before milestone acceptance.

No game implementation begins from this draft. First authorized work is T001; T002 waits for adequate approved requirements. A failed requirements/design gate blocks downstream implementation, even if a calendar milestone is near.

## 8. Required validation and statistical design

- Deterministic fixtures compare every state transition, not final payout alone. Each stage adds edge cases to the existing fixture/coverage set.
- The client comparison consumes the exact source/config/export revision used for the evidence run.
- Arithmetic vectors include the PDF C=4, M=7 case and per-step remainder loss; all-25-stake tests must demonstrate actual KRW outputs rather than asserting scaling.
- Policies see only pre-action observable state. Define action orientation, deterministic ties and Ice decisions. No hidden values or future refill stream access.
- Use at least 1,000,000 paid-round pairs **per mode**, with each policy's full natural-bonus decisions included. Pair independent session roots/seeds; preserve each policy's diverging board and meter history rather than resetting every round to an artificial common state.
- Ratio estimator: total gross KRW awards / total actual KRW debits. For varying stakes/costs, do not replace this with an unweighted mean of round-normalized payouts.
- Use independent paired sessions as the uncertainty unit (e.g. paired session-cluster bootstrap of ratios). Do not treat all dependent moves as IID. Predetermine initialization, session length/reset, burn-in if justified, stopping and confidence procedures.
- Separate single-mode and mode-switching experiments. Attribute accepted free moves/trigger bonus to its root entry exactly once; additionally expose meter carry-in/carry-out to study switching advantages.
- Report each mode/policy with 95% CIs, paired differences and independently justified return; seek M1 approval of precision and acceptance. A 93% central target/92-94% band is not guaranteed feasible.
- Late tuning invalidates downstream measurements: rerun on the final config. Show tail counts, capped/uncapped contribution and any defensible bound or approved follow-up test.

## 9. Planned artifact layout

```text
Candy/
  Candy-Swipe-Math-Milestones.pdf                 supplied source
  plan.md, decisions.md                         current planning deliverables
  checkpoints/                                  current draft traceability
  configs/                                      future per-mode probability configuration
  src/                                          future mathematical source and generators
  tests/                                        future focused tests and independent oracle
  requirements.lock, reproduce.ps1               future pinned environment and entry command
  output/
    catalog/                                    future normalized rules, captures index, coverage
    design/                                     future approved mathematical/server contract
    latex/candy_swipe_par_plan.tex               current PAR/artifact design
    latex/candy_swipe_par_plan.pdf               compiled planning document
    excel/candy_swipe_rtp_parameters.xlsx        future editable master PAR
    schema/                                     future versioned server/replay schema
    fixtures/                                   future seeded cases and exact expected states
    reports/                                    future evidence and comparisons
    releases/M1 ... M4/                          future immutable milestone bundles
```

The project-specific location keeps this game's outputs separate from existing game work. It follows the skill's catalog/LaTeX/Excel/source/report families; this planning task intentionally does not generate its full mathematical package. Only adapt outputs to Stake Engine books/index/lookup requirements after D18, without sacrificing interactive behavior.

## 10. Requirement mapping

REQ IDs below are local traceability labels assigned to the supplied PDF, not additional agreed rules. "Evidence" means planned evidence, not completion.

| REQ ID | PDF | Required behavior/deliverable | Plan items | Planned evidence |
|---|---|---|---|---|
| REQ-001 | p1,p3 | Reference-v59 rule/capture/ruling/fixture matrix; approvals for deviations and unreachable combinations | P0,P8,P9 | catalog packet; coverage matrix; approvals |
| REQ-002 | p2 | Five distinct entries with prices 1/2/50/100/1000 B | P0,P5,P6,P7,P8 | mode configs; debit fixtures; PAR Modes |
| REQ-003 | p2,p4 | All 25 KRW stakes; both limits; maximum debit 200,000,000 | P0,P9 | settlement_25_stakes.csv; endpoint vectors |
| REQ-004 | p2,p3 | Six-colour 7x7 board, initialization/refill law, dead-board handling | P0,P1 | board model/config; board/dead cases |
| REQ-005 | p2,p3 | Adjacent swap legality, special swaps, invalid moves and legal enumeration | P0,P1,P3 | swipe source/tests; rejected/special fixtures |
| REQ-006 | p2 | 3,4,5+,L/T/+ clears; simultaneous union/gravity/refill | P0,P1,P2 | shape source; ShapeClears/BaseCascade PAR |
| REQ-007 | p2 | Step-floor chains; summed multipliers; free first chain once; paying opening | P0,P1,P2 | payout/independent oracle; exact examples |
| REQ-008 | p3 | Rocket direction/ice stopping, clipped bombs, first/next-step arming and interactions | P0,P3,P4 | specials source; interaction fixtures/PAR |
| REQ-009 | p3 | Refill shuffle immediately ends play, retains earnings; initial/dead board separate | P0,P3,P4 | priority rule; shuffle boundary vectors |
| REQ-010 | p3 | Three-magic meter, natural Ice trigger and trigger-win-plus-bonus | P0,P4 | meter source/PAR; natural-entry vectors |
| REQ-011 | p3 | Five-move Ice, two rows, hit counts, hidden/visible values, adjacent cracking | P0,P4 | Ice source/PAR; hits/reveal/destruction cases |
| REQ-012 | p3 | Extra moves on every broken magic, bonus-wide chains/ice multipliers and terminal edges | P0,P4,P7 | Ice source; extension/expiry/zero/cap cases |
| REQ-013 | p2,p4 | Extra Luck 2.5-times Ice probability per paid play with meter active | P0,P5,P9 | rate report; mode config/PAR |
| REQ-014 | p2 | Enhanced multiplier-break guarantee and increased specials | P0,P6 | support proof/edge tests; frequencies |
| REQ-015 | p2 | Ice Buy save/restore; Multi Mayhem half49/refill/activation semantics | P0,P7,P8 | entry/return/half-board fixtures; PAR tabs |
| REQ-016 | p3 | Persistent board/meter, mode/B changes, choices, exit/refresh and no-move behavior | P0,P1,P3,P4,P5,P7,P8 | session contract; transition matrix |
| REQ-017 | p3 | Interrupted/duplicate accepted results resume; one debit/award; unspent versus earned state | P0,P4,P7,P8 | root-entry ledger; resume/dedup cases |
| REQ-018 | p2,p4 | Exact whole-KRW settlement/cap order, 49,999.95 B; below/at/above cap | P0,P1,P2,P3,P8,P9 | approved settlement; all-stake/cap oracle |
| REQ-019 | p4 | Non-overlapping contributions, gross/actual-charge RTP, buy stats and full risk metrics | P0,P9 | Summary/Contributions/Distribution PAR; reports |
| REQ-020 | p4 | One config/mode for both policies; 93% central/92-94% band feasibility | P0,P5,P9 | feasibility ruling; hashed configs; per-policy CIs |
| REQ-021 | p4 | Uniform-legal and deterministic visible-only policy, defined scoring/ties/bonus choices | P0,P5,P9 | policy spec/source; no-hidden-info tests |
| REQ-022 | p4 | >=1m paired rounds/mode, seeds/sample sizes, session-aware 95% CIs/differences | P0,P5,P9 | run manifests; strategy report |
| REQ-023 | p4 | Independently justified return; tails/precision; strategy/mode-switching advantage | P0,P5,P9 | independent_return.md; tail/switch evidence |
| REQ-024 | p4 | Original editable source/PAR/weights, RNG versions, locks and one-command reproduction | P0,P9 | source/lockfile/workbook/reproduce.ps1 |
| REQ-025 | p1,p4 | Versioned schema/sample exports, all intermediate states and independent expected results | P0,P1,P2,P3,P4,P6,P7,P8,P9 | schema; fixture packs; independent oracle |
| REQ-026 | p3,p4 | Zero/below/equal/above-cost/rare/cap cases where reachable, post-tuning parity | P0,P1,P2,P3,P4,P6,P7,P8,P9 | coverage matrix; parity report |
| REQ-027 | p1,p4 | Four milestone packages, tagged revision and matching hashed artifacts/verification command | P0,P9 | release manifests; authorized tags; reproduction |
| REQ-028 | p4 | Two tuning/two server rounds; 12h/10-day support; 30-day signed-rule defect corrections | P0,P9 | discrepancy ledger; support/approval log |
| REQ-029 | p4 | Commercial rights/component restrictions listed; exclusions and client server/UI/wallet boundary | P0,P9 | component/license inventory; agreed terms |
| REQ-030 | p1 | Kickoff-dependent weeks1/3/5/6 schedule, first usable pack and calendar confirmation | P0,P9 | approved calendar; M1 fixture manifest |

## 11. Current gate result

- Document coverage: 30 source-derived requirements mapped to 10 plan items and 24 tasks.
- Implementation authorization: **FAIL** until signed rule/design/export inputs exist for the selected stage.
- Numerical/fixture acceptance: **not run**; no implementation or claimed simulation result accompanies this plan.
- First proposed action after approval: dispatch T001 to the rules role, then submit the D01-D19 rulings for client decisions. Keep rules, mathematical design, generation and independent validation separate.

## 12. Rebuilding the planning PDF

From the repository root, with an existing LaTeX installation:

```powershell
Set-Location .\Candy\output\latex
pdflatex -interaction=nonstopmode -halt-on-error -no-shell-escape candy_swipe_par_plan.tex
if ($LASTEXITCODE -eq 0) {
    pdflatex -interaction=nonstopmode -halt-on-error -no-shell-escape candy_swipe_par_plan.tex
}
```

The second pass resolves the contents and cross-references. This rebuilds only the [planning PDF](output/latex/candy_swipe_par_plan.pdf), not a game implementation, workbook or simulation result. Temporary LaTeX auxiliary files need not be included in the delivery.
