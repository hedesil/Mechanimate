# Bipeds: proportions, joints and special cases

Contents: [first numbers](#first-numbers) · [where a joint goes](#where-a-joint-goes) · [plates and back parts](#plates-and-back-parts) · [different left and right](#different-left-and-right) · [reverse-jointed](#reverse-jointed-legs) · [hands](#hands-and-tools) · [small traps](#small-traps)

## First numbers

Take them from the sheet. These are the ranges of machines that were built and passed everything, to notice a slip of the ruler:

| | share of the height |
|---|---|
| hip joint | 0.50 to 0.61 |
| thigh + shin (hip joint to ankle, without the foot) | 0.42 to 0.54 |
| shin / thigh | 1.05 to 1.45 |
| ankle joint | 0.09 to 0.12 |
| upper arm, forearm | about 0.14 and 0.13 |

`thigh + shin` must be a little longer than the distance from hip to ankle in the rest pose, or `build` says the leg is overstretched. A rest pose with 15 to 20 degrees of knee looks alive; a straight one looks like a doll and
leaves nothing for the walk.

Leg check: distance hip to ankle = √(Δx² + Δy² + Δz²); aim for 0.98 to 0.99 of thigh + shin.

## Where a joint goes

- **Hip**: inside the body, not where the thigh armour begins. Wide hips are made with armour, narrow joints walk better.
- **Knee**: follows from hip, ankle, lengths and `knee_yaw`. Put the lengths right and look where it falls in the side view.
- **Ankle**: above the middle or the rear third of the sole. `foot.heel` is the back edge of the flat sole, `toe_hinge` the line where the foot bends. Machines with a raised heel in the drawing still need a sole that stands.
- **Shoulder** is where the shoulder block lifts, `upperarm` the ball of the arm. Distance between them: enough for the armour to rise without cutting the chest.
- **Waist**: `spine` just over the hips, `chest` under the rib cage. Between them stands the solid abdomen (`core`), and what shows of it is the gap that lets the trunk turn.
- Balls: as large as fits under the armour, but the smaller they are the easier they are to hide. Knees and elbows do not need one: see `barrel` and `saddle` in [mechanics.md](mechanics.md). Over 0.55 m use `segs=20` in ball and cup.

## Plates and back parts

Anything that must not follow the thigh or the trunk exactly gets its own bone in `bones`, a hinge (`joint(…, 0)`) and an entry in `plates` and `limits`. Example that works, for a 16 m machine:

```json
"bones": [{"name": "skirt_F", "parent": "pelvis", "at": [0, -1.0, 10.45], "aim": "down", "length": 2.4},
          {"name": "skirt_S_*", "parent": "pelvis", "at": [1.42, -0.35, 10.55], "aim": "down", "length": 2.0}],
"plates": {"skirt_F": {"with": "front", "gain": 0.8, "from": 16}, "skirt_S_*": {"with": "ball", "share": 0.92}}
```

Wings, boosters, antennas or a cape of plates move with the functions `back` and `back_follow` in `shape.py`. Things that unfold in the sheet can be modelled folded; opening them needs clips that version 1 does not make. Measure first whether they fit into their place.

## Different left and right

Common in sheets, and supported for shapes. Tested: another shoulder on each side, a tool instead of one hand, an antenna with its own bone on one side only; checks, clips and the game all pass.

- `part('Name', 'shoulder_*', P, True)` makes the left part and its mirror. Write `'shoulder_L'` and `'shoulder_R'` in two calls for different shapes. Keep what is equal (ball, cup, core) in a `_*` part.
- With `True` the part is written where it stands: left at +x, right at **−x**. Around the joint, outwards is +x for `_L` and −x for `_R`.
- `joint(…)` with `_*` expects both sides. If one side lacks the part, write the joint only for the other: `joint('fingers', 'hand_L', 'fingers_L', 0)`.
- A bone for one side: `{"name": "antenna_R", "at": [-0.45, …]}` with its real x. `back()` still returns the name without the side.
- **Not different**: joint positions, limb lengths, gait, posture and the numbers of `plates`. A machine with one longer arm is not possible; a bulkier one is. A very heavy side does not make it limp.
- In `compare`, a side view shows one side: `side` its left, `sideR` its right.

## Reverse-jointed legs

`"knee": "back"`. The section "Reverse-jointed legs" of `lib/README.md` lists what else changes (cup of the knee, `reach`, foot lift, crouch pose). First look closely at the drawing: many "bird legs" are normal legs with a long raised
foot; the joint that points backwards is then the ankle. The library has one knee and an ankle near the floor, so such a leg must be simplified. Say which of both you chose.

## Hands and tools

The template has a mitten hand (thumb fixed, four fingers on one bone). Separate fingers need `fingers`, `phalanges` and `thumb` in `hand`; worth it when the sheet shows the hand large. A weapon in the hand is a part on `hand_L` or `hand_R`, or another model;
keep it short or close to the arm, since the arms swing. It counts for the checks: a long one cuts the leg or the floor.

## Small traps

- **The first blockout comes out thin.** Joints get measured and the thickness of the parts gets guessed. Measure widths and depths too (shoulder block, thigh, calf, forearm, foot), and compare `width/height` of the sheet and the model in the
  output of `compare`: a difference over 0.03 means arms or legs too close to the body, or parts too thin.
- **`crossing` at a ball joint although the picture shows nothing**: the edge of the cup meets the neck of the ball. Take 8 to 12 degrees off the angle of the cup, or turn the neck away from the movement. The angles of the template (74 to 78) suit
  its own sizes; ankles and hips that bend far often need 62 to 68.
- A bracket that passes over the hip must clear the cup: ball radius + 0.11 m around the centre, in every pose of the thigh.
- Brackets inside a limb must not poke through the armour: small dark spots on a pale plate in the renders.
- `glow` over about 1 washes saturated colours out: orange turns yellow. For a deep colour use `glow` 0.8 to 1.2.

- `piston` and `drum` use a material `bronze`: add it to `materials` or the build stops.
- Barrels, antennas and blades made with `rod` or `tube` count as pipes and fail as `loose end`. Make them with `lathe`, `loft` or `stack`.
- Colours are linear, not the values of a colour picker: linear = (value / 255) ^ 2.2. Dark parts under 0.03 lose all shape.
- The top of the part `crown` must be exactly at `height`.
- Moving `pelvis` or `chest` in `mecha.json` does not move trunk shapes with fixed heights; write them relative to `J['chest'][2]` if you expect to change them.
- `poses` are written in metres of the template. With other leg lengths scale their `at`, `dz` and `dy`, or the feet will not be reached.
