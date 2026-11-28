# Test runs before 2026-11-01

Moved out of the installed skills on 2026-11-28 to keep the install under its size budget. Newest first per skill.

## polywright

### T-20261022-1 · 2026-10-22 · tests/run_evals.py, action cases three runs each with the checkout loaded, one baseline each without polywright · Windows 11 dev machine, Blender 5.2.1
- action-scatter (new) 3/3: every run called `pw.py crowd ... --scatter` and read the sheet. Baseline 1/1 too: the throwaway copy holds the repository, and the baseline found `--scatter` in cli.md. Does not discriminate (the known caveat of this harness).
- polywright-finish action-topology (new) 2/3: r2 and r3 ran `inspect --topology` and `convert --fix-winding`; r1 loaded no skill and fixed the 12-triangle fixture by hand, correctly (finish L-002). Baseline 0/1.
- Unit suite: test_pw 56 (7 new), test_recipes 20 (9 new); every new check mutation-tested (12 mutations, all caught).
- Cost $3.73 with the skill, $1.25 baselines.
- led to: C-20261022-4, polywright-finish L-002

### T-20261017-2 · 2026-10-17 · tests/run_evals.py, action and outcome cases three runs each, installed 0.2.1 loaded from the checkout; outcome baselines without polywright · Windows 11 dev machine, Blender 5.2.1 · 9/9
- action-crowd 3/3 by hand (every run called `pw.py crowd --preview` and read sheet.png); action-1 3/3, outcome-1 3/3 (trace and answer evidence).
- Baseline without the skill: outcome-1 2/3. The outcome cases do not discriminate: the model answers them from general knowledge. Sharper outcome cases (polywright-specific facts or commands) are owed.
- Whole suite: 42/42 graded plus crowd 3/3 by hand ($16.16); baselines 20/21 ($5.26).
- led to: none (HANDOFF owed: sharper outcome cases)

### T-20261017-1 · 2026-10-17 · tests/run_evals.py: headless claude -p, three runs per case, fresh session in a throwaway copy, this checkout through --plugin-dir, installed polywright off · Windows 11 dev machine, Claude Code 2.1.281 · 15/15
- Trigger and decoy cases only; action and outcome cases and baselines without the skill are still owed. Whole suite: 80/87 first pass ($29), the four weak cases 24/24 after the fixes.
- led to: none

### T-20261011-2 · 2026-10-11 · headless claude -p, one run per case, fresh session, plugin installed from a local marketplace 0.1.1 · Windows 11 dev machine · 3/4
- trigger-1 · trigger · routed to polywright-capture (a real fountain in a real park: capture owns it); acceptable family routing
- First pass the same day (descriptions of 0.1.0) passed 17/28 over all seven skills; the descriptions were made explicit about when to fire (C-20261011-2). A harness bug (subprocess could not start claude.cmd) made an earlier run report 0 invocations; not counted.
- led to: C-20261011-2

### T-20261011-1 · 2026-10-11 · not yet run · skill · 0/0
- Suite written (two triggers, two decoys, one action case with trace evidence, one outcome case); no agent run recorded yet. The scripts it relies on are covered by tests/test_pw.py and tests/test_recipes.py (all passing on Windows 11 with Blender 5.2.1).
- led to: none

## polywright-blender

### T-20261022-1 · 2026-10-22 · tests/test_recipes.py · Windows 11, Blender 5.2.1 · 20/20
- Nine new recipes in bpy-recipes-scenes.md and bpy-recipes-physics.md pass; mutations of three (reversed depth range, unlinked scatter gap, applying location with scale) each fail their recipe.
- led to: C-20261022-1, L-007

### T-20261017-2 · 2026-10-17 · tests/run_evals.py, action and outcome cases three runs each, installed 0.2.1 loaded from the checkout; outcome baselines without polywright · Windows 11 dev machine, Blender 5.2.1 · 6/6
- action-1 3/3, outcome-1 3/3 (trace and answer evidence).
- Baseline without the skill: outcome-1 3/3. The outcome cases do not discriminate: the model answers them from general knowledge. Sharper outcome cases (polywright-specific facts or commands) are owed.
- Whole suite: 42/42 graded plus crowd 3/3 by hand ($16.16); baselines 20/21 ($5.26).
- led to: none (HANDOFF owed: sharper outcome cases)

