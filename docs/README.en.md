# CodeMind v0.1

A set of three Codex skills to help a human keep up with a changing codebase. Start with one real decision, inspect the implementation and a test, and check whether you can predict a new case. [中文](../README.md) · [MIT](../LICENSE)

| Skill | Example request |
| --- | --- |
| [project-mentor](../skills/project-mentor/SKILL.md) | Map this project and teach me the first decision behind a real acceptance scenario. |
| [project-observer](../skills/project-observer/SKILL.md) | Which of my previous assumptions would change how I debug this now? |
| [project-challenge](../skills/project-challenge/SKILL.md) | Give me one unfamiliar failure to locate. Wait for my prediction before revealing the evidence. |

## Run locally

Use a Codex environment with access to local skills, a shell, Git and Python 3.9 or later. No Python packages are required. Skip installation if the three skills are already present. From the root of this checkout run the preview and then install.

```sh
python tools/install.py
python tools/install.py --apply
```

The default target is `~/.agents/skills`. Use `--dest PATH` to choose another skills directory. Installation skips identical contents and stops on conflicts. Back up and move your own edited folders before upgrading. Remove the three installed folders to uninstall. Learning records are separate.

Open the project you want to study. Run these in turn in the same working tree and execution environment.

```text
$project-observer Take a baseline. Treat pre-existing edits as the starting point.
$project-mentor Teach one behavior through an acceptance example. Save my place.
$project-challenge Resume my open exercise or give me a fresh variant.
$project-observer Compare current changes with my earlier assumptions.
```

## State, privacy and limitations

Each skill carries the same [state protocol](../skills/project-mentor/references/state.md) and helper. Observer adds a read-only Git sampler. Separate evidence is tracked for explaining, predicting, locating, designing and implementing. A new observation can flag a previously verified topic without erasing evidence. Acknowledging an update does not recertify it. Implementation requires an observed change and test evidence, as judged by the human and agent.

Records are plain text under `~/.codemind/v1` on the execution host. Set an absolute `CODEMIND_HOME` outside the project to override the parent. Preferences are opt-in. A normalized absolute checkout path identifies each project. Moving a checkout, another device, or a different worktree gives a separate history. Back up or move records before reusing a path for an unrelated repository. Scripts make no network calls. File names and short notes can still be sensitive. The model and host process the context you provide according to their own settings. Use trusted repositories only.

These skills run on request. They cannot supply by themselves:

- Background scheduling or push notifications. A host scheduler or event listener must wake the observer.
- Reliable attribution or an event stream from the main agent. Endpoint snapshots miss intermediate edits undone between observations. A host event API or authorized execution log is needed.
- An always-on sidebar and inline editor overlays. They require an editor or desktop integration.
- Cross-device identity, synchronization and merging. These need explicit project identity and user-controlled storage.
- Proof of independent mastery or a speed guarantee. Independent execution, transfer tasks and measured overhead need evaluation outside the skill.

The scanner skips common sensitive and generated paths and does not traverse submodules. These filters do not identify every sensitive file. The prior dirty contents are not retained. Snapshots can consume noticeable resources on large working trees.

Run `python -B -m unittest discover -s tests -v` from this repository. Tests use disposable projects. Keep all three copies of the shared runtime and protocol identical. Please omit personal records, private paths and proprietary code from issue reports.
