# CodeMind v0.3.0

Follow a project from its first requirement or learn an existing codebase in one Codex conversation.

[中文](../README.md) · [MIT](../LICENSE) · Previous releases [v0.2.0](https://github.com/SamhandsomeLee/CodeMind/releases/tag/v0.2.0) and [v0.1.0](https://github.com/SamhandsomeLee/CodeMind/releases/tag/v0.1.0)

## Start with one sentence

Open the Git worktree you want to learn. If another agent is developing the project, open a separate conversation in **that same worktree**. Say “I want to fully understand this project.” or “我要完整掌握当前项目。” To select the coordinator explicitly, send this one line.

```text
$project-mastery 我要完整掌握当前项目。
```

[Project Mastery](../skills/project-mastery/SKILL.md) checks what's available and chooses a starting point. You can use the same prompt throughout development.

| What CodeMind finds | Where the conversation starts |
| --- | --- |
| Empty Git worktree | Establish a baseline. If the goal is missing, give one observable outcome you want. |
| Requirements or design documents | Pick one acceptance condition and explore the decision it requires. |
| Project skeleton | Trace the intended responsibilities and identify what still needs implementation evidence. |
| Existing implementation | Follow one real input to its outcome, using source and relevant tests where available. |

Path names, extensions and small source samples provide clues. Outside Git, the coordinator can offer a limited read-only start and a text checkpoint without initializing a repository. The agent checks the artifacts before drawing conclusions. A new requirement in an existing project can be studied alongside the current behavior.

For example, a design may say that cancelling a job prevents late results from reaching the UI. While the project is taking shape, explore who should reject those results. Once the handler exists, compare that rule with its actual decision. A missing handler leaves the rule unverified. A reachable path that publishes a cancelled result gives a concrete discrepancy to investigate.

## Keep up as the project changes

The developer can keep working. Return at a convenient milestone and use a short follow-up.

| Ask | What to expect |
| --- | --- |
| “Catch me up” / 同步一下 | One change affecting a decision, with evidence, or a brief note that nothing material changed. |
| “Continue” / 继续 | Resume an open question or follow the next useful decision. A changed premise gets checked first. |
| “Where are my gaps?” / 查漏 | See which topics need attention, what you have demonstrated and one next exercise. |
| “Stop here for today” / 今天到这里 | Save a checkpoint that keeps unfinished work available for the next visit. |

A topic can have working code while you still need practice diagnosing it. The learning gap counts tracked topics with implementation evidence that still lack proof of the target ability. Pending plans, uncertainties and outdated comparisons are tracked separately. CodeMind tracks the two separately. It does not infer a mastery percentage from file counts or completed tasks.

The coordinator selects from three workflows in one conversation. You can also call them directly.

| Skill | Example request |
| --- | --- |
| [`$project-mentor`](../skills/project-mentor/SKILL.md) | Trace one request to the code that decides its outcome. |
| [`$project-observer`](../skills/project-observer/SKILL.md) | Which of my assumptions should I revisit after these edits? |
| [`$project-challenge`](../skills/project-challenge/SKILL.md) | Give me a new failure to diagnose. Wait for my prediction. |

## Install or upgrade

Use a Codex environment with local skills, a shell, Git and Python 3.9+. No third-party Python packages are required. If you already have v0.3.0, avoid installing a second copy.

From the CodeMind checkout, preview changes, then apply them. On Windows, you can substitute `py -3` for `python`. On macOS or Linux, you can use `python3`.

```sh
python tools/install.py
python tools/install.py --apply
```

The default destination is `~/.agents/skills`. For a different location, pass the same `--dest PATH` to both commands. The preview shows `INSTALL`, `UNCHANGED` or `UPGRADE` for each skill.

- **Fresh install** adds all four skills.
- **Unmodified v0.1.0** keeps the original three skills and adds the coordinator.
- **Unmodified v0.2.0** keeps the original three skills and backs up the old coordinator before replacing it. The installer prints the backup path, by default `~/.agents/.codemind-backup-v0.2.0-<unique>/project-mastery`.
- **Conflicting or customized files** stop the upgrade. Compare them with the release and preserve local edits outside the skill search path before retrying.

To uninstall, move the installed CodeMind folders out of the skill search path. Learning records remain separate.

## Local progress and privacy

The four skills share the [v1 state protocol](../skills/project-mastery/references/state.md). Existing records need no migration. CodeMind tracks evidence for explaining, predicting, locating, designing and implementing separately. A design exercise can demonstrate reasoning. Independent implementation requires an observed change by the learner and a test outcome.

Use the same machine, user, worktree path and state directory to resume across conversations. Records are plain text under `~/.codemind/v1/` on the execution host. Set `CODEMIND_HOME` to an absolute directory outside the project to override the parent. Moving a checkout or changing worktrees gives a separate history. Isolate old records before reusing a path for another project.

The scripts make no network calls. File names and short notes may still be sensitive. Model and host settings govern the context you share. Use trusted projects only.

## Limits

- Checks run on request. Background notifications, a persistent sidebar and reliable attribution of other agents’ edits need host integration.
- The first snapshot includes existing local edits. Git snapshots can miss changes undone between checks. The scanner excludes submodules and common generated or sensitive paths. These filters cannot catch every secret. Large worktrees can be expensive to sample.
- CodeMind does not run project tests automatically or independently prove mastery. Review evidence and try unfamiliar cases. Cross-device progress requires separate synchronization.

Try the [15-minute walkthrough in Chinese](trial.md). To test CodeMind itself, run `python -B -m unittest discover -s tests -v` from this checkout. Tests use disposable projects. Please omit personal records, private paths and proprietary code from issue reports.
