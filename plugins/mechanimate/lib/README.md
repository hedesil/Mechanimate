# mechanimate: library reference

From a machine folder (numbers + shapes) to a checked `.glb` that walks in Godot. Version 1 makes **bipeds** with two arms.
Everything runs with `python scripts/forge.py …`, from any folder. Units: metres, degrees, seconds.

## Commands

| Command | What it does |
|---|---|
| `doctor` | Looks for Blender, Godot, ffmpeg and the files of the plugin, and says how to fix what is missing. |
| `new FOLDER [--name N]` | A machine folder with a plain biped that already builds and passes every check. |
| `ref [NAME …]` | This file and the library in small pieces: a function (arguments, explanation, example) or a section by its title. Alone, an index. |
| `shape FOLDER [PART …]` | Index of `shape.py`; with names, those parts with line numbers, their joints, and where the helpers that they use are. Only reads. |
| `build FOLDER` | `mecha.json` + `shape.py` → `NAME.blend` and `NAME.draft.glb`. `--pictures [POSE:CAMERA …]` adds stills, `--only-pictures` skips the build. |
| `check FOLDER` | Every check, in several processes; exit code 1 if one fails. Shows the worst failure of each place, `CLOSE` (over 90 % of a limit) and a summary; `check.txt` has one line per kind of check and every failure, `report.json` every check. `--only static,poses,glb,Walk` is for quick rounds and is not enough to export. |
| `compare FOLDER [--only VIEW,…]` | Crops of the concept sheet beside renders from matching cameras → `renders/compare.png`. |
| `compare FOLDER --zones [NAME …]` | The zones of `compare.zones`: sheet and model close up, same angle, same size → `renders/zones.png`. `--beside OLD` puts another build of the machine in between, `--across N` sets the pairs per row. |
| `film FOLDER [walk\|moves\|all]` | Videos of the clips. `--sheet Walk:side:8,Stop_L:q:8 [--out NAME]` makes a contact sheet in seconds: use it while tuning. `moves` takes two to three minutes: run it in the background. |
| `export FOLDER` | Copies the draft to `NAME.glb`, only if all checks passed for exactly the current files. |
| `godot FOLDER` | Makes or updates a Godot project in `FOLDER/godot`. `--test` runs its tests and shows only failures and a summary (all of it, and the sheet `look.png`, in `godot/tests/output`), `--only feel,arcs` some of them, `--play` opens it, `--draft` uses the draft, `--refresh` puts back template files that were changed and keeps yours as `NAME.mine-1`. Writes `play.cmd` (`play.sh`, `play.command`) in the machine folder: a double click opens the game. |
| `diff OLD.glb NEW.glb` | Are both the same machine? Parts, triangles, materials, bones, hierarchy, vertices, clips. `--vertex` and `--clip` set the tolerance (0.0001 m). |

Programs are found from the options `--blender` / `--godot`, then `MECHA_BLENDER` / `MECHA_GODOT` / `MECHA_FFMPEG`, then PATH, then the usual places.
On Windows Godot has no usual place, so set `MECHA_GODOT`. `--jobs N` limits how many programs run together.

Order of work: `new` → `build --pictures` → look → `check` → `film --sheet` → look → `export` → `godot --test` → `film` → `godot --play`.
Passing numbers do not make a good walk: always look at the pictures.

## The machine folder

```
mecha.json    every number                      you write it
shape.py      every shape, and the motion of     you write it
              parts that no other machine has
notes.md      decisions, accepted defects        you write it
NAME.blend, NAME.draft.glb, NAME.glb, report.json, check.txt, renders/, godot/     written by the commands
```

**What goes where.** A number that a joint, a clip, a check or the game needs is data: it goes in `mecha.json` and `shape.py` reads it (`J`, `L_THIGH`, `TOE_J` …).
Numbers that only describe a surface stay in `shape.py`. Leg solving, planted feet, balance, clip lengths, checks and export are the library's; a machine never changes them.
If a new biped seems to need a change in the library, first look for the number that does it.

**Hand edits.** `build` refuses to overwrite a `.blend` that it did not write. `--from-blend` exports the edited one as it is; `--discard-edit` sets it aside as `NAME.edited-1.blend` and builds again.
A hand-edited machine stays marked as such until `--discard-edit`: its `shape.py` no longer tells the truth.

**Approved or draft.** `report.json` keeps the hashes of the sources, the `.blend` and the draft that were built and checked. If anything changes, stills and films say `DRAFT, not approved` and `export` refuses.
The library is part of the sources, so updating the plugin asks for a new build and check.

