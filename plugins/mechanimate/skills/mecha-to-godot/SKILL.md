---
name: mecha-to-godot
description: Puts a bipedal mecha or robot made with mechanimate into a playable Godot 4 scene, tests it automatically and tunes how it feels to drive (speed, turning, stopping, camera), or moves it into the user's own Godot game. Use it for "put my mecha in Godot", "I want to drive it", "quiero probarlo", "pásalo a mi juego", "it turns too slowly", "it takes too long to stop", "its feet slide in the game" or "how do I import this mecha". For the walk itself use animate-mecha.
---

# The mecha in Godot

One command makes a project with a small town, a third-person camera and the machine; another drives it with simulated keys and measures its feet. Your job is to read the results, look at the pictures and turn what the user feels
into numbers.

Read the folder's `notes.md` first. If the machine was not made with this plugin (there is no `mecha.json`), say so: this scene needs its skeleton and its 14 clips, and cannot drive any other model. Offer to import a foreign model as a plain
animated scene instead, or to rebuild the design with `mechanimate:new-mecha`.

## Tools

```
python "${CLAUDE_PLUGIN_ROOT}/scripts/forge.py" godot FOLDER [--test] [--play]
```

(`py -3` or `python3` where `python` is missing.) Given in the settings: Godot `${user_config.godot_path}`, Blender `${user_config.blender_path}`. If a line shows a real path add `--godot "PATH"` or `--blender "PATH"`; if it is empty or a
placeholder, leave it out. On Windows Godot is usually a loose file somewhere: if `doctor` does not find it, ask the user where it is. Godot 4.8 standard (not .NET) is the version that was tried; it is a free download from godotengine.org. Do not install it for them.

## Steps

1. If the look or the motion is still waiting for approval in `notes.md`, ask for that first (a run declared unattended goes on).
   The tests already ran once before the motion was approved, unless Godot was missing. If nothing changed since then and all passed, use those results and pictures and go to step 3.
2. Hand the run to the agent `mechanimate:mecha-godot`: it exports, tests, corrects driving numbers within bounds and reports, on a cheaper model, and its rounds stay out of this conversation. Give it the absolute path of the folder, the full command with the `--godot` and `--blender` that you use,
   the job, and the table "A test fails" below. Tell the user that windows will open for a minute or two. If there is no such agent, do the same yourself: `export FOLDER`, then `godot FOLDER --test` in the background; correct one thing at a time.
   For a quick trial of an unfinished machine: `godot FOLDER --draft`, and call it a draft.
3. **Look yourself**, also when everything passed: `look.png` in `godot/tests/output` (scale beside the person and the houses, colours, feet on the ground, legs in the turns), and single pictures of whatever seems doubtful there or in the report. The agent measures; whether it looks right is your judgement and not its.
   Check in `report.json`, `godot`, that the last test was `complete`, has no `failures` and is not a `draft`.
4. If it came back with something open, the cause is usually in the clips or the shape, and that is yours: use the table, change one thing, `build`, `check`, `export`, and send it to test again. Do not send the same problem back unchanged. Write in `notes.md` what was changed and what is open.
5. `godot FOLDER --play` opens the game. Tell the user that they can open it again without you, with a double click on the file that the line `DOUBLE-CLICK TO PLAY` names (`play.cmd` in the machine folder), and the keys, in their language, and ask how it feels. **They have to play it; you cannot judge that for them.** Write WAITING FOR APPROVAL in the status table of `notes.md`, ask, and end your turn; tune only after they have answered.
   Record their words.
6. A remark about the feel: you turn it into numbers with the next table, because it needs what the user said and what they like. Then the agent tests those numbers. Say what changed, and let them play again.

| Key | |
|---|---|
| WASD or arrows, left stick | walk |
| Shift, right trigger | faster |
| mouse, wheel, right stick | camera and zoom |
| C | free camera or high camera; Q and E turn the high one |
| V | hides the back parts, if the machine has any |
| R | back to the start |
| Esc, F1 | releases the mouse, hides the help |

## Tuning the feel

`godot.tuning` in `mecha.json` overrides the exported variables of `gear.gd`; each has a comment there. Write them **as for a machine with 6.3 m of contact**: the game scales them to the size of this one. Do not edit the scripts in the
project for one machine; `godot` keeps edited files but the next machine will not have them.

| The user says | Change |
|---|---|
| too slow, too fast | `walk_speed` (5.0), `fast_speed` (7.8) |
| takes too long to start | `start_rate` (1.4), `acceleration` (4.0) up |
| takes too long to stop | `stop_rate` (1.35) up, `stop_patience` (1.2) down |
| turns too slowly on the spot | `turn_clip_rate` (1.5) up |
| turns too slowly while walking | `turn_twist` (23) up to 28 and `turn_acceleration` (150) up to 200. Only legs with room can do it: see below |
| turns too wide while walking | `turn_pace` (1.6) down |
| scurries in turns | `turn_cadence` (0.95) down to 0.8; it turns more slowly |
| nervous, not heavy enough | the opposite, in small steps |

| A test fails | First look at |
|---|---|
| the lower legs touch in turns | `walk.ankle_line` up while the motion is not approved yet; after that `turn_twist` (23) down by 2. Not `turn_spread` (3.6) alone: from about 4.4 the feet jerk and slide |
| a bone jumps when the order changes in a turn | `hurry` (1.4) down by 0.1 |
| feet slide only in the game | the import: the animation optimizer must be off. Otherwise the tuning is too fast for the steps; go back to the values of the table |
| it collides too early or enters walls | `godot.radius` |
| a script or import error | the version of Godot; then `--refresh`, which puts the template files back and sets changed ones aside as `NAME.mine-1`. Ask first if the user changed them, and bring their changes over afterwards |

The turns are set so that thick lower legs clear each other, which makes them a little slow for slender ones. The line `ROOM` at the end of the test says how much room is left:
with 0.3 m or more there is room for quicker turns; under 0.1 m leave them. Run the tests at both frame rates after any change: one pass at one rate proves little.
A machine from before 0.2.2 may carry its own `turn_*` and `hurry` values, chosen for the old scripts. They stay right while its project keeps those scripts. With `--refresh`, take them out and test again: mixed with the new ones the legs can cross.

Do not change the limits in the tests. Numbers of `clips` belong to `mechanimate:animate-mecha`; after changing them the motion needs a new look, and the user's approval if it is visibly different.

## Additions of this machine

Custom work in the scene (a model that comes out, a script) goes into `godot/custom/`, which the command never writes or deletes. Hook it in with as few lines as possible in the scripts of the template: the command keeps changed files, and `notes.md` must say which lines they are.
Hidden models must not stand in the tree while the tests run, or the leg tests count them.

## Into the user's own game

Read [references/own-game.md](references/own-game.md). In short: copy, do not move; change the user's project only after telling them which files; and keep the animation optimizer off, or planted feet will slide by centimetres.

## What it cannot do

No combat, enemies, damage, sound, menus, slopes or stairs: the ground of the scene is flat and the feet do not adapt to steps. One machine per project. The town keeps its size, so a small machine sees large houses. Say it when the user expects a game;
the scene is a place to feel the machine.
