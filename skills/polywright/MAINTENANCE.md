# Maintenance: polywright

This unit is evergreen. It follows the Evergreen Protocol that lives in the one installed evergreen plugin, not a copy kept here, so this file does not change when the protocol does. Files: [SKILL.md](SKILL.md) (the working document), [RESEARCH.md](RESEARCH.md), [CHANGELOG.md](CHANGELOG.md), [LEARNINGS.md](LEARNINGS.md), [TESTS.md](TESTS.md) with `evals/evals.json` (skills: the cases that prove it and the runs), `evergreen.json` (state; its `protocol` is the word `plugin`).

## Finding the plugin

In order: the `EVERGREEN_PLUGIN` environment variable; `registry.json` in the evergreen store (`EVERGREEN_HOME`, default `~/.evergreen`) → `plugin_root`; a folder named `evergreen` beside this skill's plugin or under the agent's plugin roots; `python (or python3) <plugin>/scripts/evergreen.py where` prints the resolved paths once found. Then read `<plugin>/protocol/PROTOCOL.md` and use its skills (`evergreen-refresh`, `evergreen-learn`, `evergreen-test`, `evergreen-tune`). The environment profile in the plugin (`profile/ENVIRONMENTS.md`) records where it lives on each machine.

## Step 0: freshness (every use, one read)

Read `evergreen.json`. If `contradiction` is set or today ≥ `next_due`: say so in one line, do the user's task, then refresh in the same session with the plugin's `evergreen-refresh` skill. If `verify_at_use` is true, re-check the due `volatile_claims` first, one search each (a plain string is always due; an object is due once its `checked` date plus `recheck_days`, default the unit's interval, is today or earlier), then set their `checked` to today (`evergreen.py claims <unit> --stamp due`). If `tests.failing` is non-empty, say so in one line and run `evergreen-tune` after the task. If a `SETUP.md` sits beside this file and this environment is not in `setup.envs`, or a step fails for a missing piece, run the plugin's `evergreen.py setup <unit>` (`evergreen-setup`). Below the due date, spend nothing more.

## If the plugin cannot be found

Follow the published protocol by hand: https://github.com/m4bwav/evergreen-protocol/blob/master/protocol/PROTOCOL.md (refresh, learnings, tests, setup and the interval rule). Reinstall the evergreen plugin when you can. The by-hand summary was removed 2026-12-05 to keep the installed size under the 800 KB limit.

## Installed copies

If this file is an installed, read-only copy, edit the path in `evergreen.json.source` instead and tell the user a reinstall (or `save_skill overwrite`) is needed when SKILL.md changed.