## mecha.json

All lengths are metres of a machine `authored_height` tall; everything is scaled once by `height / authored_height`. Front is −Y, up is +Z, the machine's left is +X. Left-side values only; the right side is mirrored.
A missing number is an error that names it. Keys that start with `_` are comments.

| Key | Meaning |
|---|---|
| `name`, `height`, `authored_height`, `crown` | `crown` is the part whose top is the height (antennas may go higher). |
| `joints` | Rest position of `pelvis spine chest neck head shoulder upperarm hip ankle`. |
| `limbs` | Lengths `thigh shin upperarm forearm`. Knee and elbow follow from them. |
| `knee` | `front` (also when missing), or `back` for reverse-jointed legs. See "Reverse-jointed legs". |
| `foot` | `toe_hinge`: from the ankle, `[0, y, z]`. `heel`: from the ankle back to the edge of the sole that touches the floor; the heel pivot. `yaw`, `knee_yaw`: how far feet and knees point outwards. |
| `arms` | Rest pose: `sw` forwards, `abd` outwards, `tw` twist, `bend` elbow, `ftw` forearm twist. |
| `hand` | `knuckles` from the wrist, `scale`, `turn` of the palm, `curl` at rest. With `fingers {name: [y, length factor]}`, `phalanges [3 lengths]` and `thumb {at, lengths}` it is a hand with separate fingers; without them the four fingers are one bone. |
| `bones` | More bones: `name` (`*` = both sides), `parent`, `at` (rest place) or `offset` (from the parent), `aim` (`up down fwd back`), `length`. |
| `plates` | Skirt plates that give way to the thighs: `{"with": "front" / "back" / "out", "gain": degrees per degree, "from": degrees}` or `{"with": "ball", "share": 0..1}`. |
| `limits` | Largest turn from rest of each kind of bone, for the check. Decide them from the shapes, not from what a clip happens to need. |
| `materials`, `material_prefix`, `wear`, `bevel` | `{color, metallic, roughness, glow}`; linear colour. |
| `clips` | How this machine carries itself: next table. |
| `poses` | Test poses. `step crouch raised twist wide hands` are required. `pelvis {dx dy dz pitch roll yaw}`, `feet {L/R: {at, yaw, kyaw, heel, strike}}`, `arms {L/R: {sw abd tw bend ftw hp htw shoulder: [forwards, up], hand}}`, `turn {bone: [["x", deg], …]}`. |
| `cameras` | More cameras or replacements: `[azimuth, distance, height, [along image, height], vertical angle, [w, h]]`, for a 16 m machine. Built in: `front q side sideR back bq bust hip knee foot ankle arm hand`. |
| `pistons` | Pistons whose ends sit on two bones: `{name: {"from": bone, "at": [x, y, z], "to": bone, "end": [x, y, z]}}`. Points as in `shape.py`: world for trunk bones, around the own joint for limbs. `name_*` makes both sides. `shape.py` builds it with `telescope(name, r)`. |
| `overlaps` | Parts of one bone that stand inside each other on purpose: `{"parts": [A, B], "up_to": metres, "reason": …}`. Always shown in the result of `check`. |
| `compare` | `sheet` (path from the machine folder) and `views [{name, crop: [x, y, w, h], pose, camera, mirror, scale}]`. `scale {ppm, floor, centre}`: pixels per metre, and the pixel row of the floor and column of the middle of the machine in that view (`sheet.py measure` prints the first, and the box whose lower edge is the second; read the third on the picture). `zones [{name, view, crop}]`: a part of a view that has a `scale`; or `{name, crop, camera, pose}` for a crop that no straight view shows. |
| `accepted` | Small defects that the owner accepts: `{check, where, up_to, reason}`. Only `loose end` and `floating piece`; always shown in the result of `check`. |
| `godot` | `radius` (standing room; otherwise the reach of the feet in Walk + 3 %), `back_parts` (name beginnings that a key hides), `back_name`, `tuning` (other values for the exported variables of `gear.gd`, written as for a contact of 6.3 m; the game scales them). |

`clips`:

