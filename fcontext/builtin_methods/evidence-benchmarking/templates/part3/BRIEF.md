# BRIEF — external yardstick per topic ({project})

One BRIEF for every topic subagent. Each subagent owns one topic and writes one file: `research/part3/T<n>.md`.

## Background
(What the material must answer, for whom, what is already decided, and what is out of scope.)

## Terms
See `research/glossary.md`.

## Inputs (read-only)
- `research/scenarios.md`, `research/ssot.md`, the best-practice notes, repository paths.

## What to do
1. Pick 3–5 recommended practices for your topic that show up in the user story and can be checked.
2. Give each practice a concrete "what if" ("What if someone swaps the member id in the request?").
3. Check each system against the "what if" in the code. Do not copy research conclusions; where they differ, the code wins — say where.
4. Verdicts: ✓ done / ◐ partly / ○ not yet / — not applicable. Every ◐ or ○ gives the reason (met / not met) and evidence (file:line or §).
5. For a system being replaced, first say what its design solved.
6. 1–2 discussion questions, from trade-offs the sources admit or from how the systems differ.
7. Takeaway options for the team to decide — options, not conclusions.

## Writing rules
- Facts only; "(inferred)", "(not verified)". Neutral wording. Nobody's opinion is a conclusion.
- Repositories read-only. Write only your own file; do not run scripts that write shared files.

## Output: `research/part3/T<n>.md` (fixed structure)
```
# T<n> <topic>

## Scene
## Recommended practice (one line)
## Recommended practice + what if
| # | Practice (source) | What if… | System A | System B |
|---|---|---|---|---|
| ① | … | … | ◐ one-line reason | ✓ one-line reason |
## Basis for each verdict
### ① <practice>
- System A: ◐ … Met: …; not met: … Evidence: `file:line`
- System B: ✓ … Evidence: `file:line`
- Differences from the research files: none / …
## In one line
## Discussion questions
## Takeaway options (for the team to decide)
## Presenter script
## Sources
- [Title](URL) (publisher, date): one line
```

## Hand back (30 lines max)
Every verdict, differences from the research files, unverified points.
