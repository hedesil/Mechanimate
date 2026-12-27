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

The plugin installs none of them. A whole machine is a long job of several conversations and uses a good part of a Claude plan.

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

By [Hedesil](https://github.com/hedesil). Free to use, change and share for noncommercial purposes, keeping the notice with the author's name: [PolyForm Noncommercial 1.0.0](LICENSE.md). For commercial use, ask first.

A few helpers are adapted from [AnyMachine](https://github.com/apekshik/anymachine), which is MIT: see [LICENSE-THIRD-PARTY](plugins/mechanimate/LICENSE-THIRD-PARTY).
