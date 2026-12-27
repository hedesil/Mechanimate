# A mecha in someone's own Godot project

## Only the model

Enough for a cutscene, an enemy with its own code, or a look at it.

1. Copy `NAME.glb` (the exported one, not the draft) into the project.
2. In the import settings of the file: 24 fps, trimming on, and in the advanced settings select the `AnimationPlayer` and switch its **optimizer off**. It is the one setting that matters: with it on, planted feet drift. Equivalent in `project.godot`, for all scenes
   imported from then on:

   ```ini
   [importer_defaults]

   scene={
   "_subresources": {"nodes": {"PATH:AnimationPlayer": {"optimizer/enabled": false}}},
   "animation/fps": 24,
   "animation/import": true,
   "animation/trimming": true,
   "meshes/ensure_tangents": false
   }
   ```

   If the project already has `importer_defaults`, merge them; do not replace them, since the user's other models depend on them.
3. The model looks towards +Z. Set `Idle` and `Walk` to loop.
4. `Walk` is in place: move the body by `C / 0.62` metres per cycle, where `C` is the `contact` of `machine.json`, or the feet slide. The other clips carry their travel and turn in the bone `root`: use root motion, track `gear_rig/Skeleton3D:root`.

## With its controls

What to copy from the project that `forge.py godot FOLDER` made (`FOLDER/godot`), with the same paths, because the scripts name them:

- `machine/` (the `.glb` and `machine.json`)
- `scripts/machine.gd`, `scripts/gear.gd`, `scripts/gear_clips.gd`, and `scenes/gear.tscn`
- `scripts/camera_rig.gd` if they want the camera; `scenes/main.tscn` shows how it is connected
- from `project.godot`: the import defaults above, and the actions of `[input]`: `move_forward move_back move_left move_right fast`, for the camera also `look_* zoom_in zoom_out camera_mode camera_step_* release_mouse`, and `toggle_wings`, `reset`

Before copying, look whether the project already has files, actions or physics layers with those names, and tell the user what you will add. `gear.tscn` is on layer 3 and collides with 1 (ground) and 2 (buildings). Physics interpolation is on in the original
project and 60 physics steps per second were tested. The controller expects flat ground.

This way of copying has not been tested as thoroughly as the project of the command: open the scene, walk, stop and turn, and compare the feet with the original one. For an engine other than Godot only the first part applies, in its own terms:
no key reduction, 24 fps, root motion on `root`; it has not been tried.
