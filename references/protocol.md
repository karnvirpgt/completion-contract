# Completion Contract v1 protocol

## Roles and trust boundary

| Role | Responsible for | Not enough on its own |
| --- | --- | --- |
| Decision owner | Approves objective, scope, gates and targets; retains the exact contract digest; closes or blocks | A pin that came only from the worker |
| Worker | Produces candidate artifacts and reports what actually happened | `done`, worker logs, screenshots or links without independent review |
| Independent checker | Performs the named check on the frozen candidate or approved target; submits observations from a channel the worker cannot write | A different label in JSON, a second prompt, or verbal agreement without observed results |
| Local verifier | Validates pinned policy and integrity of the supplied evidence bindings | True semantic judgments, checker authentication, authorization, or external state verification |

A small team can combine decision owner and checker, provided the checker did not produce the candidate and independently performs the check. For higher-stakes work, separate permissions and identities and preserve primary evidence or authentic provider receipts in approved storage. The person or service assembling the evidence copy must take it directly from the assigned checkers, not through the worker. The CLI cannot enforce that separation. A matching identity string, valid digest, or nonempty observation does not prove origin or truth. If the worker can replace the pin, verifier, inputs or evidence, a CLI pass is not independent. If no trustworthy reviewer or receipt is available, the requirement stays unverified.

## Layout and sequence

```text
contract.json
bundle/
  summary.txt
evidence/
  outcome.json
  outcome.txt
  export.json
  export.txt
  readback.json
  readback.txt
```

1. Copy and fill [the contract template](../assets/contract.template.json). Review the gates against the user's actual intent. A schema-valid contract can still omit requirements or name the wrong target. For mutable inputs, have the checker record the tested version or digest; pin an input reference in the criterion when its identity is part of acceptance.
2. Approve the exact UTF-8 bytes before execution. For example, use `python3 -c "import hashlib,pathlib; print(hashlib.sha256(pathlib.Path('contract.json').read_bytes()).hexdigest())"`. Keep that digest somewhere trusted outside worker control and pass it as `APPROVED_CONTRACT_SHA256`. Formatting changes change the pin. Do not derive the expected pin from the delivered candidate. Use a never-reused run ID; the CLI does not maintain a global replay registry.
3. Put the final files in a fresh local bundle and stop writes. Checkers independently perform their checks and record the results using [the observation template](../assets/reports.md), one UTF-8 text file per gate. Include a trusted reference and enough detail to reconstruct the finding; don't copy secrets. If the material being reviewed is remote-only, put a portable, sanitized snapshot or manifest of the exact remote object/version in the bundle and require an outcome or recipient observation that matches it to the actual state. Do not confuse the manifest itself with proof of that state.
4. For each gate, copy [the gate template](../assets/gate.template.json) as `<gate-id>.json` in the checker-controlled evidence directory. Replace all placeholders. Hash the observation and each artifact's raw bytes (same Python recipe as step 2, with the corresponding path). Use the exact artifact ID-to-hash mapping for **all** artifacts in **every** record; this intentionally invalidates earlier evidence if any artifact changes. A record of a failed or blocked check is useful for reporting but cannot satisfy the gate.
5. Run:

   ```sh
   python3 scripts/verify.py --contract contract.json \
     --contract-sha256 "$APPROVED_CONTRACT_SHA256" --bundle bundle --evidence evidence
   ```

6. Inspect the result **and** the original observations. Report completion only when all gates have passed and provenance and substantive adequacy are confirmed. If remote state can change, specify when it was observed and recheck if freshness is required. If deliverables change after verification, stage and verify again; only release the pinned artifact bytes.

## Exact fields

Contract: `version`, `run_id`, `objective`, `scope`, `workers`, `artifacts`, `required_contexts`, `gates`. `version` is JSON integer `1`. Require a nonempty worker array and at least one artifact and one gate, with at most 32 of each. `artifacts` maps logical IDs to relative portable paths. IDs use lowercase ASCII letters, digits, and hyphens (1–64 characters; start with a letter or digit). Paths use `/` separators, ASCII letters/digits/underscore/dot/hyphen, start each segment with a letter or digit, are at most 240 characters overall and 64 per segment, avoid Windows device names and trailing dots, and are unique ignoring case. Objective and scope are nonblank strings up to 4,096 characters.

Each gate has exactly `kind`, `verifier`, `target`, `criterion`. `verifier` is an ID outside the worker list. `target` and `criterion` are nonblank strings up to 4,096 characters. Use an exact target identifier, not instructions in the target field. `kind` is `outcome`, `workflow`, `recipient`, or `review`. Require at least one `outcome`. `required_contexts` has exactly `workflow` and `recipient`, each a JSON boolean; a true flag requires at least one gate of that kind, a false flag permits none. Gate IDs identify filenames; use portable IDs that aren't reserved device names. There are no optional gates within an approved contract and no implicit passes.

Each evidence JSON object has exactly `version`, `contract_sha256`, `run_id`, `gate_id`, `verifier`, `target`, `verdict`, `subjects`, `observation_sha256`. It must match the approved pin, run, exact gate ID, approved verifier and target, current complete artifact digest map and observation digest. Each digest is 64 lowercase hexadecimal characters. The only accepted verdict is `pass`. Unknown or duplicate JSON keys, including in nested objects, block acceptance. The evidence directory contains exactly two files per required gate and no other entries. Unlisted bundle files are outside the verdict; exclude extras from anything you ship. Use a fresh staging tree with trusted parents, plain folders and ordinary single-link files. Symlinks and special files at or below either input root are not supported for inputs read by the verifier. Do not run against live directories workers can alter; filesystem race resistance is out of scope. Limits: 128 KiB per JSON input, 1 MiB per observation and 64 MiB per artifact.

## Results and limits

| Exit | Output | Meaning |
| --- | --- | --- |
| `0` | JSON with `status: verified`, exact contract digest, run ID, artifact digests and gate IDs | All local binding checks passed; independent evidence still needs a trust and semantic check. |
| `1` | JSON with `status: blocked`, a `code` and, where useful, safe identifiers or fields | Invalid pin/layout/contract/artifact/evidence, or missing, extra, failed or mismatched evidence. Reports the first failure; correct it and run again. |
| `2` | CLI usage error on stderr | Invalid invocation; nothing verified. |

Require **both** exit `0` and JSON `status: verified`. All other cases, including an interrupted verifier, block closure. The verifier performs no shell execution, test commands from the contract, network calls, messaging, deployment, or external readback. It cannot interpret whether an observation actually measures the criterion, whether a reviewer is independent, whether another entity can access an object, or whether a prior readback is still fresh. Preserve scope and authorizations independently of these checks.
