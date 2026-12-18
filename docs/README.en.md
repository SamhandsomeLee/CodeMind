# CodeMind v0.2.0

Learn a changing codebase in one Codex conversation. [中文](../README.md) · [MIT](../LICENSE) · [Original v0.1.0 release](https://github.com/SamhandsomeLee/CodeMind/releases/tag/v0.1.0)

Open the project you want to study and say **“I want to fully understand this project.”** Automatic skill selection can vary. If Codex misses the request, use one explicit prompt.

```text
$project-mastery I want to fully understand this project.
```

[Project Mastery](../skills/project-mastery/SKILL.md) coordinates three roles on demand in the same conversation. In a fresh worktree it takes a baseline, maps the project and starts with one real decision. Answer in your own words. On a later visit, ask to resume. CodeMind checks for changes that could affect what you learned and can pick up an unanswered question.

You can still call each role directly.

| Skill | Example request |
| --- | --- |
| [`$project-mentor`](../skills/project-mentor/SKILL.md) | Trace one request to the code that decides its outcome. |
| [`$project-observer`](../skills/project-observer/SKILL.md) | Which of my assumptions should I revisit after these edits? |
| [`$project-challenge`](../skills/project-challenge/SKILL.md) | Give me a new failure to diagnose. Wait for my prediction. |

## Install or upgrade

Use a Codex environment with local skills, a shell, Git and Python 3.9+. No third-party Python packages are required. If all four skills are already available, skip installation. Avoid installing the same skills in multiple locations.

From the CodeMind checkout, preview the changes and apply them.

```sh
python tools/install.py
python tools/install.py --apply
```

The installer defaults to `~/.agents/skills`. Use `--dest PATH` for another directory. When upgrading an unmodified v0.1.0 installation in that directory, it skips the three identical skills and adds only the coordinator. Conflicts stop installation before any writes. Back up customizations before moving conflicting folders. To uninstall, remove the installed skill folders. Learning records remain separate.

## Local progress and privacy

The four skills share the [v1 state protocol](../skills/project-mentor/references/state.md). Existing records need no migration. CodeMind tracks evidence for explaining, predicting, locating, designing and implementing separately. Changes can flag earlier conclusions for review without erasing the evidence. Recording an independent implementation requires an observed change and a test outcome.

Use the same machine, user, worktree path and state directory to resume across conversations. Records are plain text under `~/.codemind/v1/` on the execution host. Set `CODEMIND_HOME` to an absolute directory outside the project to override the parent. Moving a checkout or changing worktrees gives a separate history. Isolate old records before reusing a path for another project.

The scripts make no network calls. File names and short notes may still be sensitive. Model and host settings govern the context you share. Use trusted projects only.

## Limits

- Checks run on request. Background notifications, a persistent sidebar and reliable attribution of other agents’ edits need host integration.
- Git snapshots can miss changes undone between checks. The scanner excludes submodules and common generated or sensitive paths. These filters cannot catch every secret. Large worktrees can be expensive to sample.
- CodeMind does not run project tests automatically or independently prove mastery. Review evidence and try unfamiliar cases. Cross-device progress requires separate synchronization.

To test CodeMind itself, run `python -B -m unittest discover -s tests -v` from this checkout. Tests use disposable projects. Please omit personal records, private paths and proprietary code from issue reports.