### T-20261017-1 · 2026-10-17 · tests/run_evals.py: headless claude -p, three runs per case, fresh session in a throwaway copy, this checkout through --plugin-dir, installed polywright off · Windows 11 dev machine, Claude Code 2.1.281 · 10/12
- trigger-1 · trigger · undertrigger: 2 of 3 runs answered the removed-importer AttributeError correctly from memory
- after C-20261017-1: trigger-1 3/3, decoy-2 3/3
- Trigger and decoy cases only; action and outcome cases and baselines without the skill are still owed. Whole suite: 80/87 first pass ($29), the four weak cases 24/24 after the fixes.
- led to: C-20261017-1

### T-20261011-2 · 2026-10-11 · headless claude -p, one run per case, fresh session, plugin installed from a local marketplace 0.1.1 · Windows 11 dev machine · 2/4
- trigger-1 · trigger · undertrigger: the model fixed the bpy import error from its own knowledge
- trigger-2 · trigger · undertrigger: the model wrote a batch-export script without loading the skill
- First pass the same day (descriptions of 0.1.0) passed 17/28 over all seven skills; the descriptions were made explicit about when to fire (C-20261011-2). A harness bug (subprocess could not start claude.cmd) made an earlier run report 0 invocations; not counted.
- led to: C-20261011-2

### T-20261011-1 · 2026-10-11 · not yet run · skill · 0/0
- Suite written (two triggers, two decoys, one action case with trace evidence, one outcome case); no agent run recorded yet. The scripts it relies on are covered by tests/test_pw.py and tests/test_recipes.py (all passing on Windows 11 with Blender 5.2.1).
- led to: none

## polywright-capture

### T-20261017-2 · 2026-10-17 · tests/run_evals.py, action and outcome cases three runs each, installed 0.2.1 loaded from the checkout; outcome baselines without polywright · Windows 11 dev machine, Blender 5.2.1 · 6/6
- action-1 3/3, outcome-1 3/3 (trace and answer evidence).
- Baseline without the skill: outcome-1 3/3. The outcome cases do not discriminate: the model answers them from general knowledge. Sharper outcome cases (polywright-specific facts or commands) are owed.
- Whole suite: 42/42 graded plus crowd 3/3 by hand ($16.16); baselines 20/21 ($5.26).
- led to: none (HANDOFF owed: sharper outcome cases)

### T-20261017-1 · 2026-10-17 · tests/run_evals.py: headless claude -p, three runs per case, fresh session in a throwaway copy, this checkout through --plugin-dir, installed polywright off · Windows 11 dev machine, Claude Code 2.1.281 · 12/12
- Trigger and decoy cases only; action and outcome cases and baselines without the skill are still owed. Whole suite: 80/87 first pass ($29), the four weak cases 24/24 after the fixes.
- led to: none

### T-20261011-3 · 2026-10-11 · headless claude -p in a throwaway clone, action-1 once · Windows 11 dev machine, Blender 5.2.1 · 0/1
- action-1 · action · no-op of the skill · pw.py place ran correctly but the prompt spelled out the command, so the skill was not loaded; prompt rewritten to a natural request
- led to: case prompt rewritten (C-20261011-2)

### T-20261011-2 · 2026-10-11 · headless claude -p, one run per case, fresh session, plugin installed from a local marketplace 0.1.1 · Windows 11 dev machine · 4/4
- all trigger and decoy cases passed
- First pass the same day (descriptions of 0.1.0) passed 17/28 over all seven skills; the descriptions were made explicit about when to fire (C-20261011-2). A harness bug (subprocess could not start claude.cmd) made an earlier run report 0 invocations; not counted.
- led to: C-20261011-2

### T-20261011-1 · 2026-10-11 · not yet run · skill · 0/0
- Suite written (two triggers, two decoys, one action case with trace evidence, one outcome case); no agent run recorded yet. The scripts it relies on are covered by tests/test_pw.py and tests/test_recipes.py (all passing on Windows 11 with Blender 5.2.1).
- led to: none

## polywright-finish

### T-20261022-1 · 2026-10-22 · tests/run_evals.py · Windows 11 dev machine · 2/3
- action-topology · edge case · r1 loaded no skill and fixed the fixture by hand (correct file, no `pw.py` call); r2, r3 pass. Baseline 0/1. Details in the hub's TESTS.md T-20261022-1.
- led to: L-002

