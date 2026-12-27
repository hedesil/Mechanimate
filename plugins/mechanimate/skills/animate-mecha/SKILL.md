---
name: animate-mecha
description: Gives a bipedal mecha or robot made with mechanimate its posture, weight and 14 clips (idle, walk, starts, stops, turns), checks them and makes videos and contact sheets. Use it to make a mecha walk or stand better, and for remarks about how it moves, such as "make it walk", "the knees look too bent", "camina encorvado", "it looks tired / stiff / too light", "its steps are too long", "the arms hit the hips" or "the feet slide". For its shape use model-mecha; for the game itself use mecha-to-godot.
---

# Posture and clips

The library already plants the feet, solves the legs, balances the pelvis and makes the 14 clips. What it cannot know is the character: how this machine carries its weight. That is a handful of numbers in `clips` of
`mecha.json`, and your eyes. Never key bones by hand; a change of the machine would destroy it and the checks would no longer mean anything.

Read the folder's `notes.md` first. If the look is still waiting for approval, show it and ask before you tune clips. Otherwise go on, and read the numbers of `clips` and the clip contract: `forge.py ref "mecha.json" "Clip contract"`.

## Tools

```
python "${CLAUDE_PLUGIN_ROOT}/scripts/forge.py" COMMAND FOLDER
```

(`py -3` or `python3` where `python` is missing.) Blender given in the settings: `${user_config.blender_path}`. If that is a real path add `--blender "PATH"`; if it is empty or a placeholder, leave it out.
The same for Godot, only with the command `godot`: `${user_config.godot_path}`, `--godot "PATH"`.

## The loop

1. Say in one sentence how it should move, from its role and the drawing: "a light scout, upright, long quick steps". Write it in `notes.md` and in `clips.character`. Without that sentence every walk looks acceptable.
2. Set the numbers **from that sentence**, not from what the file already has: a new machine starts with the numbers of the template, and they are nobody's character. Decide weight (`side_shift`, `sink`, `give`), looseness (`loose`, `hip_turn`, `chest_turn`, `roll` with `shoulder_roll`), posture, and each arm (`arm_L`, `arm_R`
   when one carries something). Write in `notes.md` which numbers you chose and why. Start with `walk.contact` at about 0.755 of thigh + shin; it sets step length, speed and tempo.
3. `build FOLDER`, then `film FOLDER --sheet Walk:side:8,Walk:front:8,Idle:side:4 --out walk`. It takes seconds. If a shield or pack hides the arm, use `sideR`.
4. **Look at the sheet**, picture by picture, with the questions below. Change one or two numbers, repeat.
5. When it looks right: `check FOLDER` (all of it; it shows what fails and, as `CLOSE`, what barely passes), fix, and look again, because a fix can spoil the look.
6. Look at the others once: `--sheet Start_L:side:6,Stop_L:side:6,Turn_L90:q:6,Turn_L180:front:6,TurnWalk_L90:q:6`.
7. `export FOLDER`, then `godot FOLDER --test` once, in the background: one or two minutes, and windows open for a moment, so tell the user that it is an automatic test. It finds what `check` cannot see, above all lower legs that cross when the machine changes direction,
   while the walk can still change. If they touch, raise `walk.ankle_line` first; if that is not enough, use the table "A test fails" of `mechanimate:mecha-to-godot`. After each change: `build`, look at the sheet, `check`, `export`, test again.
   This is a test, not stage 7: do not open the game (`--play`) or show its pictures. Write the result in `notes.md`. If Godot is not found, ask where it is; if they do not have it, skip the test, install nothing, and say with the question of step 9 that the turns were not tried in the game and the walk may still have to change.
8. `film FOLDER all` in the background (it takes some minutes; without ffmpeg use contact sheets).
9. Show `renders/walk.mp4` and `moves.mp4`, or the sheets, and ask one question: does it move like the machine they imagine? **The user approves the motion**: write WAITING FOR APPROVAL in `notes.md` first, and end your turn with the question.
   Do not go on to the game until they answer, unless the run was declared unattended. Name any Godot test that still fails. Record their words; after a yes, offer a new conversation as `mechanimate:new-mecha` describes under "The stages".

Asked for a change on a machine that is already approved, keep everything else as it is, and show before and after side by side in the same frames of the same view.

## What to look for

- **Side view.** Is the standing leg nearly straight when the body passes over it? Is the head over the hips, not in front of them? Does the rear foot peel off from the heel? Does the front foot land with its toes up?
- **Orthopaedic?** Small hip and shoulder movement, everything turning at the same moment, elbows always bent and knees that never open: each is within the limits, together they look like a person with a brace.
- **Front view.** Does the body move over the standing foot? Do hips and shoulders turn against each other? Do the hands pass the hips without touching them?
- **Idle.** Would it look alive without moving? Hanging arms, bent knees and a head pushed forwards read as tired.
- **As a whole.** Heavy is not the same as bent: weight shows in the side shift, in the sinking after each landing and in slow arms. Bending knees and trunk only makes it look old.

A machine once passed every check and walked like someone carrying a sack: pelvis, waist and chest each leaned a little, and it added up. The checks cannot see that. `report.json`, `check.clips`, helps to put numbers to it: `chest_lean`, `head_lean`
(degrees, + forwards), `hips_m`, `leg_reserve_m`.

## From remark to number

[references/biped-motion.md](references/biped-motion.md) has the table from remarks ("tired", "too light", "arms hit the hips") to numbers, starting values for four characters, and what to do when `build` or `check` complains. Read it when you tune.

Do not get past a check by raising `limits` or by adding to `accepted`; if a foot slides or a plate cuts, the player will see it. Show the user what remains and let them decide. A limit that was raised, even with their permission, is named in your final message with both numbers.

## What it cannot do

No running clip (the game speeds up the walk), no jumping, aiming, hitting, grabbing or hand gestures, no limping or different gait per side, no clips outside the 14. All machines share one formula of the walk, so two with similar
numbers walk alike. If the user asks for one of these, say so and offer the nearest: a faster or longer walk, a different idle posture, a fixed weapon carried in the hand. The clips can also be continued by an animator in Blender; that
machine is then marked as edited by hand.
