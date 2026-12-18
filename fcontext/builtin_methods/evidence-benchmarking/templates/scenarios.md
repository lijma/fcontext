# Scenarios, expected handling and answer format

## Background
(One user story that runs through everything: who, where, using what.)

## Scenario ①: "…"
| Step | Module | Expected handling |
|---|---|---|
| S1.1 | | |

## Not visible in the conversation
| ID | Module | Expected |
|---|---|---|
| N1 | | |

## Open questions
| ID | Question |
|---|---|
| Q1 | |

## Answer format (same for every system)
```
# <System> research
- Subject: <path>, <branch / commit>
- Date:
## 0. Architecture (10 lines max)
## 1. Step by step
### S1.1 <module>: <one-line title>
- How it works:
- Evidence: file:line or document §
- Coverage: ✓ / ◐ / ○ / —
- Design strengths:
- Can be strengthened:
- Confidence: high / medium / low
## 2. Open questions
## 3. Other notable design
## 4. Not verified
```

## Writing rules
- Facts only; mark inferences "(inferred)" and unverified points "(not verified)".
- Every ◐ / ○ states what is met, what is not, and the evidence.
- Neutral wording; repositories read-only; write only your own file.