### T-20261017-2 · 2026-10-17 · tests/run_evals.py, action and outcome cases three runs each, installed 0.2.1 loaded from the checkout; outcome baselines without polywright · Windows 11 dev machine, Blender 5.2.1 · 6/6
- action-1 3/3, outcome-1 3/3 (trace and answer evidence).
- Baseline without the skill: outcome-1 3/3. The outcome cases do not discriminate: the model answers them from general knowledge. Sharper outcome cases (polywright-specific facts or commands) are owed.
- Whole suite: 42/42 graded plus crowd 3/3 by hand ($16.16); baselines 20/21 ($5.26).
- led to: none (HANDOFF owed: sharper outcome cases)

### T-20261017-1 · 2026-10-17 · tests/run_evals.py: headless claude -p, three runs per case, fresh session in a throwaway copy, this checkout through --plugin-dir, installed polywright off · Windows 11 dev machine, Claude Code 2.1.281 · 11/12
- trigger-1 · trigger · sibling took it: 1 of 3 runs loaded the hub (which routes here) for 'make this 400k model work in Roblox'
- rerun unchanged: trigger-1 3/3
- Trigger and decoy cases only; action and outcome cases and baselines without the skill are still owed. Whole suite: 80/87 first pass ($29), the four weak cases 24/24 after the fixes.
- led to: none (the hub routing to finish is acceptable; watch it)

### T-20261011-2 · 2026-10-11 · headless claude -p, one run per case, fresh session, plugin installed from a local marketplace 0.1.1 · Windows 11 dev machine · 3/4
- trigger-1 · trigger · the hub fired instead and owns the hand-off to finish; acceptable family routing
- First pass the same day (descriptions of 0.1.0) passed 17/28 over all seven skills; the descriptions were made explicit about when to fire (C-20261011-2). A harness bug (subprocess could not start claude.cmd) made an earlier run report 0 invocations; not counted.
- led to: C-20261011-2

### T-20261011-1 · 2026-10-11 · not yet run · skill · 0/0
- Suite written (two triggers, two decoys, one action case with trace evidence, one outcome case); no agent run recorded yet. The scripts it relies on are covered by tests/test_pw.py and tests/test_recipes.py (all passing on Windows 11 with Blender 5.2.1).
- led to: none

## polywright-generate

### T-20261017-2 · 2026-10-17 · tests/run_evals.py, action and outcome cases three runs each, installed 0.2.1 loaded from the checkout; outcome baselines without polywright · Windows 11 dev machine, Blender 5.2.1 · 6/6
- action-1 3/3, outcome-1 3/3 (trace and answer evidence).
- Baseline without the skill: outcome-1 3/3. The outcome cases do not discriminate: the model answers them from general knowledge. Sharper outcome cases (polywright-specific facts or commands) are owed.
- Whole suite: 42/42 graded plus crowd 3/3 by hand ($16.16); baselines 20/21 ($5.26).
- led to: none (HANDOFF owed: sharper outcome cases)

### T-20261017-1 · 2026-10-17 · tests/run_evals.py: headless claude -p, three runs per case, fresh session in a throwaway copy, this checkout through --plugin-dir, installed polywright off · Windows 11 dev machine, Claude Code 2.1.281 · 9/12
- trigger-1 · trigger · case defect: 'from this drawing' named no file; every run searched for it and ran out of turns
- after the case named tests/fixtures/dragon.png and trigger turns went from 4 to 6: trigger-1 3/3, decoy-2 3/3
- Trigger and decoy cases only; action and outcome cases and baselines without the skill are still owed. Whole suite: 80/87 first pass ($29), the four weak cases 24/24 after the fixes.
- led to: C-20261017-1

### T-20261011-2 · 2026-10-11 · headless claude -p, one run per case, fresh session, plugin installed from a local marketplace 0.1.1 · Windows 11 dev machine · 3/4
- trigger-1 · trigger · undertrigger: no drawing was attached, the model asked for it instead
- First pass the same day (descriptions of 0.1.0) passed 17/28 over all seven skills; the descriptions were made explicit about when to fire (C-20261011-2). A harness bug (subprocess could not start claude.cmd) made an earlier run report 0 invocations; not counted.
- led to: C-20261011-2

### T-20261011-1 · 2026-10-11 · not yet run · skill · 0/0
- Suite written (two triggers, two decoys, one action case with trace evidence, one outcome case); no agent run recorded yet. The scripts it relies on are covered by tests/test_pw.py and tests/test_recipes.py (all passing on Windows 11 with Blender 5.2.1).
- led to: none

## polywright-print

