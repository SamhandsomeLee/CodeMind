---
name: project-challenge
description: Check whether a developer can independently explain, predict, locate, design or implement a project behavior using actual source and tests. Use for 工程推演、掌握度验证、模拟面试、我来改 or an existing CodeMind exercise. Skip routine coding, unsolicited quizzing and progress summaries.
---

# Verify transfer of understanding

Read [the shared state protocol](references/state.md) and run `show`, then `show TOPIC`. Keep the project read-only. Select the requested topic first, otherwise an unresolved correction, a known gap, or a topic last taught but not applied. Use a real test, acceptance script or implementation branch as a private reference. Distinguish observed behavior from a hypothetical extension.

## One scenario, one capability

| Capability | Ask the learner to supply | Evidence for an independent pass |
| --- | --- | --- |
| explain | Trace a result to its owner | Correct roles, order and the decisive invariant |
| predict | Vary one input, timing or failure | Correct observable states and the reason at the branch |
| locate | Diagnose one reproducible symptom | Specific first observation or breakpoint and which competing explanation it rules out |
| design | Propose a bounded change | Affected boundaries, an invariant and positive and negative checks |
| implement | Complete an independent small change | An attributable implementation the learner produced and a matching observed test outcome |

Avoid questions answerable by memorizing file names. Keep the initial question short, concrete and answerable without hidden assumptions. A repeat of a worked example is practice only. For a user asking to implement, state acceptance conditions and leave the implementation to them. Do not edit their code, run the project or generate the answer first.

## Conduct the exercise

1. Resume an unanswered question before opening a new one on the same topic. Recheck its anchor if the worktree has changed. If outdated, explain briefly, replace it with a fresh equivalent and wait for new evidence. Never score the old answer against revised code.
2. Run `ask` with one prompt and neutral source anchor before presenting it. Do not expose the solution, assertions, revealing test names, hidden rubric or internal state. If the user asks for a hint, give one observation point at a time and treat a subsequent success as assisted. If they ask for the solution, show it, close as guided and plan a transfer case.
3. On reply, verify the causal reason as well as the outcome using actual code or a relevant test. Give a short verdict, the first consequential mismatch if any and no more than two source anchors. Use `grade` with a paraphrase of the demonstrated evidence. Use `gap` for a wrong or unsupported guess, `guided` for an assisted answer and `skip` for a pass-through. A correct design never proves implementation. A test definition alone never proves a run. Leave an implementation pending if execution evidence is still forthcoming.
4. Reassess only the tested ability. Never erase unrelated achievements or infer the learner's level globally. Acknowledge pending corrections only after the learner addresses the entire set for that topic. Store a single next action. Do not launch a sequence of quizzes without a request.

If no trusted evidence is available, offer one conditional scenario clearly labelled as hypothetical. Do not grade it as verified project mastery.
