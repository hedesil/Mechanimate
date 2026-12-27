# Visible mechanics: waist, hips, inner legs, knees, ankles

Armour is the easy half. What makes a machine look engineered is what shows between the plates, and it is the first thing that gets lost:
a drawing has forks, discs, pipes and pistons at a joint, and the model ends up with a bare ball. Read this from the blockout on, or
when someone says that the joints look like balls, a toy or a mannequin.

Contents: [the rule](#the-rule) · [read the drawing](#read-the-drawing) · [helpers](#helpers) · [neck](#neck) · [waist](#waist) · [shoulders](#shoulders) · [elbows](#elbows) · [hips](#hips) · [inner legs](#inner-legs) · [knees](#knees) · [ankles](#ankles) · [check](#check)

## The rule

A part belongs to one bone, so nothing can stretch between two bones. Four ways to show a mechanism that crosses a joint:

1. **Around the axis.** Drums, discs, forks and rings centred on the joint turn without opening. Best for knees, elbows, ankles.
2. **A real piston.** `pistons` in `mecha.json` plus `telescope` in `shape.py`: a sleeve on one bone and a rod on the other, turned towards each other in every frame, in the clips and in the game.
   It can only double its length: near a joint that bends a lot, move its ends closer to the axis, or use way 3. `build` says the numbers when it does not fit.
3. **All on one side.** A `piston` with both ends on the same bone. It does not move, and nobody notices from a few metres.
4. **Into a sleeve.** A pipe fixed to one bone that ends deep inside a hollow of the other. Only where the turn is small (waist, neck).

The round surfaces that turn in each other stay: they close the gap in every pose. They are the inside of the joint, not its look. **At the distance of the game no bare ball should catch the eye.** So:

- a joint that bends one way (knee, elbow) is a `barrel` on the parent and a `saddle` on the child, not a ball and a cup;
- a joint that turns every way (shoulder, wrist, hip, ankle) keeps ball and cup, small, dark (`key='frame!'`) and under armour, a `gaiter` or discs;
- the trunk and the neck are solid: `core` between two `socket`s. Two balls with a stick between them look like a spring or a doll.

What goes around a cup starts at the radius of the ball + 0.11 m, plus 0.02 or more of air. Parts that meet in a joint may cross by up to 12 triangle pairs; others by none.

## Read the drawing

Enlarge every joint of the sheet (`sheet.py look --crop`) and write one line for each in `notes.md` before modelling:
what turns (disc, ball, hinge), what holds it (fork, bracket, collar), what drives it (piston, cable, belt), what covers it.
If the drawing only suggests dark clutter, pick one of each and mark it as invented. Two or three clear pieces read better than ten small ones.

## Helpers

All of them come with the library; `forge.py ref NAME` shows their arguments, what they do and an example. The examples use the names of the template (`J`, `R`, `L_THIGH`, `L_SHIN`, `G0`), which shows most of them at work, and were
built and checked on it. Sizes are for a 16 m machine; take yours from the sheet.

`piston`, `drum`, `wheel` and `telescope` paint small bright pieces with a material called `bronze`, which the template does not have. Add it to `materials` in
`mecha.json`, in the colour of the metal accents of the sheet: `"bronze": {"color": [0.30, 0.17, 0.08], "metallic": 0.6, "roughness": 0.4}`. For `wheel` and `telescope` you can name another one.

Only this one is not in the library; put it near the top of `shape.py` if you need it:

```python
def collar(P, c, ax, r, deg, key='frame', w=0.05):
    """Ring around a cup: r is the radius of its middle, deg the angle from the axis of the cup."""
    M, h, q = aimed(c, ax), r * cos(radians(deg)), r * sin(radians(deg))
    lathe(P[key], [(q - w, h - w), (q + w, h - w), (q + w, h + w), (q - w, h + w), (q - w, h - w)], M, 20)
```

## Neck

Drawings put structure here: struts, a collar, a throat plate. `wedge` makes a trapezoid between two edges. Add to `Neck`:

```python
wedge(P, 'metal', ((0.10, -0.46, 13.62), (0.26, -0.40, 13.62)), ((0.06, -0.34, 14.02), (0.18, -0.30, 14.02)), 0.08)       # two struts at the throat
wedge(P, 'metal', ((-0.26, -0.40, 13.62), (-0.10, -0.46, 13.62)), ((-0.18, -0.30, 14.02), (-0.06, -0.34, 14.02)), 0.08)
```

For a long or thick neck use `core` as in the waist. Struts that must reach the chest and move are `pistons` from `chest` to `head`.

## Waist

The template has a solid ribbed `core` on `spine` that turns in a `socket` of the pelvis and one of the chest, and one pair of pistons behind. Its width is what carries the machine: compare it with the drawing in front **and** side view before adding
anything. `waist` and `squash` make it wider or deeper, `R['spine']` and `R['chest']` set the ends. More pistons at the flanks:

```json
"flank_*": {"from": "pelvis", "at": [0.80, -0.10, 10.62], "to": "chest", "end": [0.78, -0.10, 11.95]}
```

```python
telescope('flank_*', 0.08, 0.5, 'metal', 'metal')                                    # after the part Waist
    lug(P, (0.80 * s, -0.10, 10.62), 0.12, 0.095, (0.74 * s, -0.10, 10.10))           # inside the loop of the pelvis that has the other lug
```

## Shoulders

Cover the ball from above and outside with the armour of the shoulder (`dome`, or faceted plates), and from below with rings that turn with the arm. Add to `Upper_Arm`, after its cup:

```python
gaiter(P, (0, 0, 0), R['arm'] + 0.12, (0.45, 0, -0.89), 28, 66)
```

### Shield on a pin

A shield or long plate beside the upper arm cuts it in turns, where the arm opens to about 40 degrees. Closing the arms at rest does not cure it. Let the plate hang on a pin over the shoulder, with a bone that always points at a place on the
upper arm: the arm then pushes it open, in the clips and in the game. That is one half of a piston of `pistons` without its cylinder. In `mecha.json`:

```json
"pistons": {"shield_*": {"from": "shoulder_*", "at": [2.80, 0, 13.98], "to": "upperarm_*", "end": [0, 0, -1.0]}}
```

`at` is the pin, `end` the place on the arm; further down opens the plate more. In `shape.py`, before `part('Shoulder', …)`, the pin and its bracket, and after it the shield:

```python
rod(P['metal!'], (2.80, -0.33, 13.98), (2.80, 0.33, 13.98), 0.055, 0.055, 6)
box(P['frame'], 2.74, 2.86, -0.12, 0.12, 13.50, 14.00, 0.03)
part('Shoulder', 'shoulder_*', P, True)
H = V(*DATA.pistons['shield_*']['at'])
P = Pal()
rows = [[(H.x + x - 0.10 * abs(q), w * q, z) for q in (-1, 0, 1)] for x, w, z in ((0.24, 0.45, H.z + 0.12), (0.80, 0.95, 13.05), (1.02, 0.95, 11.90), (1.00, 0.40, 10.80))]
panel(P, Surface(rows, out=(1, 0, 0.3)), 'accent', 0.12, fine=(4, 4), lining='frame')
for y in (-0.24, 0.24):
    box(P['frame'], H.x - 0.08, H.x + 0.34, y - 0.05, y + 0.05, H.z - 0.09, H.z + 0.10, 0.02)
for b in P.values():                                              # the bone leans at rest; without this the shield would lean with it
    b.transform(T(H) @ REST['shield_sleeve_L'].to_3x3().to_4x4().inverted() @ T(-H))
part('Shield', 'shield_sleeve_*', P, True)
joint('shield', 'shoulder_*', 'shield_sleeve_*', 0)
```

- The bones must end in `_sleeve_` and `_rod_` plus the side: the game finds them by these names. The rod bone stays without a part. For one side only, write `shield_sleeve_L` in both lines; the other side has bones and no plate.
- Leave air between the inside of the plate and the elbow at rest, about 0.2 m or more. The pin alone uses most of the 12 triangle pairs that a joint may cross, so `CLOSE` may name it.
- On the template this passes every check and the Godot tests; the same plate fixed to the shoulder fails 32.

## Elbows

In the template: drum, saddle, and a `wheel` at each end. For an elbow that the drawing covers, put a `dome` or `panel` on `forearm_*` behind it, and check `raised` and `twist`. An arm looks like a rolled-up sleeve when the armour ends in a round
hole with a ball in it: let the dark structure narrow towards the drum, and give the armour an edge with a direction, longer at one side.

## Hips

The ball stays on the pelvis. Around it: a housing that the neck of the ball comes out of, a disc that looks forwards, and ribs around the cup of the
thigh, so that ball and cup read as a bearing. Add to `Pelvis`, inside its loop over the sides:

```python
    c = V(*side('hip', s))
    stack(P['frame'], [(9.72, 0.52 * s, 0, 0.22, 0.44, 0.10), (10.00, 0.62 * s, 0, 0.30, 0.52, 0.12), (10.12, 0.62 * s, 0, 0.26, 0.46, 0.12)])
    drum(P, (0.50 * s, -0.40, 9.86), (0.50 * s, -0.66, 9.86), 0.22)
    piston(P, (0.36 * s, 0.46, 9.98), (0.30 * s, 0.40, 9.15), 0.085)
```

In the same place, give the balls of the hips `key='frame!'`.

Add to `Thigh`, after its cup. The disc turns with the thigh around the same centre, so it hides the outer half of the ball in every pose; a hip plate
goes outside it:

```python
for deg in (52, 70):
    collar(P, (0, 0, 0), (0.25, 0, -0.97), R['hip'] + 0.13, deg)
x = R['hip'] + 0.15
cheek(P, 1, x, 0.0, 0.40, -1.10, 0.28, th=0.10)
drum(P, (x + 0.06, 0, 0), (x + 0.22, 0, 0), 0.38)
box(P['frame'], 0.20, x + 0.08, -0.24, 0.24, -1.12, -0.90, 0.04)
```

## Inner legs

The inner side of a thigh is seen in every walking step and is usually left empty. Cut the armour open there or make it a separate plate that covers
front and outside only (the last number of `guard` moves it outwards), and put a pair of pistons on the dark core. Both ends are on the thigh. Replaces the shell of `Thigh`:

```python
shell(P['shell'], guard([(-0.80, 0.44, -0.56, 0.10, None), (-1.15, 0.52, -0.68, 0.16, None), (-2.45, 0.42, -0.54, 0.14, None), (-2.72, 0.38, -0.42, 0.10, None)], FLAT, 0.12), (0, -1, 0), 0.09)
shell(P['shell'], guard([(-1.00, 0.44, 0.58, 0.24, None), (-1.30, 0.50, 0.64, 0.26, None), (-2.20, 0.42, 0.54, 0.24, None), (-2.45, 0.32, 0.44, 0.22, None)], FLAT, 0.12), (0, 1, 0), 0.08)
for y in (-0.06, 0.16):
    piston(P, (-0.46, y, -0.98), (-0.42, y, -2.60), 0.095)
for z in (-1.02, -2.52):                                                            # brackets that carry both plates and the pistons
    box(P['frame'], -0.48, 0.48, -0.46, 0.44, z - 0.09, z + 0.09, 0.04)
```

## Knees

The template has the compact knee: `barrel` and two `wheel`s on the thigh, a `saddle` on the shin that goes far up in front and stays short behind, so that the shin can fold back. The knee cap is a `panel` on the shin. If the drawing has a fork, add to
`Thigh`, inside the loop of its wheels:

```python
    cheek(P, s, 0.46, -L_THIGH, 0.30, -L_THIGH + 1.00, 0.22)
```

Behind the shin, a piston that says what bends the knee. A real one between thigh and shin stretches to more than double in a crouch, so this one has both ends on the shin. Add to `Shin`:

```python
for s in (-1, 1):
    piston(P, (0.18 * s, 0.66, -0.96), (0.16 * s, 0.70, -2.95), 0.09)
box(P['frame'], -0.28, 0.28, 0.30, 0.74, -1.06, -0.88, 0.04)
box(P['frame'], -0.26, 0.26, 0.30, 0.78, -3.04, -2.86, 0.04)
```

## Ankles

The ball of the foot between two large discs, cheeks down to the sole, and a strut to the heel. The discs are the widest thing near the floor, so check
`walk.ankle_line` afterwards. Add to `Foot`:

```python
for s in (-1, 1):
    x = R['ankle'] + 0.14                                                           # outside the cup of the shin
    cheek(P, s, x, 0.0, 0.34, G0 + 0.30, 0.42, th=0.10)
    drum(P, ((x + 0.06) * s, 0, 0), ((x + 0.20) * s, 0, 0), 0.32)
    box(P['frame'], *sorted((0.30 * s, (x + 0.10) * s)), -0.40, 0.40, G0 + 0.14, G0 + 0.44, 0.05)
piston(P, (0, 0.46, G0 + 0.95), (0, 0.78, G0 + 0.45), 0.09)
box(P['frame'], -0.12, 0.12, 0.20, 0.56, G0 + 0.62, G0 + 1.00, 0.04)
```

## Check

`forge.py build FOLDER --pictures rest:hip rest:knee rest:ankle step:side crouch:q step:bq`, then `check --only static,poses`.

- Look at the inner side and at the back of the legs too (`step:bq`): the front hides most mistakes.
- `loose end`: a pipe stops in the air. Lengthen it into its neighbour or give it a bracket.
- `crossing` of neighbours at a disc: more air between disc and cup, or a smaller cheek. Between a pipe of the waist and the chest: move the pipe inwards.
- `same bone`: two parts of one bone stand inside each other. Move one, or declare it in `overlaps` if one is meant to carry the other.
- `piston`: the rod leaves its sleeve or hits the bottom in a clip. Move the ends closer to the joint.
- Compare each close-up with the same crop of the sheet. The question is not whether there is detail, but whether it is the detail of the drawing.
