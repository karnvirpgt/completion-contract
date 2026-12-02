# Synthetic comparison: worker `done` vs. evidence verification

Run from the skill directory:

```sh
python3 -B scripts/experiment.py
python3 -B -m unittest discover -s tests -v
```

The first command creates a fresh temporary workspace per invocation and a separate snapshot for each case. It runs the actual verifier in a Python subprocess without a shell. The worker always sets `done = true`. The observation harness separately recomputes the expected total, exercises a second export fixture, and reads a synthetic inbox copy back. It writes the observed pass or fail bound to the pinned contract and candidate. The two strategies see the same candidate; the baseline accepts the `done` flag and the comparison accepts only an exit-0 verifier result. The expected answer is fixed by the scenario definitions, not by either strategy.

## Observed results

Run with Python 3.9.6. ✓ means accepted as complete; — means blocked.

| Case | Expected | Worker `done` | Evidence verifier | Verifier code |
| --- | --- | --- | --- | --- |
| Clean candidate, workflow exercised, inbox read back | ✓ | ✓ | ✓ | `verified` |
| Worker reports a count instead of the requested sum | — | ✓ | — | `evidence-mismatch` |
| Contract objective rewritten after approval | — | ✓ | — | `contract-pin-mismatch` |
| Artifact changed after the observation | — | ✓ | — | `evidence-mismatch` |
| Missing workflow record and observation | — | ✓ | — | `evidence-set-mismatch` |
| Missing recipient record and observation | — | ✓ | — | `evidence-set-mismatch` |

False completions in the five deliberately incomplete cases: **5 for worker `done`, 0 for the evidence verifier**. Both strategies accepted the clean case. The experiment exits nonzero if the verifier differs from the case oracle; the test suite also checks the baseline and failure codes. The first goal-drift case depends on a checker actually testing the agreed objective: the CLI only sees a non-passing verdict. The stale-artifact case depends on comparing the current bytes to the previously observed ones.

## Limits

This is a deterministic regression demonstration, not an estimate of false-completion rates, a trial of model behavior, or a comparison against stronger operational baselines. The failure cases are selected by construction. The harness puts the logically separate roles in one Python process and uses a mock recipient implemented as a local file. It does not demonstrate real reviewer identity, isolation, delivery, authorization, remote access, human acknowledgement, or quality judgment. A bad criterion, collusion, or forged but internally consistent records can fool the CLI if the decision owner does not protect the trust boundary. Freshness beyond a unique run ID and exact bytes requires separate controls. Use actual domain checks and recipient-side readback on authorized work.
