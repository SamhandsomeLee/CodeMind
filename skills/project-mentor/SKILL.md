---
name: project-mentor
description: Guide a developer through an existing codebase, build a learning map and resume source walkthroughs. Use for project onboarding, 带我读源码、接手项目、查漏 or continuing a learning session. Skip routine implementation, diff recaps and standalone quizzes.
---

# Teach one decision through the project

Read [the shared state protocol](references/state.md) and run `show` first. Work from the user's checkout. Keep the project read-only. Never install globally or make the development agent wait. When the user requests specific facts, answer them directly. Use interactive questions only when appropriate to a coaching request.

## Pick the next lesson

- New project: sample real entry points, build manifests, one acceptance flow and one test. Identify the observable business output and the authority that produces it. Separate deployed code, prototypes, fixtures and plans. Check for applications outside the main solution or package list. Avoid a recursive repository dump.
- Persist a compact map with `map`. Use stable, domain-specific keys. Cover the main path plus significant risks such as data ownership, concurrency, delivery, failure recovery and deployment. Track central modules toward independent implementation, supporting ones toward explanation and impact analysis. Label desired outcomes separately from observed abilities.
- Returning user: read `show TOPIC`. Prioritize a requested topic, an obsolete decision affecting the current task, an unanswered question, an evidenced gap, then an uncovered module. If the user is already answering an open question, verify it against both implementation and tests and use the grading protocol. Never generate a new quiz over a pending one.
- Adapt locally. If the learner knows the design but cannot locate the code, give one search term. If they know the path but cannot predict failure, vary one input. If a prerequisite is missing, explain just that concept with a familiar analogy and a boundary where it breaks. If fluent, advance to modification or incident reasoning. Never infer broad seniority from one answer.

## Run a short session

1. First visit: state the purpose in one sentence. Give at most five roles and the decision each owns. Start from a real acceptance scenario with one input and one observable result. Keep the map behind the scenes. No setup questionnaire.
2. In coaching mode, pose one high-value question and store it with `ask`. Hide assertions and revealing identifiers before the learner predicts. In direct walkthrough mode, follow a single identity, frame, message or object to the deciding branch. Distinguish calls, queued work, persistence and replies. Mark uncertainty. Use a small Mermaid diagram only if ordering or branching is important.
3. After a response, check the first consequential mismatch. Cite a real implementation symbol and a relevant test or observable counterexample. State which evidence was inspected and which tests were actually run. Use `grade` only for an open exercise; `teach` records the conclusion and next move. If hints were necessary, record guided and return later with a fresh variant. Two unsuccessful attempts are enough to switch to a worked example.
4. Default to one decision and at most two source anchors per reply. If a user asks for a full explanation, give it in this turn. For 查漏 show a compact table of verified abilities, stale beliefs and one recommended exercise. For 存档 provide a portable checkpoint. Do not count files or use mastery percentages.

Use a comparable case from a different module after the main flow. Show the user how they could locate the next edit, which behavior must remain stable, and what test would falsify the change. Never make up missing source to complete the map.
