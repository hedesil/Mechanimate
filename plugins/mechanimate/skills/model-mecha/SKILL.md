---
name: model-mecha
description: Models a bipedal mecha or robot in Blender from its concept sheet with the mechanimate library. Measures the sheet, sets proportions and joints, builds blockout, armour and visible joint mechanics, and compares renders with the drawing. Use it to measure or check a mecha sheet, to start or change the shape of a mecha, and for remarks such as "it doesn't look like the drawing", "the head is too big", "the knees are just balls", "it looks like it wears a backpack", "it should be rounder", "las piernas son muy cortas", "ponle más detalle a la cintura", "change its colours" or "different shoulders". For how it moves or carries itself use animate-mecha.
---

# Model a mecha from its sheet

The result is a pair of files, `mecha.json` (numbers) and `shape.py` (shapes), from which everything else is built. The user judges the picture, not the files.

If the machine has no folder yet, or nobody has settled where the sheet comes from, read the skill `mechanimate:new-mecha` first. If there is a folder, read its `notes.md` first.

## Tools

```
python "${CLAUDE_PLUGIN_ROOT}/scripts/forge.py" COMMAND FOLDER
python "${CLAUDE_PLUGIN_ROOT}/scripts/sheet.py" look|measure IMAGE …
```

(`py -3` or `python3` where `python` is missing.) Blender given in the settings: `${user_config.blender_path}`. If that is a real path add `--blender "PATH"`; if it is empty or a placeholder, leave it out.
`forge.py doctor` says what is missing.

The library is long and so is a finished `shape.py`; read the piece that you need, not the whole file.
These commands come **first and instead of** opening or searching `shape.py`, the README or the library; after a look with another tool they only show the same text again, and it is paid twice:

```
forge.py ref                         sections of lib/README.md and names of all shape functions
forge.py ref "mecha.json" "shape.py" those sections; before you write the first numbers and shapes
forge.py ref form panel telescope    arguments, explanation and an example; before you use a function for the first time
forge.py shape FOLDER                index of shape.py: parts, bones, lines; when you come back to a machine, or the conversation was shortened
forge.py shape FOLDER Shin Foot      these parts with line numbers, their joints, and where the helpers that they use are; before you change them
```

A part comes complete, with line numbers: edit from there without reading those lines again. Functions that `shape.py` defines itself are not in `ref`; `shape` says on which lines they are.

Read `ref "What check measures"` when you get to the checks, and `ref "Clip contract"` for the names of the bones. Saving is not the aim, seeing enough is: if the explanation of a function leaves a doubt, read its code (`ref` names the file and
the lines), and to redesign a zone, such as the torso or a shoulder, ask for all its parts and their neighbours together.

## 1. Measure

Make the folder first: `forge.py new mechas/NAME` (it wants an empty or missing folder), then copy the sheet into it. The template is a complete biped that passes every check; it waits until stage 2.

Guessing proportions from a small picture is the most common cause of a model that "looks a bit off". Measure.

1. `sheet.py look mechas/NAME/sheet.png --out mechas/NAME/look/all.png` shows the whole sheet with a numbered pixel grid. Find the crop `X,Y,W,H` of each view, with a little background on every side and nothing of the neighbours.
2. `sheet.py measure sheet.png --height 16 --view front:X,Y,W,H --view side:… --view back:… --out look/outlines.png` gives pixels per metre and the width of each view at the same twenty heights.
   Look at the picture: the pink must be background only. A floor shadow counts as machine; crop above it or correct by hand.
3. `sheet.py look sheet.png --crop X,Y,W,H --out look/knee.png` enlarges one part. Do it for head, chest, shoulder, hand, waist and hips, knee, ankle and foot. You will need them again for the detail.
4. Read joint centres on the enlarged views and turn them into metres: height = (floor − y) / pixels per metre. Width comes from the front, depth from the side.
   A three-quarter view is for shapes and character, not for measures.

Compare the views with each other. Same shoulder, hip and knee height? Same side for what is not symmetric? Same number of plates, fingers, pipes? Decide for each disagreement which view wins and why;
the largest and clearest one is a good default. `HEIGHT` is to the top of the part named `crown`; antennas or wings that go higher do not count.

Write in `notes.md`:

