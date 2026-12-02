# Raw design notes

Initial problem statement: tasks get marked done when the worker has produced something, not necessarily the requested result. The problem recurs after delegation, long runs, and handoffs. Anthropic's long-running coding-agent harness describes premature completion, retaining a structured feature list across sessions, and adding end-to-end checks because lower-level checks missed broken user flows.[1] Its agent-evaluation guide distinguishes the final observed state from the agent transcript and discusses the tradeoffs among code, model, and human graders.[3]

- **Working hypothesis:** preserve the user's objective separately from the worker's status, and require observations about the actual output. Preserve a reason for every pass. Do not collapse drafted, tested, sent, available, and acknowledged into one state.
- **Discarded: worker self-certification.** Useful as progress metadata, not as the closing decision. “Worker B” is not independent if it can only repeat Worker A's report, or if A can write B's evidence.
- **Discarded: checksum alone.** A digest answers “these bytes?” not “who observed what?” The SLSA build verification guidance separately checks subject digest, provenance signatures, trust roots, and expectations.[4] This protocol borrows that separation, but uses a trusted out-of-band pin and evidence custody, not signed attestations; it is not SLSA verification.
- **Discarded: generic command runner or AI judge at closure.** Do not let evidence select runnable commands or interpret its own rubric. Use domain-appropriate observation upstream, then apply a strict deterministic binding check. The decision owner still reviews observation provenance and adequacy.
- **Default: exact required gates; no averaging.** Any missing blocking requirement means “not verified.” Always require objective evidence. Add workflow and recipient checks when operation or delivery is promised, not for “draft only.” Authorization to act remains outside the contract mechanism. Prefer a few outcome-oriented gates that would catch the most important failure modes.
- **Small schema, intentionally conservative.** Bind every gate to all named artifact bytes, to the exact approved contract bytes, and to a run ID. This makes unrelated edits invalidate earlier observations; the simplicity is intentional in v1. Scope changes require approval, a new pin and run ID, and new observations. Simple text observations keep the CLI independent of domain tools.
- **Expected failure modes:** a weak contract is valid but wrong; a plausible observation may be false; a recipient target may no longer expose the item; a worker can spoof the mechanism if they control the trust roots. An uncheckable promise is a blocker, not a pass. Consider signed observations or independent capture if the threat model demands it; v1 does not implement these.
- **Packaging:** Agent Skills defines frontmatter naming and recommends short instructions with progressively loaded scripts, references, and assets.[2] No agent-host-specific actions are required. The checklist works without the script; the script can test local bindings without loading the skill.

The [synthetic comparison](experiment.md) checks the proposed mechanism against selected failure fixtures. It does not test broad effectiveness or authenticate any evidence producer.

Sources:
[1] https://www.anthropic.com/research/effective-harnesses-for-long-running-agents — Anthropic — Effective harnesses for long-running agents
[2] https://agentskills.io/specification — Agent Skills — Specification
[3] https://www.anthropic.com/research/demystifying-evals-for-ai-agents — Anthropic — Demystifying evals for AI agents
[4] https://slsa.dev/spec/v1.2/verifying-artifacts — SLSA v1.2 — Build: Verifying artifacts
