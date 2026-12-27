---
name: new-mecha
description: Makes an original mecha, giant robot or bipedal walking machine in 3D, from a concept sheet, a drawing or just an idea, all the way to a jointed Blender model that walks in Godot. Use it whenever someone wants a mecha, robot, exosuit or walker built, modelled, planned or continued ("make this mecha in 3D", "quiero este robot en mi juego", "pásame este mecha a 3D", "seguimos con el mecha"), shares a sheet of one, asks whether a sheet is good enough or may be used, or wants a prompt for a new sheet, even if they never mention Blender, Godot or this plugin. Not for cars or aircraft, organic characters and creatures, or 2D sprites and pixel art.
argument-hint: "[picture or idea] [name]"
---

# From a sheet to a mecha that walks

You run the whole job: a machine folder with numbers and shapes, a checked `.glb`, and a Godot scene where the user drives it.
You decide proportions, shapes, which drawing wins and how it stands. The library guarantees the skeleton, planted feet, clips, checks and export.
So spend your effort on looking and judging, not on inventing rigging or walk cycles.

Assume that the user is not technical. Speak their language, in short messages with pictures. Files stay in English unless their project says otherwise.
They should need nothing more than one sentence and a picture; ask only for what blocks you.
A list of design questions (which shoulder, what kind of head, how the knees bend) hands your job back to them. Decide, say what you decided in a line or two, and let them object.
Two questions in one message is plenty; what `doctor` or the project folder can answer is not a question for them.

## Where are we?

Look for `mechas/*/notes.md` in the project first. If this machine already has a folder, read its `notes.md` (status table at the top, then "For the next session") and look at the pictures of the approved state that it names, and
continue from there: the folder is the memory of the job, not the chat. `report.json` and `shape.py` are long; read only the part that you need (`forge.py shape FOLDER` gives an index, with a name that part). If the request is only one step, go straight to it:

| The user says | Go to |
|---|---|
| "make this", "is this sheet enough?", "I have an idea" | stage 1 |
| "it doesn't look like the drawing", "the joints look like balls", "it should be rounder", "bigger shoulders" | `mechanimate:model-mecha` |
| "make it walk", "the knees look too bent", "it looks heavy, tired, stiff" | `mechanimate:animate-mecha` |
| "put it in Godot", "I want to drive it", "the feet slide in the game" | `mechanimate:mecha-to-godot` |

## What version 1 can make

Say it early, before the user falls in love with something that will not come out, and offer the nearest thing that works.
What is not in this list stays out of the plan. Firing or jumping written later as game code is possible, but it is another job, after the machine walks and only if they ask; do not slip it into a stage.

- Two legs with one knee each (pointing forwards, or backwards like a bird), two arms, a head. No wheels, tracks, four legs, extra arms, and some part must serve as head (a cockpit or a sensor block will do).
- Extra arms, weapons that come out, wings that open: the sheet may show them, the plugin does not make them. Say at stage 1 that they are custom work after the game is approved. Ask two things, because they are not the same: does it **come out** only while the machine stands,
  and may the machine **move** while it is out? Then measure in stage 2 whether it fits into its place.
- 14 clips: standing, walking, starting, stopping, turning. No shooting, sword fighting, grabbing, jumping, running clip or facial animation.
- A sword, gun or shield can be a fixed part of a hand or arm, or a separate static model. It will not be used.
- Really tried: 9 to 16.4 m tall, thigh plus shin 0.42 to 0.54 of the height. That is from the hip joint to the ankle, without the foot; measured down to the floor
  it is about 0.50 to 0.60, so do not call normal legs too long. Outside that it may work; say that nobody has tried it. For a robot of human size, offer
  to build it at 9 m or more and scale the finished `.glb` for show; the steps and the game would need other numbers.
- Left and right may be different in shape and armour. Both sides share joints, lengths and gait.
- Flat colours and modelled detail; no painted textures. Godot 4 is the only engine with a ready scene; other engines can import the `.glb`.

## Before starting: the tools

```
python "${CLAUDE_PLUGIN_ROOT}/scripts/forge.py" doctor
```

On Windows, if `python` is missing, try `py -3`; elsewhere `python3`. The user may have given these places in the plugin settings:

- Blender: `${user_config.blender_path}`
- Godot: `${user_config.godot_path}`

If a line shows a real path, add `--blender "PATH"` or `--godot "PATH"`. If it is empty or shows a placeholder, leave the option out; `doctor` looks in the usual places.
Blender is needed from stage 3, Godot from the end of stage 6 (its tests) and for stage 7, ffmpeg only for videos. `doctor` cannot find a Godot that was only unzipped somewhere: ask whether they have it and where before you say that it is not installed. If something is missing, tell the user where to get it
(`doctor` prints it) and do not install it yourself: it is their computer. Meanwhile do what needs no tool: stages 1 and 2.
If you have no shell at all, say so, and deliver those two stages as text.

Nothing in this job costs money or leaves the computer. If you ever want something that does (an image service, an upload, a push), ask first.

## The stages

The user approves three: the look, the motion, the game. Everything else you check yourself and move on, telling them in a line. More questions than that make
someone who is not technical decide things they cannot judge; fewer, and they get a finished machine they never wanted.

**An approval is a stop.** Record the stage as waiting, send the pictures with one question, and end your turn there. No next stage "in the meantime": clips made for a look that changes are thrown away, and a user who finds the walk
already done feels that nobody asked. Two checks look ahead on purpose and are not a next stage: the standard clips in stage 4 and the Godot tests in stage 6. They find defects while the shape or the walk can still change; nothing of them is tuned for its own sake or shown. The next stage starts when they have answered. "Make it all the way to the game" in the first message is the goal, not an answer to a picture that did not exist yet.