- pixels per metre of each view, and the crops;
- a table of joints (height, distance from the centre, depth) and limb lengths;
- the part list: name, bone, colour, size (width, depth, length), what it looks like. Bones first, from the table of the contract in `lib/README.md`; plates and back parts need bones of their own;
- one line per joint: what turns, what holds it, what drives it, what covers it;
- for every large piece, **rounded or faceted**, and where it has a crisp edge (how to read it: [references/surfaces.md](references/surfaces.md));
- the torso in one paragraph: what chest, back, shoulders, neck and abdomen form together;
- contradictions and winners; what is invented, always including what no view shows;
- the finish, metal or matt, from the sheet (see "Finish" in [references/surfaces.md](references/surfaces.md));
- what comes out or unfolds in the sheet (extra arms, weapons, wings): its unfolded length and thickness beside the width and depth of the place that hides it. If it does not fit, folded or telescoped, tell the user now, before lids and wells are modelled for it.

Proportions and joints of bipeds, asymmetric and reverse-jointed machines: [references/bipeds.md](references/bipeds.md).

## 2. Blockout

1. In `mecha.json`: `height`, `authored_height` (the same, so that you write real metres), `joints`, `limbs`, `foot`, `clips.walk.contact` (about 0.755 of thigh + shin), `materials`, `compare`.
2. In `shape.py`: move the joints to their new places, then replace the armour with a few plain solids of the right size, colour and roundness. Trunk parts are written in world metres, limbs around their own
   joint, so new limb lengths move by themselves but a new hip height does not move the trunk. Go bottom up or top down, but one part at a time.
3. `forge.py build FOLDER --pictures`, look, `forge.py compare FOLDER`, look, `forge.py check FOLDER --only static,poses`. A build takes seconds; do many small rounds.
4. Shield, wide pauldron or anything else that hangs beside the upper arm: try the turns now, while it is a plain solid: `forge.py check FOLDER --only Turn_L90,Turn_R90,Turn_L180,Turn_R180,TurnWalk_L90,TurnWalk_R90,TurnWalk_L180,TurnWalk_R180`.
   Turns open the arms to about 40 degrees, more than most poses. If the elbow or the arm cuts it, hang it on a pin: "Shield on a pin" in [references/mechanics.md](references/mechanics.md).

`compare.views` pairs a crop with a pose and a camera. Cameras: `front`, `back`, `side` (seen from its left, it looks to the left of the picture), `sideR` (seen from its right, it looks to the right), `q` for three quarters.
If the sheet draws the right side but looking to the left, use `sideR` with `"mirror": true`, so that the sheet is flipped to match. Add cameras of your own for close-ups.
Read the third column: red is what the model lacks, blue what it has too much. The overlap number is only a hint; 0.6 to 0.75 is common for a good model of a painted sheet.

**Get a fresh eye.** You will see what you meant to build. Ask the agent `mechanimate:mecha-critic` for a review. Give it the absolute paths of the sheet, `renders/compare.png` and the stills, which render matches which view,
and the stage; not your reasons, choices or doubts. Fix everything high, and the medium that is cheap, then ask once more if much changed. The review is part of the stage, here and after the detail, not an extra for when there is time.
If you cannot start agents, tell the user so in plain words ("nobody but me has reviewed this"), do the review yourself with its
questions (`${CLAUDE_PLUGIN_ROOT}/agents/mecha-critic.md`), sheet first and then the renders, zone by zone, and write in the notes that it was your own.
Where the critic and the measurements disagree, measure again. Where it asks for something that contradicts a decision of the user, the user wins.

Expect a rough first round and two or three better ones. Done when silhouette, proportions, posture and colour areas are right in all views and the checks pass. It is not done because it is recognisable.

### The torso is one thing

Chest, back, shoulders, neck and abdomen are drawn as one body and usually modelled as five boxes: then the chest comes to a point, the back looks like a backpack and the neck disappears. Design them together:

1. Draw the outline of the whole trunk from the front, the side **and** the back before you write a part: width and depth at the collar, the widest place, the lower edge of the ribs, the abdomen and the belt.
2. Make chest and back from the same rings, one closed `form` or `hull` around the body, with colour areas painted on it. What is a separate thing in the drawing (a pack, a collar, a grille) comes on top, let into the body.
3. Set the shoulders so that their armour continues the line of the chest, and leave the neck in sight if the drawing shows it.
4. Give the abdomen the width and depth of the drawing: it is a solid with ribs or plates, not a spring between two balls.
5. Judge it at `q`, `side`, `back` and `bq` in the same round. A trunk that is right from the front only is not right.

## 3. Detail

Order: large armour, then joints, then small things. Most of the quality is in the first two.

- **Armour, rounded or faceted as the drawing has it**, decided piece by piece. A highlight that runs softly over a drawn plate means round; a line where the tone changes at once means an edge. Rounded: `form`, `wrap`, `dome`, `panel` on a `Surface`. Faceted: `loft`, `stack`, `hull`, `plate`.
  Do not make a round piece from many flat ones: the folds show at once. Do not round what is cut: it turns into soap. Colours that share one surface are painted on it (`paint`), not laid on as a second skin.
  How to choose and build them, with examples: [references/surfaces.md](references/surfaces.md).