| Number | Effect |
|---|---|
| `character` | One sentence: how this machine moves. No effect on the clips; `build` prints a NOTE while it is missing, because the numbers of the template are nobody's character. |
| `reach` | Longest leg, as a share of thigh + shin. 1 is a straight knee; 0.985 is normal. The pelvis comes down to respect it. |
| `posture.*` | Lean added to `spine chest neck head` (+ = forwards) and arms (+ = backwards) in every clip. |
| `idle.hip_drop`, `idle.sway` | Knees a little bent, and weight moving from side to side. |
| `walk.contact` | The stride: how far the body passes over a planted foot. All distances and speeds follow it. See "Stride, speed and tempo". |
| `tempo` | Playback rate in the game. Leave it out: it comes from the stride. |
| `walk.ankle_line` | Half the distance between the ankles. Wide shins need more. |
| `walk.foot_centre` | Middle of the step, back (+) or forward (−) of the pelvis. |
| `walk.heel_lift`, `landing`, `foot_lift`, `foot_yaw` | Heel peel before lifting, toes up on landing, height of the swinging foot, feet outwards. |
| `walk.foot_droop` | Degrees that the toes hang in the middle of a swing. Without it, 0. Good for reverse-jointed legs. |
| `walk.hip_top`, `sink` | Highest pelvis over the rest height, and how much it gives after each landing. If the knees look too bent, raise `hip_top`: `reach` still limits it. |
| `walk.side_shift`, `roll`, `hip_turn`, `spine_turn`, `chest_turn`, `pitch`, `hips_forward` | Weight over the standing leg and twist of the trunk. |
| `walk.loose` | How far each part trails behind the one that carries it: hips, spine, chest, upper arm, forearm, hand. 1 when missing; 1.4 to 1.8 is loose, less than 1 moves in one piece. |
| `walk.give` | How much trunk, shoulders and elbows sink after each landing. 1 when missing. |
| `walk.shoulder_roll` | Degrees that spine and chest lean back over the standing leg; 5 when missing. About twice `roll`. |
| `walk.head_steady` | Share (0 to 1) of the trunk's turn and roll that neck and head undo, so that the eyes stay ahead. Missing: small fixed turns. Set it when you raise `hip_turn`, `chest_turn` or `roll`. |
| `walk.surge` | Metres that the pelvis falls behind its even travel at each landing; 0.05 when missing. |
| `walk.arm_swing`, `arms_out`, `elbow` | `arms_out` keeps the hands away from hip armour. |
| `walk.elbow_swing`, `shoulder_swing`, `arm_back` | How much the elbow opens behind and closes in front (11), how much the shoulder block goes with the arm (4), and degrees that the middle of the swing lies further back (0). |
| `walk.arm_L`, `walk.arm_R` | Other values of the six arm numbers for one side: `{"arm_swing": 13}`. For an arm that carries something. |
| `turn`, `stop`, `start` | Side shift, dips after landings, heel and foot lift of those steps. |

## shape.py

`from mechaforge.kit import *`, then for each part: `P = Pal()`, add shapes to `P['material']` (`!` at the end: no bevel, `~`: smooth shading, `~!`: both), `part('Name', 'bone', P)`.

- One part = one mesh = one bone, full weight. A bone that ends in `_*` makes the left part and its mirror.
- Limb parts are written around the joint of their bone, along −z (toes: around the ankle). With `True` as last argument the part is written where it stands.
- Ball joint: full `ball` on the parent, concentric `cup` on the child, same centre and radius, and `joint('name', parent, child, radius)` so that the check watches it. Pin: overlapping solids and radius 0. Hinge (knee, elbow): `barrel` on the parent, `saddle` on the child, `joint` with the radius of the barrel.
- Every shape must touch or enter another one of its part or a neighbour. Pipes must end inside something.
- Optional functions for parts with bones of their own. Both return `{bone without _L: rotation of the left side}`:
  `back(flap, sweep, spread)` for Idle and Walk (slow waves, about −4 to 4), `back_follow(yaw, flap)` for turns, starts and stops (degrees of delay).

