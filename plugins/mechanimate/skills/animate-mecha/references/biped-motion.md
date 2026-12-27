# Tuning the motion of a biped

Values in metres of a 16 m machine (`authored_height`). Change one or two at a time, by about a quarter of their value, and look.

## Starting points

| Number | Upright scout | Plain soldier | Broad and heavy | Reverse-jointed |
|---|---|---|---|---|
| leg (thigh + shin) | 8.3 | 8.25 | 5.65 (13.5 m tall) | 8.9 |
| `posture` spine, chest, neck, head | -1.5, -3.5, -5, 9 | -1, -1, -1, 2 | -1, -1, -1, 2 | -1, -1, -1, 2 |
| `reach` | 0.985 | 0.985 | 0.985 | 0.95 |
| `walk.contact` | 6.3 | 6.2 | 4.3 | 6.7 |
| `walk.ankle_line` | 1.30 | 1.20 | 1.95 | 1.20 |
| `walk.hip_top`, `sink` | 0.02, 0.05 | 0.05, 0.06 | 0.05, 0.05 | 0.05, 0.10 |
| `walk.side_shift`, `roll` | 0.50, 3.0 | 0.48, 2.6 | 0.75, 3.4 | 0.48, 2.4 |
| `walk.hip_turn`, `chest_turn` | 8, 9.5 | 7, 8 | 8, 8 | 7, 8 |
| `walk.heel_lift`, `landing`, `foot_lift` | 34, 10, 0.75 | 32, 9, 0.75 | 27, 9, 0.62 | 36, 4, 1.6 (+ `foot_droop` 24) |
| `walk.arm_swing`, `arms_out` | 19, 17.5 | 17, 15 | 13, 17 | 17, 15 |

All four passed every check with their own shapes. Yours will need other values.

## Remarks

| The user says | Look at | Change |
|---|---|---|
| knees too bent, squatting | standing leg in the side view | `walk.hip_top` up; `idle.hip_drop` down for standing. If it does not help, `reach` is the limit: up to 0.988, more only if `check` still passes. With a thigh and shin of different length the same `reach` leaves another bend: look at the picture |
| hunched, tired, old | head against hips, `chest_lean` | `posture.chest` and `spine` more negative, `walk.pitch` down; then `posture.head` up so that the face still looks ahead |
| stiff, like a toy | hips and shoulders in the front view | `loose` to 1.4 - 1.8; then `hip_turn`, `chest_turn`, `roll` with `shoulder_roll` (about double), `arm_swing` up, and `head_steady` 0.85 so that the head does not swing along |
| too light, floating | side shift and landing | `side_shift` and `sink` up, `arm_swing` down; compare `tempo` in the videos before touching it |
| too heavy, too slow | step length | `contact` up a little; `sink` down. `tempo` only if the size is meant to feel smaller |
| shuffles, small steps | | `contact` up |
| does the splits, the rear leg is stretched | | `contact` down, or `heel_lift` up |
| swaggers, like on a boat | front view | `side_shift` and `roll` down |
| legs too wide, or the lower legs touch | front view | `ankle_line` down, or up |
| the feet slap, like flippers | landing | `landing` 7 to 10, `heel_lift` up |
| hands hit the hips | front view | `arms_out` up, or slimmer hip plates |
| orthopaedic, like with a brace | standing knee, hips in the front view, elbows | the line above, `give` 1.3 to 1.8, `hip_top` up, and `reach` up if the standing knee stays bent |
| arms hang dead | side view | `arm_swing` and `shoulder_swing` up, `elbow` 20 to 28 |
| arms reach forwards, like a sleepwalker | arm in front | `elbow` and `elbow_swing` down, `arm_back` 3 to 6 |
| the arm with the shield or weapon flaps | | its own `arm_L` or `arm_R`: about half the swing of the other |
| the feet slide in the pictures | `check`, foot sliding | normally `contact` over 0.88 of the leg; bring it back to 0.76 |

Knees that open need room: a leg can only be straight if the hip is high enough above the ankle. If the rest pose itself is a squat, that is a matter of shape and joints (`model-mecha`), not of clips. If the look is approved, ask before changing it.

## When a command complains

| Message | Cause and remedy |
|---|---|
| a foot cannot reach its place | The pelvis is too high or the step too long: `hip_top` or `reach` down, or `contact` down |
| crossing, thigh and a plate | `plates.*.gain` up, `from` down; or cut the plate shorter |
| crossing, forearm or hand and hip plate, in turns | `arms_out` up by 2 or 3 |
| crossing, foot and shin, where a turn becomes a walk or a start begins | `start.heel_lift` up (12; one machine needed 18) |
| crossing, shield or pauldron and upper arm or elbow, in turns | A matter of shape: "Shield on a pin" in `model-mecha`, `references/mechanics.md` |
| crossing, calf and the back of the thigh, in turns | `turn.foot_lift` down (0.55; short, wide legs needed 0.18) |
| crossing, trunk and waist | `chest_turn` or `spine_turn` down, or more gap at the waist |
| joint limit | The clip asks for more than the shapes allow: reduce the movement. Do not raise the limit unless pictures show that the shape has room |
| speed jump, pop | Usually a plate or back part: soften `back` and `back_follow` in `shape.py`, `gain` down |
| walk phase, travel, length | Something of the library was changed, or the `.blend` was edited. Build again |
| only `loose end` or `floating piece` left | A matter of shape: `model-mecha` |
