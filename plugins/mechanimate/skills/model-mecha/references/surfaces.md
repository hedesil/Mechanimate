# Surfaces: rounded, faceted, and colours that follow them

Contents: [choose](#choose) · [rounded pieces](#rounded-pieces) · [paint](#paint) · [finish](#finish) · [faceted pieces](#faceted-pieces) · [traps](#traps) · [triangles](#triangles)

## Choose

Enlarge the piece and look at its light and its outline, in every view that shows it.

| In the drawing | Make it |
|---|---|
| the outline bends evenly, the shadow has a soft edge | rounded |
| the outline bends evenly, but one line crosses the piece and the tone jumps there | rounded with one crisp edge (`ridges`, `folds`) |
| straight outlines that meet in corners, every field with one flat tone | faceted |
| flat fields with small rounded corners | faceted; the bevel does the rest |
| rounded in one view, faceted in another | the larger, clearer view wins; write it in the notes |

Most machines mix both. A round shoulder on a faceted chest is a decision of the drawing; a round shoulder made of twelve flats is a mistake of the model.

## Rounded pieces

| Shape | Function |
|---|---|
| trunk, calf, forearm, horn, pod: closed solids | `form` through a few rings (`oval`, or your own of equal length) |
| gauntlet, cuff, collar: hollow and open at the ends | `wrap` |
| shoulder cap, hatch, knee cap | `dome` (`hem` makes one side hang lower) |
| shield, helmet, chest front, skirt: a plate with a free outline | `Surface` + `panel` |
| turned pieces | `lathe` with a profile from `curve_through` |

Few points, well placed, give a cleaner curve than many: the function rounds between them. Add a ring only where the drawing changes its curve.
A piece that crosses the middle is **one** surface: write the left half and let `whole` make both, or a seam shows in the light.

```python
half = [[(0, -1.10, 1.6), (0.7, -0.95, 1.6), (1.2, -0.45, 1.5)], [(0, -1.30, 0.8), (0.8, -1.10, 0.8), (1.4, -0.50, 0.8)], [(0, -1.05, 0.0), (0.6, -0.90, 0.0), (1.1, -0.40, 0.1)]]
S = Surface(whole(half), out=(0, -1, 0))                       # columns 0 to 4 (2 is the middle), rows 0 to 2 from the top
panel(P, S, 'shell', 0.08, border=('accent', 0.07, 0.02), lining='frame')
```

## Paint

`paint=[(material, polygon in (u, v), lift)]` changes the colour exactly along the polygon while the surface below stays the same, so the light runs over both colours. `lift` raises a trim or sinks a slit by a few centimetres.
`twice` mirrors a polygon to the other half; `S.band(path, d)` makes a stripe of constant width; `S.offset(path, d)` moves a line to its right. For solids, `form` and `hull` take `paint(row, column)`, and `tint` recolours faces by place.

## Finish

Decide it from the sheet and write it in `notes.md`: metal shows small hard lights, bare edges and dark lines between plates; matt armour has broad soft light. Both have been approved, so ask when the sheet does not say. The template is matt, so a machine that should be metal
and keeps its numbers looks like modelling clay. Start for painted metal:

- armour `metallic` 0.55, `roughness` 0.47. At 0.36 it looked like car paint.
- bare metal at the edges: a paler material with `metallic` 0.85, `roughness` 0.38, and `"wear": {"green": "green_edge"}`; the bevels of `green` then carry it.
- panel lines with `stroke` in a dark material, on the large plates; few `chips`.
- dark frame `metallic` 0.85, `roughness` 0.42.

For matt armour: `metallic` 0 to 0.05, `roughness` 0.55 to 0.62.

## Faceted pieces

`loft`, `stack`, `octo`, `plate`, `hull` keep every face flat. Put the edges where the drawing has them and nowhere else. `P['name']` bevels the edges, `P['name!']` leaves them sharp, `P['name~']` shades smooth, `P['name~!']` both.

## Traps

- `out` of a `Surface` is judged at the middle of the grid. For a helmet that is the top: use `(0, -1, -1)` or whatever points away from the inside there. A plate that looks dark or shows its lining outside has it the wrong way round.
- The rings of `form` go from bottom to top and need the same number of points, starting at the same side.
- A hard outline against the light on a round piece means too few steps: raise `fine`, `along_` or `around` for that piece only.
- A thin plate over a round body needs the same curve as the body plus its distance; otherwise one shows through the other. `same bone` and the zones find it.

## Triangles

A machine with rounded armour ends at about 60 000 to 100 000 triangles; the plain template has 37 000. Give the resolution to what is large and round in the picture, and let bolts, pins and hidden drums stay coarse. `build` prints the number: tell it to the user when it
grows by more than half.