| Function | Makes |
|---|---|
| `box(b, x0, x1, y0, y1, z0, z1, ch, top)` | Chamfered block. |
| `stack(b, rows)`, `sleeve(b, rows)` | Chamfered block from rows `(z, cx, cy, hx, hy, chamfer)`; `sleeve` is open at both ends. |
| `loft(b, rings)`, `octo(cx, cy, hx, hy, ch, z)` | Solid through rings of equal length; a chamfered rectangle ring. |
| `lathe(b, profile, frame, segs)` | Turned solid from `(r, h)`. |
| `plate(b, outline, frame, th, cham, bend)`, `inset(outline, d)` | Chamfered plate from a counter-clockwise outline. |
| `shell(b, grid, out, th)`, `guard(rows)`, `samp(grid, u, v)`, `leaf(b, pts, x0, x1)` | Curved armour from a grid, limb guards, a point on a grid, side plates. |
| `rod(b, a, b, r)`, `tube(b, points, r)` | Pins and bent pipes; the check looks for their loose ends. |
| `ball(P, c, r, neck, L, segs=16)`, `cup(P, c, r, axis, angle, th, segs=16)` | The two halves of a joint. Over 0.55 m use `segs=20` in both. |
| `piston`, `drum`, `phalanx` | Hydraulic with both ends on one bone, joint disc, finger segment. |
| `Surface(grid, out, ridges, folds)`, `panel(P, S, key, th, paint, trim, border, fine, edge, lining)` | Rounded plate cut out of a smooth surface; colours follow exact lines on it. `whole(half)` and `twice(poly, m)` for a surface over the middle; `S.band`, `S.offset`, `S.shift` for lines at a distance. |
| `form(P, key, rings, …)`, `wrap(P, key, rings, th)`, `oval(z, cx, cy, hx, hy, power, n)` | Rounded solid, rounded open sleeve, and a ring for them (power 2: ellipse, 3 to 6: rounded rectangle). |
| `dome(P, key, c, rx, ry, rz, th, low, power, turn, …)` | Hollow rounded cap. |
| `hull(P, key, rings, paint)`, `tint(P, key, other, where)`, `curve_through(pts, k)` | Faceted closed body with colour areas; recolour by place; a finer smooth line. |
| `core`, `socket` | Solid ribbed trunk segment between two joints, and the collars it turns in. |
| `barrel`, `saddle`, `wheel`, `cheek` | Hinge drum, the cradle that turns on it, disc for its ends, side plate of a fork. |
| `gaiter`, `wedge` | Overlapping rings that hide a ball joint; trapezoid plate or strut. |
| `telescope(name, r, share, case, rod)`, `lug(P, c, r, w, into)` | Both halves of a piston of `pistons`; the fork that holds its eye. |
| `stroke(b, tree(b2), points, w, d)`, `chips(P, src, n)` | Panel lines and marks laid on a surface; worn flakes. |
| `both(b)` | Adds the mirror image, for centre parts. |
| `V T Rx Ry Rz frame facing` | Vectors, moves, turns, and a frame whose z looks along a direction. |

`loft`, `lathe`, `frame` and the weighted-normal step are adapted from AnyMachine (MIT, see `LICENSE-THIRD-PARTY`).

## Clip contract

The game counts on this. `mechaforge/contract.py` holds it; `check` compares every machine with it.

24 frames per second. First key = frame 1. Names, keys, turns and phases are the same for every machine. The distances are shares of its stride `C`, the real metres of `walk.contact`.

| Clip | Keys | Travel | Turn | First foot in the air |
|---|---|---|---|---|
| `Idle` | 97 (loop) | 0 | 0 | – |
| `Walk` | 73 (loop) | in place; `C / 0.62` per cycle | 0 | – |
| `Turn_L90` / `Turn_R90` | 55 | 0 | +90° / −90° | L / R |
| `Turn_L180` / `Turn_R180` | 99 | 0 | +180° / −180° | L / R |
| `TurnWalk_L90` / `_R90` | 69 | 0.573 C | +90° / −90° | L / R |
| `TurnWalk_L180` / `_R180` | 103 | 0.573 C | +180° / −180° | L / R |
| `Stop_L` / `Stop_R` | 59 | 0.698 C | 0 | L / R |
| `Start_L` / `Start_R` | 41 | 0.573 C | 0 | L / R |

- + turns to the left. The travel of a `TurnWalk` is along the new direction.
- `root` carries travel and turn; the pelvis moves on top of it. Track in the file: `gear_rig/Skeleton3D:root`.
- `Walk`: left heel lands at phase 0, right heel at 0.5. A foot is on the floor for 0.62 of the cycle, while the body passes `C` over it. The game changes the rate with the speed.
- `Stop_L` takes over from `Walk` at phase 0.625 and `Stop_R` at 0.125, at 0.698 C per second; both end in the first pose of `Idle`.
- `Start_L` begins in `Idle` and hands over to `Walk` at phase 0.4583, `Start_R` at 0.9583, at 0.698 C per second.
- `TurnWalk_*90` is identical to `Turn_*90` until key 28, `TurnWalk_*180` to `Turn_*180` until key 62; then its last step becomes a start.
- `Turn`, `Stop` and `Start` begin and end in poses of `Idle` or `Walk` with no jump.
- Bones: `root › pelvis › spine › chest › neck › head`; `chest › shoulder_ › upperarm_ › forearm_ › hand_ › fingers_`; `pelvis › thigh_ › shin_ › foot_ › toe_`, each with `L` and `R`. Fingers, plates and back parts are extra.
- Blender: −Y front, +Z up. In the `.glb` and Godot: +Z front, +Y up. Origin on the floor between the feet.
- Godot import: **the animation optimizer must stay off**; it moves planted feet by centimetres. The template has the right import settings.

