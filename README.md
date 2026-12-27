# Mechanimate

**From a concept sheet to a machine that moves.** For now, original bipedal mechas that walk in Godot. A plugin for [Claude Code](https://code.claude.com). Beta: bipeds only, tested on Windows.

![BASTION walking](docs/bastion-walk.gif)

You bring a picture and one sentence. Claude measures the sheet, models the machine in Blender with a skeleton and visible joint mechanics, gives it posture and 14 clips (stand, walk, start, stop, turn), checks it, and makes a small Godot scene where you drive it. You approve three things: the look, the motion and the game.

| The sheet | The model |
|---|---|
| ![Concept sheet of BASTION](docs/bastion-sheet.png) | ![BASTION in Blender](docs/bastion.png) |

BASTION, 11 m, was made with an early version of this plugin (0.2.0) from the sheet on the left. [Video of its turns, starts and stops](docs/bastion-moves.mp4).

![BASTION in the Godot scene](docs/bastion-godot.png)

## Needs

| Program | Version | For |
|---|---|---|
| Claude Code | a recent one | everything |
| Python | 3 | everything |
| Blender | 5.2 | model and clips |
| Godot | 4.8, standard, not .NET | the playable scene |
| ffmpeg | any | only videos |

The plugin installs none of them.

## What is AI and what is not

| Claude (AI) | Scripts (no AI) |
|---|---|
| Reads the concept sheet and estimates its proportions | Build the Blender model, skeleton and joints from those files |
| Writes two files: `mecha.json` (measurements, posture, motion settings) and `shape.py` (the shapes) | Generate the 14 clips from the motion settings |
| Looks at the renders, compares them with the sheet and corrects | Measure the machine and block the export if a check fails |
| Adds custom parts or mechanics when a design needs them | Export the `.glb`, create the Godot scene and test it |

No image-to-3D model is involved: the machine is readable code and numbers that you can edit by hand. Once those files exist, you can rebuild the machine without Claude, and the same files with the same program versions should give the same machine. Asking Claude twice for the same sheet will give two different machines.

You decide what is good: the look, the motion and the game all wait for your approval.

## Models, conversations and cost

The only AI the plugin uses is Claude, through your own Claude Code: no other AI service and no extra API keys. The concept sheet is yours and can come from anywhere; the one of BASTION was made in ChatGPT with GPT-6.2 Sol at medium effort.

- **Tested with:** Claude Opus 5.6 at medium effort for modelling, animation and reviews, on three complete machines. Claude Sonnet 5.6 did the Godot stage of one of them. Other models are untested.
- **Your conversation** does the modelling and the animation, with the model you have chosen.
- **`mecha-critic`** is a subagent that compares the renders with the sheet without knowing how the machine was made. It uses the model of your conversation.
- **`mecha-godot`** is a subagent that runs the Godot tests and adjusts the driving. It always uses Sonnet, to spend less. It is new and has not yet been used on a complete machine.
- **New conversations:** after you approve the look, and again after the motion, Claude offers to go on in a new one, which costs less. The machine's `notes.md` carries the job over.

**It is not cheap.** Opus is a large model, and a whole machine takes several conversations and a good part of a Claude plan. The plugin is tuned to spend less where quality does not suffer: scripts do the repeated work, Claude reads the library in small pieces, and the Godot stage goes to a cheaper model. What you get at the end is a finished mecha, walking in a Godot scene and under your control.

## Install

In a terminal opened in your project:

```
claude plugin marketplace add hedesil/mechanimate
claude plugin install mechanimate@mechanimate --scope local --config godot_path="C:\path\to\Godot_console.exe"
```

`--scope local` turns it on for that project only. Add `--config blender_path="…"` if Blender is not in its usual place. Start a new session afterwards; open sessions do not see it.

To remove it: `claude plugin uninstall mechanimate@mechanimate --scope local`, then `claude plugin marketplace remove mechanimate`.

## Use

Put your sheet in the project and say what you want, in any language:

> This is my robot, `sheet.png`. It is 12 m tall. Make it in 3D and let me drive it.

Front, side and back views at the same scale work best. Without a sheet, describe the idea and Claude helps you get one. The machine must be your own design or one you have the rights to; the plugin will not copy existing works.

What it does in each stage: [plugins/mechanimate/README.md](plugins/mechanimate/README.md). The library behind it: [lib/README.md](plugins/mechanimate/lib/README.md).

## Limits of the beta

- Two legs, two arms, a head. No wheels, four legs, shooting, jumping or running clip, and no painted textures.
- Tested on Windows. The launchers for macOS and Linux (`play.command`, `play.sh`) are written but untested.
- Few machines have been made with it so far. Reports with the sheet, a picture and the output of `check` help most.

## Licence

By [Hedesil](https://github.com/hedesil).

- **Your machines are for your projects, paid ones included.** You can sell a game, a video or a print with machines made with Mechanimate, if you credit it: "Made with Mechanimate by Hedesil (https://github.com/hedesil/Mechanimate)".
- **The plugin itself is not for sale.** You can use, change and share it for noncommercial purposes, keeping the notice with the author's name. For any other commercial use, ask first.

The full terms are in [LICENSE.md](LICENSE.md): PolyForm Noncommercial 1.0.0 with an additional permission.

A few helpers are adapted from [AnyMachine](https://github.com/apekshik/anymachine), which is MIT: see [LICENSE-THIRD-PARTY](plugins/mechanimate/LICENSE-THIRD-PARTY).
