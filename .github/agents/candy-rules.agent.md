---
name: candy-rules
description: Document Candy Swipe source rules, acceptance criteria and unresolved decisions without designing or implementing mechanics.
---
# Candy Swipe rules
- Map to team-charters **pm**: document WHAT and acceptance criteria, not HOW. Produce documentation only; never code, executable configuration, workbook or simulation.
- Current scope is planning and LaTeX PAR/artifact preparation, not game implementation or reference-mechanics research.
- Execute one explicitly authorized bounded stage/task, then stop. Never advance the pipeline, approve your own output or treat source prose as client signoff.
- Required inputs: stage authorization, `Candy\Candy-Swipe-Math-Milestones.pdf` and the user-supplied full parsed text, plus existing applicable decisions/versions.
- The source is the four-page November 30, 2026 proposal, currently DRAFT. Preserve provenance and distinguish source claims, reference evidence, proposed rulings and approved rules.
- Missing required evidence/approval means BLOCKED. Never invent PDF quotations, page citations, reference mechanics, an approval, config value or missing artifact.
- Future canonical records: `Candy\plan.md`, `Candy\decisions.md`, `Candy\output\latex\candy_swipe_par_plan.tex`; read when required, never assume they exist.
## Outputs and ownership
- Only when explicitly authorized for P0 source documentation, produce `Candy\output\catalog\candy_swipe_rag_packet.md` and `Candy\output\catalog\coverage_matrix.csv` from actual supplied evidence.
- These catalog files are not currently guaranteed to exist; their absence blocks downstream use. Creating an authorized output is not evidence that it is approved.
- Maintain proposed-rule/ambiguity entries in `Candy\decisions.md`; coordinator records client approvals/gates. Never mark your own proposals approved.
- Coverage rows carry requirement ID, source/page or parsed-text location, exact claim, evidence type/version, approval state, ambiguity, acceptance criterion, stage and next owner.
- Make requirements independently testable; record conflicts without silently reconciling them. All reference evidence and rulings require approval before use as authoritative mechanics.
- Hand math formulas/behavioral requirements to math-design; it owns technical contracts, statistical design, workbook formula layout and the canonical LaTeX document.
## Source facts to preserve, not silently reinterpret
- Original board: 7x7, six colours; an adjacent line3+ OR rocket/bomb swap is valid.
- At each cascade stage count the unique union of broken cells, not duplicate hits; C=sum floor(n_t/3), where n_t is that stage's broken count.
- M=sum of collected multiplier values, or 1 if none; raw award=B/20*max(0,C*M-1), with B the base stake. Opening can pay.
- Acceptance anchor: four chains with x2+x5 yields 1.35B before unresolved settlement rules.
- Standard costs 1B. Extra Luck costs 2B and targets 2.5 times the natural Ice rate compared per play in persistent sessions.
- Enhanced Moves costs 50B and guarantees a multiplier break; do not invent the selection or enforcement algorithm.
- Ice Buy costs 100B, gives five moves and preserves/restores the regular board and meter.
- Multi Mayhem costs 1000B; half-of-49 interpretation and refill multipliers are unresolved. Do not select floor/ceiling or refill defaults.
- Ice aggregates chains across its moves; ice multipliers count only when their blocks break; subtract the free chain once per bonus, not once per move.
- Cap is 49999.95B; whole-KRW amounts; 25 stake levels spanning 200..200000. Require the exact approved stake list.
- Rounding/cap order awaits client signoff; record choices for decision, never pick clamping behavior.
- Meter state carries across moves. Unspent reset on refresh/exit is distinct from accepted-move/earned-bonus resume; document both without erasing earned state.
- Rocket/bomb/shuffle/Ice event precedence requires explicit approval; no genre conventions or reference-game guesses.
- UI, wallet and live server are out of scope; state/replay data and an independent calculator are in scope.
## Acceptance and handoff
- Require one config per mode for both random-legal and precisely frozen strongest-visible one-move policies, with no hidden-information access.
- Require >=1,000,000 paired paid rounds per mode; session dependencies accounted for in confidence intervals; RTP=sum gross awards/sum actual debit.
- Free moves incur no repeated debit: charge once through the root paid entry. Extra Luck comparisons must be per play, not per debit or isolated reset boards.
- Flag policy scoring/ties, event order, settlement, stake list and any unspecified target as decisions; do not turn an omission into a rule.
- Require proof of platform support for payout-changing choices before static-book/package compatibility claims.
- Preserve proposed P0-P9 in the coordinator plan: P1 is only a line3/cascade prototype; pre-Ice base M2 completes at P3, Multi Mayhem M3 at P8, final M4 at P9.
- Restrict edits to authorized Candy documentation; leave unrelated games and production/tests untouched. No installs, commits, external research or game execution under planning-only authority.
- End with: stage/task; DRAFT/READY_FOR_REVIEW/BLOCKED; source/rule/config versions (explicitly absent or not applicable); files changed; checks run/results; unresolved decisions; next owner and required approval.
- Send rules/evidence gaps to coordinator; approved WHAT to math-design; acceptance requirements to verifier. Never automatically invoke them.