### Stride, speed and tempo

- `clips.walk.contact` is written in the metres of mecha.json, like every length, so a change of `height` alone scales the stride too.
- A good value is about 0.755 of thigh + shin. If it is missing, that value is used and `build` prints a NOTE. Below 0.60 or above 0.88 of the leg, `build` prints a NOTE with the value it suggests, and uses yours.
- **Tempo.** The clips always have the same keys; the game and the videos play them at `sqrt(6.3 / C)`. Legs swing like pendulums: with a quarter of the length, twice as quick. A 9 m machine at the pace of a 16 m one looks like slow motion. Speed in the world is therefore the clip speed × tempo, and grows with the square root of the size. `clips.tempo` overrides it.
- `machine.json` carries `contact`, `tempo` and `knee`. The numbers of `gear.gd` are written for 6.3 m and are multiplied by `C / 6.3` when the machine loads.

### Reverse-jointed legs

`"knee": "back"` makes both legs bend the other way in the rest pose, the test poses, the clips and the leg corrections of the game. What else such a machine needs:

- Shapes are still written with the front at −Y. Turn the cup of the knee to `(0, 0.75, -1)` so that the shin can fold forwards, and put the knee plate at +Y.
- More bend than a normal leg, or it looks like a straight leg that is broken: `reach` about 0.95.
- A swing that folds: `foot_lift` about 0.18 of the leg, `foot_droop` 20 to 25, small `landing` (4 or 5).
- In `poses.crouch` the pelvis goes forwards (`dy` negative) instead of back. `knee_yaw` and `kyaw` still mean outwards.
- The knee is one joint. A leg with a long raised foot and a third bend is not possible.

## What `check` measures

| Check | Limit |
|---|---|
| one bone per part, required bones, parts, limits, poses and clips | exact |
| joint gap / joint drift, in every pose and every second frame or closer | 0.03 / 0.002 m |
| crossing, more than in the rest pose / crossing at rest of parts that no joint links | 12 between neighbours, 0 between other parts / 0 triangle pairs |
| same bone: two parts of one bone inside each other at rest, unless declared in `overlaps` | 0.05 m |
| piston: its rod leaves the sleeve or hits the bottom, in every pose and clip | 0 m |
| loose end of a pipe | 3 radii without support |
| floating piece | 0.03 m from the rest of the machine |
| height, sole height, heel | 0.05, 0.02, 0.05 m |
| knee on the side that `knee` says | 0.002 m |
| foot sliding, foot twist, foot under floor | 0.05 m per contact, 2° per contact, 0.02 m |
| loop error, clip start, clip end | 0.001, 0.01, 0.01 m |
| speed jump where two clips meet | 0.6 m/s, or the roughest moment inside the clip if that is more |
| pop from one frame to the next | 13 m/s |
| travel, turn, length, walk phase | 0.02 m, 0.5°, exact, 0.05 of a cycle |
| joint limit | `limits` of mecha.json |
| after import: the draft `.glb` read back and compared with the `.blend` | 0.002 m |

Limits in metres and in m/s are for machines of 15 m and more. For a smaller one they are multiplied by `height / 15`: 5 cm of sliding is little under a foot of 3 m and a lot under one of 1.5 m. They never get looser for a bigger one. Degrees, shares and triangle pairs do not change.

`same bone` compares parts, not the solids inside one part: every part is made of solids that enter each other on purpose, so a warning there would be noise. Put a piece that must stay clear of the others in a part of its own.

It cannot see whether the machine is beautiful, whether it looks like the sheet, or small crossings under the limit. `report.json` holds every line: check, where, value, limit, unit, ok, message.

`compare` prints an overlap for each view. It is a hint: outlines are scaled to the same height and shifted to their best fit, so it says nothing about size, and perspective, pose, shadows and drawing errors lower it. Close-ups and crops that cut the machine give meaningless numbers. Look at the picture.

## The Godot project