- **Mechanics between the plates**: neck, waist, shoulders, elbows, hips, inner legs, knees, ankles. This is where models usually fail: the drawing has forks, discs and pistons, and the model a bare ball.
  Read [references/mechanics.md](references/mechanics.md); it has tested pieces to adapt.
- **Head.** It decides the character and is small on the sheet: enlarge it. If the drawing shows one shape, model one shape.
- **Hands** carry the scale. Compare their size with the forearm of the drawing.
- **Let in, not laid on.** Peaks, covers, exhausts and calf plates enter the body or share its surface; a piece that only lies on it was rejected as "stuck on". Large folded edges get a small rounding even on faceted armour.
- **Small things**: `stroke` for panel lines, `chips` and `wear` for edges, lights with `glow`. Few and where the sheet has them. Letters and emblems of other owners stay out.

### Zone by zone

A whole figure hides what a user sees at the first glance: the head in three pieces, a seam in a shield. So list the zones in `compare.zones`: head, neck, chest, back, abdomen, each different shoulder, elbow, hand, hip, knee, foot, and
whatever is special, in the views that show them. Then

```
forge.py compare FOLDER --zones                                every zone: the sheet beside the model, same angle, same size
forge.py compare FOLDER --zones head "knee side" --beside OLD  the same with an older copy of the machine in between
```

Three to six rounds are normal: change, `build`, look at the zones that you touched, fix. Then the critic with the stage "detail"; give it `renders/zones.png` too. Write one line per zone in `notes.md`:

```markdown
| Zone | Difference | Verdict |
|---|---|---|
| head side | horn a little thinner | low |
| back | pack stands off the body | HIGH, open |
```

**The look is not finished while a zone has a high difference**, even if every check passes: the checks watch joints and feet and know nothing of the drawing. What you cannot solve after honest tries goes to the user as unsolved, with its picture.

## 4. Joints in extreme poses

`check --only static,poses`, then look at `--pictures crouch:q crouch:side raised:front twist:q wide:front step:bq hands:bust`. The check does not report small rubs of neighbours, and it cannot say that a plate looks wrong.

When something cuts: reshape or shorten the armour, move a hinge, let a plate give way (`plates`), or move the pose to something the joint is meant to do (a forearm does not twist at the elbow). In that order. `same bone` tells that two parts of one bone stand inside each other: move one, or declare it in `overlaps` with the reason if one is meant to carry the other. If the picture shows no contact at a
ball joint, see the small traps in [references/bipeds.md](references/bipeds.md).
`limits` describe what the shapes allow. Raising one so that a failure disappears hides a defect that the player will see; the same goes for `accepted`. Show the user and let them decide.

### Once through the clips, before the look is shown

Armour that passes the poses can still cut in motion, and trimming it later changes a look that the user has approved. `build FOLDER` always makes the 14 clips; leave the numbers of `clips` at the standard walk of the template, with your `walk.contact`, and run the full `check FOLDER`, without `--only`. It takes seconds.

- `crossing`, `joint gap`, `joint drift` or `piston` in a clip: trim the shape as above, build and check again, then look at the zones that you touched and make new pictures: the user must see the trimmed armour.
- A cut that no trimming cures, because the construction is wrong (a shield fixed to the shoulder, for example), is solved **now**, also when it only shows in turns: later it would change a look that the user has approved.
- What a number of the walk would cure (hands that brush the hips, a sliding foot, a speed jump) goes in `notes.md` for the motion stage. If you cannot tell which it is, trim only what the drawing allows and note the rest.

This is a check of the armour, not motion work: do not tune, film or show these clips, and leave `6 Motion` at "not started". A machine whose motion was already approved keeps its own numbers here.

## 5. Show it, and stop

Write the status table first (`4 Look`: WAITING FOR APPROVAL). Send three quarters, front, side, back and the zones beside the sheet. Say in a few lines what is invented, which view won where they disagreed, what still differs,
what the critic said, what still cuts in the clips, and any limit that you raised. Ask one question: does it look right, or what should change? **Then end your turn.** Do not go on to posture or to tuning clips until they answer; the only exception is a run declared unattended
(see `mechanimate:new-mecha`). Record their words in the status table; after a yes, offer a new conversation as `mechanimate:new-mecha` describes under "The stages". Changing a shape after the motion is approved needs a new build and a full check, not a new approval of the motion.

If the user edited the `.blend` by hand, `build` stops to protect it. Ask which one is the truth before using `--from-blend` or `--discard-edit`.
