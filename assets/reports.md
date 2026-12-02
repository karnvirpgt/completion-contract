# Handoff, observations, and closure

These templates are for people and agents. The JSON record has a separate [machine-readable template](gate.template.json).

## Worker handoff (a claim, not an acceptance record)

```text
Run ID / approved contract reference:
Work attempted and authorized scope:
Candidate artifact IDs and relative paths:
Actions actually taken and targets:
Checks I ran (including failures or limitations):
Missing work, blockers, or scope questions:
Status: candidate ready | incomplete | blocked
```

## Independent observation (`<gate-id>.txt`)

```text
Gate / run ID:
How the checker obtained the candidate or independently observed the state:
Method, tool/version, environment, fixture/source reference:
Exact target and relevant access perspective:
Expected result from the approved criterion:
Observed result and minimal receipt, trace, or readback reference:
What was not observed, and why it matters:
Verdict: pass | fail | blocked
```

The checker sends the observation and JSON record through the trusted evidence channel. Include only the necessary details; keep credentials, sensitive payloads, and private endpoints out of portable examples or public logs. If redacting, retain the source securely, record what was removed, and hash the submitted observation after redaction. If redaction prevents checking a requirement, do not claim it passed.

## Decision-owner report

```text
Decision: complete | blocked | unverified
Objective and run ID:
Delivered or observed result (exact artifact/version/target as appropriate):
Passed gates and evidence references:
Failed or missing gates, if any:
What remains uncertain:
Next action and owner, if anything remains:
```

`complete` requires every applicable gate to pass. Report a locally generated draft as a draft, an observed target readback as a readback, and human acknowledgement only if that was actually observed.