One machine in a small town, with a third-person camera. `machine/machine.json` is written by the command: height, crown, heel, radius, contact, tempo, knee, tuning. The tests drive it with keys at 60 and 144 frames per second and measure planted feet, room between the lower legs, starts, stops, turns and changes of mind; pictures, logs and two videos go to `tests/output`.
The tests give every machine the same orders at the same moments of its steps, and their limits in metres shrink with the height as in `check`. The largest change of speed in one frame stays at 13 m/s: a small machine is slower but its steps are quicker, and with the usual tempo its accelerations come out the same. Measured on the 9 m test machine: 11.5 m/s with 60 physics steps per second, 5.7 with 120, so it is a smooth change and not a jump. With a slower `clips.tempo` the limit gets stricter.
Your own models and scripts go into `godot/custom/`: the command never touches that folder. In `machine/` it replaces only its own model.
If the lower legs touch while turning, try a larger `walk.ankle_line` first, then a smaller `godot.tuning.turn_twist`.

## Pistons between two bones

Each half turns towards the other end in every frame: `skeleton` does it for poses and clips, `gear_clips.gd` once more after the game has mixed clips and moved the feet. So the ends stay on their bones and the rod stays in line with the sleeve.
One sleeve and one rod can at most double their length; `telescope` measures the travel in all test poses and stops the build with the numbers when it does not fit. A piston from thigh to shin behind the knee usually does not.
The sleeve bone can also carry armour, without `telescope`: a shield on a pin that the upper arm pushes open (`skills/model-mecha/references/mechanics.md`).
In your own game keep the call of `_aim_pistons`; without it a piston points a few degrees past its other end while clips mix.

## Files of the library

`contract` the table above · `machine` reads mecha.json · `mathkit`, `shapes`, `surfaces`, `joints`, `parts`, `kit` for shape.py · `skeleton` bones and leg solver · `poses` test poses and plates · `clips` the 14 clips · `build` scene, `.blend`, `.glb` · `stage` studio and cameras · `measure`, `check` · `film`, `compare`, `godot`, `glb` · `state` hashes and approval · `run` entry inside Blender.
One Blender process works on one machine, named by `MECHA_DIR`.

## Working order and tuning

Joints and limbs → `build --pictures` → armour → `check` → poses → clips → `film --sheet` → look → `export` → `godot --test`. The template passes everything: change it step by step and keep it passing. A check that passes does not say that the walk looks right; look at the sheet every time.

| Symptom | Number |
|---|---|
| knees too bent | `walk.hip_top` up |
| shuffles / the back leg is stretched | `walk.contact` up / down |
| build says that a foot cannot reach its place | `reach` or `walk.hip_top` down, `walk.contact` down |
| lower legs touch in the game | `walk.ankle_line` up, then `godot.tuning.turn_twist` down |
| a plate cuts the thigh | `plates.*.gain` up |
| hands brush the hips | `walk.arms_out` up |
| a joint of a thick leg crosses | `segs=20` in `ball` and `cup` (over 0.55 m); keep the armour short of the cup |

- `foot.heel` is where the flat sole ends, not the back of the shoe.
- Loosening a limit or adding to `accepted` is the decision of the owner of the machine.
- Do not edit the library to make one machine pass. Every change of it also asks for a new build and check of every machine.

## What has been tried

| Height | Thigh + shin | Leg / height | Contact / leg | Knee |
|---|---|---|---|---|
| 9 and 11 m | 4.64 and 5.67 m | 0.52 | 0.75 | front |
| 13.5 m, wide | 5.65 m | 0.42 | 0.76 | front |
| about 16 m, three machines | 8.25 to 8.60 m | 0.52 to 0.54 | 0.73 to 0.76 | front |
| 16.35 m, long legs | 8.90 m | 0.54 | 0.75 | back |

On the 16 m template, contacts of 0.60 and 0.88 of the leg passed `check`; 0.95 failed by foot sliding. Those two were not run in Godot.

Not tried, or not possible:

- Heights under 9 m or over 16.4 m, legs shorter than 0.42 or longer than 0.54 of the height, a reverse-jointed machine that is small or has short legs.
- Only two legs and two arms, one knee per leg, no weapons, no clips with the hands.
- All machines share one formula of the Walk: with similar numbers they walk alike. A reverse-jointed one walks with the same trunk and arms as the others.
- The town of the game keeps its size: next to a small machine the people and the streets look large.
- Up to 12 crossing triangle pairs pass between parts that share a joint, so a small rub there is not reported.
- Windows with Blender 5.2 and Godot 4.8 only. The usual places on macOS and Linux are written but not tried.
