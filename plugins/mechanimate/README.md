# Mechanimate

From a concept sheet, or just an idea, to an original bipedal mecha that walks in Godot.

You bring a picture and one sentence. Claude measures the sheet, models the machine in Blender with a skeleton and visible joint mechanics, gives it posture and 14 clips (stand, walk, start, stop, turn), checks it, and makes a small Godot scene where
you drive it. You approve three things: the look, the motion and the game.

| Skill | What it does |
|---|---|
| `new-mecha` | Starts or continues the whole job; judges the sheet, its rights and what it lacks |
| `model-mecha` | Measures, proportions, armour, mechanics, comparison with the sheet |
| `animate-mecha` | Posture, weight and clips |
| `mecha-to-godot` | Playable scene, automatic tests, how it feels to drive |

The agent `mecha-critic` compares renders with the sheet and changes nothing. The agent `mecha-godot` runs the Godot tests and corrects driving numbers on Sonnet, a cheaper model; modelling, animation and the critic use the model of your session. Tested with Claude Opus 5.6 at medium effort on three complete machines; Sonnet 5.6 did the Godot stage of one of them, in its own session, before this agent existed. Other models are untested.
Once it is in Godot, a double click on `play.cmd` in the machine folder opens the game.
After you approve the look and the motion, Claude offers to go on in a new conversation, which costs less; `notes.md` in the machine folder carries the job over.

## Needs

Python 3, Blender 5.2, Godot 4.8 (standard version) and, only for videos, ffmpeg. The plugin installs none of them; `doctor` says what is missing.

## Install from a folder

The usual way is in the README of the repository. To use a downloaded copy, unpack it in a place where it can stay (the plugin loads from there) and give its folder, the one that holds `.claude-plugin`:

```powershell
claude plugin marketplace add "C:\path\to\mechanimate"
claude plugin install mechanimate@mechanimate --scope local --config godot_path="C:\path\to\Godot_console.exe"
```

To try it without installing: `claude --plugin-dir "C:\path\to\mechanimate\plugins\mechanimate"`.

## Version 1

Rounded and faceted armour, closed joints with drums, discs and real pistons, a solid waist, a comparison with the sheet zone by zone, and a stop at each approval.
Two legs, two arms, a head. No wheels or four legs, no shooting, jumping or running clip, no painted textures.

PolyForm Noncommercial 1.0.0, plus a permission to sell games and other works made with it if you credit it: see `LICENSE.md`. `LICENSE-THIRD-PARTY` covers a few helpers of the library adapted from another project.