### T-20261017-2 · 2026-10-17 · tests/run_evals.py, action and outcome cases three runs each, installed 0.2.1 loaded from the checkout; outcome baselines without polywright · Windows 11 dev machine, Blender 5.2.1 · 6/6
- action-1 3/3, outcome-1 3/3 (trace and answer evidence).
- Baseline without the skill: outcome-1 3/3. The outcome cases do not discriminate: the model answers them from general knowledge. Sharper outcome cases (polywright-specific facts or commands) are owed.
- Whole suite: 42/42 graded plus crowd 3/3 by hand ($16.16); baselines 20/21 ($5.26).
- led to: none (HANDOFF owed: sharper outcome cases)

### T-20261017-1 · 2026-10-17 · tests/run_evals.py: headless claude -p, three runs per case, fresh session in a throwaway copy, this checkout through --plugin-dir, installed polywright off · Windows 11 dev machine, Claude Code 2.1.281 · 12/12
- Trigger and decoy cases only; action and outcome cases and baselines without the skill are still owed. Whole suite: 80/87 first pass ($29), the four weak cases 24/24 after the fixes.
- led to: none

### T-20261011-3 · 2026-10-11 · headless claude -p in a throwaway clone, action-1 once · Windows 11 dev machine, Blender 5.2.1 · 1/1
- action-1 pass: polywright-print invoked; Bash ran pw.py printable on tests/fixtures/two.glb at 40 mm, then pw.py check --target print-fdm (watertight, one part)
- led to: L-002, C-20261011-3 (planar dissolve in printable)

### T-20261011-2 · 2026-10-11 · headless claude -p, one run per case, fresh session, plugin installed from a local marketplace 0.1.1 · Windows 11 dev machine · 4/4
- all trigger and decoy cases passed
- First pass the same day (descriptions of 0.1.0) passed 17/28 over all seven skills; the descriptions were made explicit about when to fire (C-20261011-2). A harness bug (subprocess could not start claude.cmd) made an earlier run report 0 invocations; not counted.
- led to: C-20261011-2, L-002

### T-20261011-1 · 2026-10-11 · not yet run · skill · 0/0
- Suite written (two triggers, two decoys, one action case with trace evidence, one outcome case); no agent run recorded yet. The scripts it relies on are covered by tests/test_pw.py and tests/test_recipes.py (all passing on Windows 11 with Blender 5.2.1).
- led to: none

## polywright-references

### T-20261017-2 · 2026-10-17 · tests/run_evals.py, action and outcome cases three runs each, installed 0.2.1 loaded from the checkout; outcome baselines without polywright · Windows 11 dev machine, Blender 5.2.1 · 6/6
- action-1 3/3, outcome-1 3/3 (trace and answer evidence).
- Baseline without the skill: outcome-1 3/3. The outcome cases do not discriminate: the model answers them from general knowledge. Sharper outcome cases (polywright-specific facts or commands) are owed.
- Whole suite: 42/42 graded plus crowd 3/3 by hand ($16.16); baselines 20/21 ($5.26).
- led to: none (HANDOFF owed: sharper outcome cases)

### T-20261017-1 · 2026-10-17 · tests/run_evals.py: headless claude -p, three runs per case, fresh session in a throwaway copy, this checkout through --plugin-dir, installed polywright off · Windows 11 dev machine, Claude Code 2.1.281 · 11/12
- decoy-2 · trigger · overtrigger: 1 of 3 runs loaded the skill for a seamless wrapping-paper pattern
- after C-20261017-1: decoy-2 3/3, trigger-1 3/3
- Trigger and decoy cases only; action and outcome cases and baselines without the skill are still owed. Whole suite: 80/87 first pass ($29), the four weak cases 24/24 after the fixes.
- led to: C-20261017-1

### T-20261011-2 · 2026-10-11 · headless claude -p, one run per case, fresh session, plugin installed from a local marketplace 0.1.1 · Windows 11 dev machine · 4/4
- all trigger and decoy cases passed
- First pass the same day (descriptions of 0.1.0) passed 17/28 over all seven skills; the descriptions were made explicit about when to fire (C-20261011-2). A harness bug (subprocess could not start claude.cmd) made an earlier run report 0 invocations; not counted.
- led to: C-20261011-2

### T-20261011-1 · 2026-10-11 · not yet run · skill · 0/0
- Suite written (two triggers, two decoys, one action case with trace evidence, one outcome case); no agent run recorded yet. The scripts it relies on are covered by tests/test_pw.py and tests/test_recipes.py (all passing on Windows 11 with Blender 5.2.1).
- led to: none