**After the yes to the look (4) and to the motion (6), offer a new conversation.** By then this one is long, and every further step reads all of it again; the next stage needs the folder and `notes.md`, not the chat. In this order:

1. Record the user's words and bring `notes.md` up to date, with the section "For the next session" below. Read it once as somebody who was not here: could you go on from it alone? What is only in the chat gets lost, so write it down now.
2. Say in two lines that the next stage is cheaper in a new conversation and loses nothing, and give the sentence to paste there, in their language, with the name: "Seguimos con el mecha NAME: aspecto aprobado, toca el movimiento." If the app lets you open that conversation for them, offer that.
3. End your turn. If they prefer to stay, or already said "go on here", go on here and do not offer it again for this stage.

Offer it only after the yes, never while changes are open: corrections belong where the pictures were discussed. Not in unattended runs.

**1. Sheet.** Read [references/sheet.md](references/sheet.md). Where does the picture come from, may it be used, and does it show enough? Pick a name (letters, digits, `-`).

**2. Measurements.** With `mechanimate:model-mecha`: scale of each view, parts, joints and axes, contradictions and which view wins, what is invented. Goes into `notes.md`.

**3. Blockout.** Same skill. Proportions, joints and simple shapes, reviewed by the agent `mechanimate:mecha-critic`. Fix what it finds before any detail: a wrong
proportion costs minutes now and hours later.

**4. Detail.** Same skill. Armour, colours, the mechanics between the plates, compared with the sheet zone by zone and reviewed by the critic again. Then the full `check` once with the standard walk, so that armour that cuts in motion is trimmed now. **Stop: the user approves the look**, from three quarters, front,
side, back and the zones beside the sheet, with what you invented and what still differs.

**5. Joints.** Extreme poses: `check --only static,poses` and pictures of `crouch`, `raised`, `twist`, `wide`. Look for armour that cuts or opens.

**6. Posture and clips.** With `mechanimate:animate-mecha`. All checks pass, `export`, then the Godot tests once (without Godot, skip them and say so). **Stop: the user approves the motion**, from the video or a contact sheet.

**7. Godot.** With `mechanimate:mecha-to-godot`. Tests, then **stop: the user plays it** and tells you how it feels.

**8. Lessons.** What was harder than it should be, what the instructions got wrong, which number you would start with next time. Write it at the end of `notes.md` as a proposal for the
plugin and show it. Do not change the plugin yourself: a lesson from one machine may be wrong for the next, and the user decides.

## The folder

Work in the user's current project, in `mechas/<name>/` unless they or their project say otherwise. Never inside the plugin: an update would delete it.
Copy the sheet into the folder as `sheet.png` (or its own extension; `compare.sheet` names it) only if the user may use it there. A picture that belongs to someone else
stays where their project keeps private references, and out of version control.

`forge.py new mechas/<name>` makes the folder with a plain biped that already passes every check. Always start from it and keep it passing as you change it:
then you know that whatever fails is what you just did.

## Remember the job outside the chat

Long jobs lose their chat history. Keep this at the top of `notes.md`, and update it when a stage ends, **before** you show or ask anything:

```markdown
## Status

| Stage | State | Date | What was decided, or what is missing |
|---|---|---|---|
| 1 Sheet | done | 2030-01-15 | own drawing, front + side, 14 m |
| 2 Measurements | done | … | … |
| 3 Blockout | done | … | reviewed by the critic: shoulders too narrow, fixed |
| 4 Look | WAITING FOR APPROVAL | … | pictures in renders/, rest-q.png |
| 5 Joints | not started | | |
| 6 Motion | not started | | |
| 7 Game | not started | | |
| 8 Lessons | not started | | |

Next step: …

## For the next session

- What the user wants and likes, in their words; what they rejected.
- Decisions that must not be undone, and why (which view won, what was invented, which numbers were chosen on purpose).
- What was tried and did not work.
- What is still open: low differences, CLOSE lines of `check`, notes for the motion.
- Commands that work here: the Python name, the paths of Blender and Godot.
- Which pictures show the approved state.
```

Rewrite that section at each approval instead of adding to it; 30 lines are enough.

An approval is recorded with the words of the user. `export` only says that the checks passed; it is never an approval of the look or the motion.

**Unattended runs only.** If the user or the environment said beforehand that nobody will answer ("do it all, I will look tomorrow", a scheduled run), do not stop at the approvals. A user who is slow to answer, or a question left open, is not that: the turn ends and the job waits. Write `NOT APPROVED, went on without an answer` in the table, choose the most
sensible default, continue, and list the open approvals first in your final message. Rights are the exception: without a clear answer, go on only with an original design of your own, not with a doubtful picture.

## Honesty

- Look at every picture you make before showing it. A machine has passed all checks and still walked badly.
- Say what is invented, what differs from the sheet and what was not tested.
- Do not loosen a limit, add to `accepted` or edit the library to make something pass. They exist because each of those defects was once seen in the game. If a machine truly needs an exception, show the
  defect to the user and let them decide. Any limit of this machine that you did raise goes in the final message with the old and the new number, also when somebody in the chat allowed it: they may not know what it hides.
- Passing checks say that nothing opens, cuts or slides. They say nothing about the look; do not offer the number of passed checks as a sign that it resembles the drawing.
- If you are stuck after three honest attempts at the same problem, show it and offer two ways out.

Details of commands, `mecha.json` and `shape.py`: `forge.py ref` lists the sections of `${CLAUDE_PLUGIN_ROOT}/lib/README.md`, and `forge.py ref "SECTION"` shows one.
