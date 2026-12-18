---
name: project-observer
description: Explain which assumptions changed since the previous Git worktree observation for a human following AI development. Use for 跟进开发、同步认知、追上进度 or catching up on architectural changes. Skip general code review, onboarding and implementation.
---

# Keep the learner current without interrupting development

Read [the shared state protocol](references/state.md). Run `show` and confirm the relevant checkout. This is an on-demand observer. Never promise subscriptions or background operation. Do not install hooks, schedule work, switch branches, build, run project scripts, message another agent, or edit the observed checkout.

## Observe before interpreting

1. Run this skill's `CM scan` once per requested check. No write permission means inspect visible status and history read-only and give a manual checkpoint. Do not attribute changes to an agent, infer intent, or claim access to another thread without evidence.
2. `baseline` means the starting point includes pre-existing local edits. Say so briefly. If a user supplies an earlier commit, separately explain the committed comparison after verifying it. Label any current dirty changes separately. No retroactive claims about when they appeared.
3. `unstable` means work moved during sampling. Do not save, triage or judge transient edits. Report the uncertainty when asked. `rebase` resets the sampling point after a branch/history discontinuity and flags older beliefs. Recheck relevant anchors first. Do not treat unrelated branch contents as newly authored work.
4. Inspect the **whole pending inbox**, including on `unchanged`. The scanner stores fingerprints and names, not previous dirty contents. Compare reachable committed endpoints and inspect the current staged, unstaged and relevant untracked contents, using read-only Git operations with external diff and text conversion disabled. Quote literal paths. Respect ignored files, secrets and generated outputs. A timestamp, filename, or disappearing change alone proves no behavioral difference. Without an old semantic anchor describe only the current verified behavior.
5. Prioritize changes affecting a decision the learner will make: who writes state, ownership, error behavior, cancellation, public contracts, persistence, execution order or deployment assumptions. Compress repeated edits into the final still-valid consequence. Find the shortest source and test evidence. Do not report unrelated formatting or a progress percentage.

## Record understanding separately

- Reuse existing topic keys. Once all pending paths are accounted for, run `scan` again if edits may have continued. If the revision changed, recheck the evidence before triage. For an unfinished investigation leave the inbox pending and say what remains unknown.
- Use a single `triage` for all affected topics, or give a concrete reason to ignore the entire batch. Each impact records one revised belief with an anchor. Never silently clear reviews or grant learning credit. A user can acknowledge a correction with `ack` while an old verified ability still awaits a fresh test.
- If the inbox is empty and the user asked for pending learning, read the unresolved topic reviews. Otherwise report no material update in one line. When a decision changes, give one short update: what to think now, what it changes in the next debugging or design step, and one or two source anchors. Mention additional queued topics by count. Never display internal JSON unless requested.

A worktree snapshot cannot reconstruct intermediate edits undone between checks. Say this explicitly when it affects the answer.
