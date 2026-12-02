# Completion Contract

An Agent Skill for deciding when work can honestly be called complete. It separates the requested outcome, the worker's claim, and independently collected evidence. The procedure is platform-neutral; the optional CLI is a local, deterministic check of the evidence bindings.

## Start here

1. Load [SKILL.md](SKILL.md) in an Agent Skills-compatible client according to that client's instructions, or follow it as a standalone checklist. Keep the directory name `completion-contract`.
2. Copy the [contract template](assets/contract.template.json) to a working area. Replace its example objective, scope, targets, and criteria. Have the decision owner retain the approved contract SHA-256 independently of the worker. Follow the [protocol](references/protocol.md) for packaging evidence.
3. Run the verifier on the frozen bundle and independently sourced, frozen evidence. Close only if the bindings pass and the decision owner accepts the actual evidence.

Use it for data and document review, end-to-end checks, and verified handoffs. For a local-only deliverable, omit workflow and recipient gates only when no such outcome was requested; set both corresponding flags to `false`. If a request includes running a workflow or delivery, write explicit checks for it. A check does not grant permission to send, deploy, publish, or otherwise change external state.

## Try it locally

From this directory with Python 3.9 or newer (standard library only):

```sh
python3 -B -m unittest discover -s tests -v
python3 -B scripts/experiment.py
```

The experiment builds temporary synthetic fixtures, runs the real verifier, and prints JSON. It makes no network calls. The [results and limits](references/experiment.md) explain what the comparison demonstrates and what it does not.

- [Protocol and trust boundary](references/protocol.md)
- [Worker handoff and decision report templates](assets/reports.md)
- [Raw design notes and primary sources](references/design-notes.md)
- [MIT license](LICENSE)

**Not an authenticity or authorization system.** A hash binds bytes; it does not authenticate a reviewer, prove semantic correctness, or prove a user can access a remote item. Protect the expected pin and evidence channel separately from the worker, and use a human or domain-specific check where a generic verifier cannot judge the result.
