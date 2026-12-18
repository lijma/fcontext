---
id: evidence-benchmarking
name: Evidence Benchmarking
summary: "Measure the current state against an external yardstick, item by item, with evidence for every verdict; audit it into a single source of truth, keep it as citable research, then present it."
when:
  - "The question is how well one or more existing systems do something, and where to go next"
  - "The result will be shared or will back a decision (session, memo, design review)"
  - "Verdicts must survive questions: each one needs code or document evidence"
not_when:
  - "There is no system to measure (a general how-to or a landscape survey): use a literature-review style method"
  - "A quick fact lookup or a one-off answer in chat"
maturity: tried
version: "1.0"
---

# Evidence Benchmarking

**In one line**: measure the current state against an external yardstick, item by item, with evidence for every verdict; audit it into a single source of truth, keep it as citable research, then present it.

Benchmarking means "compare against a reference": here the reference is external primary sources (vendor docs, standards, regulations), never "what we think is good". It is not about scores or rankings.

## Principles
1. **Facts first.** Conclusions come from code (`file:line`), document sections (§), written records, or audited research in the library (`[[project/doc]]`). Anyone's statement used as a conclusion needs owner review.
2. **External yardstick.** Use primary sources and record the trade-offs they admit.
3. **Every verdict has a reason.** ✓ done / ◐ partly / ○ not yet / — not applicable. Every ◐ or ○ states what is met, what is not, and the evidence.
4. **Audit, do not copy.** Spot-check research results against the code or the source; log every correction.
5. **Neutral wording.** "not yet", "can be strengthened" — not "gap", "defect", "failure". When a system is being replaced, first say what it solved.
6. **Internal notes stay internal.** Working rules, presenter hints and process descriptions never appear in shared material.
7. **"Decided" lists only hold what the owner confirmed.** Everything else is open.
8. **One glossary** for all material and translations.

## Steps
1. **Frame** — audience, question, output, decided (with source) and open items, one user story that runs through everything. Write it in the project README; confirm the outline page by page.
2. **Scenarios** — split the story into numbered steps (S1.1 …), each with the module involved and the expected handling; fix the answer format (`research/scenarios.md`).
3. **Current state** — one subagent per system, same scenarios and format, repositories read-only, each writes only its own file.
4. **Audit into a single source of truth** — merge per-step; spot-check 3–5 key claims per system against the code; spot-checks and corrections get their own sections; build a review page.
5. **External yardstick** — research recommended practice first; then one subagent per topic (T1…Tn) with one shared BRIEF (`research/part3/BRIEF.md`): practice + "what if", a verdict per system.
6. **Directions** (when the next steps matter) — one subagent per topic with `research/part4/BRIEF.md`; fixed values for order / size / owner / launch-gate candidate; no dates.
7. **Present** — plan a session (`fcontext research session new`), choose an interaction per content type, build through fdesign.

## Outputs
```
README.md                 abstract: framing, builds-on, log
research/scenarios.md     story, steps, expectations, answer format
research/<system>.md      current state per system
research/ssot.md          merged table + spot-checks + corrections
research/part3/T<n>.md    practice + what if, per topic (fixed headings)
research/part4/T<n>.md    directions, per topic (fixed headings and values)
research/glossary.md      terms (and zh/en pairs when bilingual)
```

## Quality checks (`checks.json`)
- Wording: banned words in zh and en (quoted examples are allowed).
- A ◐/○ cell in a table must carry a reason.
- A ◐/○ verdict line in part3 basis bullets must cite evidence (`file:line`, `§`, or "section").
- part3 / part4 topic files must contain the fixed headings (zh or en).
- part4 direction rows must use the fixed values for order, size and gate.
- `.en.md` files must match their source in lines, table rows and headings.

## Pitfalls
- Subagents running scripts that rewrite shared files → BRIEF says "write only your own file"; the main session runs generators.
- Structure not fixed → parsing fails; give exact headings and values in the BRIEF and ask for a self-check.
- Options written as "decided" → the owner changes one and everything is rewritten.
- Internal notes, presenter hints or process descriptions on a shared page → remove them.
- Translation breaks structure → check lines and table rows.
- Research scattered in task folders → keep it in the library and cite it.
