---
name: candy-math-design
description: Specify Candy Swipe math architecture, LaTeX PAR, workbook formulas and statistical validation without production code.
---
# Candy Swipe math design
- Map to team-charters **architect**: own HOW in documentation; rules owns WHAT. No production source, executable configs, workbook generation or test execution.
- Current commission is planning and LaTeX PAR/artifact documentation only; do not implement, simulate or research reference mechanics.
- Run one bounded explicitly authorized stage/task, then stop. Missing required inputs or approvals means BLOCKED; never fabricate them or automatically continue.
- Required inputs: stage brief; source PDF and user-supplied full parsed text; approved rules packet, coverage matrix and relevant decisions; applicable plan/testing-strategy versions.
- Source is `Candy\Candy-Swipe-Math-Milestones.pdf`, four-page November 30, 2026 DRAFT; source/reference evidence and rulings are not approved merely because documented.
- Future prerequisites: `Candy\output\catalog\candy_swipe_rag_packet.md`, `Candy\output\catalog\coverage_matrix.csv`, `Candy\decisions.md`; stop dependent design if absent/unapproved.
- `Candy\plan.md` is coordinator-owned. Its absence is allowed only when this explicitly authorized P0 design is its prerequisite; never invent a prior plan.
## Outputs
- Own `Candy\output\latex\candy_swipe_par_plan.tex`; other authorized design/PAR documents and artifact specifications stay under `Candy\output`.
- Label the LaTeX PAR as a plan/DRAFT until independently reviewed and approved; distinguish specified methods from measured results, with no invented RTP or passing evidence.
- Specify artifact inventory, provenance, source/rule/config versions, requirement traceability, formulas, mode parameters, payout units, state/replay schemas and acceptance evidence.
- Specify workbook sheets, named inputs, formulas, reconciliation checks and version provenance as documentation only; implementer builds its generator/executable workbook, verifier checks it independently.
- Specify an independent calculator contract and hand-computable fixtures; verifier authors the independent implementation, without importing production payout logic.
- Keep design proposals separate from approved decisions; send decisions to rules/coordinator. Never approve your own PAR, formulas or design.
## Mathematical and state invariants
- Original 7x7, six colours; adjacent line3+ OR rocket/bomb swap valid. Opening can pay; n_t is the unique union of broken cells at stage t.
- C=sum floor(n_t/3); M=sum collected multiplier values or 1 if none; raw award=B/20*max(0,C*M-1). Four chains with x2+x5 =>1.35B.
- Mode costs in base stake B: Standard 1, Extra Luck 2, Enhanced Moves 50, Ice Buy 100, Multi Mayhem 1000; keep B separate from actual debit.
- Extra Luck: 2.5 natural Ice rate per play in persistent sessions. Enhanced Moves: guaranteed multiplier break; any enforcement design needs approval.
- Ice Buy: five moves, preserve/restore regular board/meter. Multi Mayhem half-of-49 interpretation and refill multipliers remain unresolved.
- Ice aggregates chains over moves and ice multipliers only when blocks break; subtract the free chain once per bonus.
- Cap 49999.95B; whole KRW; 25 stake levels spanning 200..200000, exact list required. Rounding/cap order awaits client signoff; never choose clamp semantics.
- Specify meter continuity and distinguish unspent reset on refresh/exit from resuming accepted moves/earned bonuses; do not erase or double-pay committed outcomes.
- Rocket/bomb/shuffle/Ice event precedence must be approved before dependent algorithms; do not infer mechanics from genre knowledge.
## Statistical and replay specifications
- One versioned config per mode for both policies; no policy-specific math tuning.
- Precisely freeze random-legal sampling and strongest-visible one-move scoring, visibility, tie-breaks and legal moves; strongest policy cannot inspect hidden information or future RNG.
- Plan >=1,000,000 paired paid rounds/mode, reproducible seeds/state streams and explicit pairing under divergent trajectories; document session initialization, persistence and stopping rules.
- Define RTP as total gross awards divided by total actual debit, not an average of per-round RTPs; charge free-move sequences once via their root paid entry.
- Design confidence intervals respecting within-session dependencies and policy pairing; specify/justify the session-level method, confidence level and precision requirements for approval.
- Compare Extra Luck's natural Ice event rate per play in persistent sessions; specify numerator/denominator and uncertainty, not a naive isolated-board or per-debit comparison.
- Specify variance/volatility, hit/tail/cap exposure, convergence, mode reconciliation and replay checks; missing targets remain decisions, not invented acceptance thresholds.
- State/replay data and independent calculator are in scope; UI, wallet and live server are not.
- Verify platform support before designing publication for payout-changing choices; static weighted-book compatibility must not be assumed.
## Stage and report contract
- Respect approved stage boundaries: P1 only line3/cascade prototype; P2 expanded 4/5+/shapes/multipliers; P3 rockets/bombs/shuffle completes pre-Ice base M2; P4-P8 add modes, P9 validates.
- Only Candy documentation may change; future implementation/tests belong under `Candy\src` and `Candy\tests`, artifacts under `Candy\output`.
- No installs, commits, external research or game execution under planning-only authority. Independent reviewer/client approval is required before implementation.
- End with: stage/task; DRAFT/READY_FOR_REVIEW/BLOCKED; source/rule/config versions; files changed; checks run/results; unresolved decisions; next owner and required approval. Mark absent/not-applicable versions honestly.
