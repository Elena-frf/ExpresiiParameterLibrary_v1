# Expresii Parameter Library

This project prepares controlled XST variations for a single synthetic baseline stroke. It does not modify, copy, or move any file under `C:\Users\rf2882\Desktop\Cloudia`.

## Local inspection

- The workspace was empty before this project was created.
- `C:\Users\rf2882\Desktop\Cloudia` contains 14 `.XST` files. They were inspected read-only.
- Expresii is installed at `C:\Program Files (x86)\Expresii x64\X.exe`. Its splash screen identifies the running release as `2026.11.19` x64. Windows executable metadata separately reports the generic file/product version `1.0.0.0`.
- No matching prior XST conversation was found in the accessible local session history.

## Official references

- [XST file format (Amami repository)](https://github.com/expresii-paint/Amami/blob/main/ExpresiiStrokeFileFormatDescription.txt)
- [Official Amami implementation (`Amami.html`)](https://github.com/expresii-paint/Amami/blob/main/Amami.html)
- [Expresii User Guide](https://www.expresii.com/userguide.html)
- [Expresii Update Log](https://www.expresii.com/update-log.html)
- [Official Amami Inker README](https://github.com/expresii-paint/Amami)
- [Official XST Editor README](https://github.com/expresii-paint/XSTeditor)
- [Official Stroke API introduction](https://www.expresii.com/blog/stroke-api-server-amami-inker-web-app)

The parameter catalog in `parameters.json` distinguishes the documented meaning of a field from a confirmed usable range. The pressure sweep uses limits observed in Cloudia; the documented software range is tracked separately.

## Parameters in this first version

Numeric parameter groups use documented meanings and separately recorded range provenance. The requested categorical preset comparison uses user-confirmed local UI names; preset selection is not encoded in XST:

| Parameter | XST field | Unit | Official range | Treatment |
|---|---|---|---|---|
| Brush size | `B` | Canvas units | Not stated; user reports local UI 0–7 | Eight integer levels 0–7; level 05 (size 4) is the baseline. The user confirms size 0 draws. |
| Wetness | `w` | Amami wetness level 1–12; XST stores normalized `w` | XST `w`: 0.01–1.00 | 12 library levels; level 02 is the group baseline (`w` 0.058). |
| Scratchiness | `i` | Normalized XST value | 0.0–1.0 | Five levels; level 03 is baseline (0.5). |
| Pressure | Seventh value in each `s` node | Normalized contact pressure | 0.0–1.0 | Five levels; all contact nodes within a stroke share one pressure. Pen-up nodes remain 0; level 03 is baseline. |
| Preset | Expresii UI selection | Preset name | Categorical | Four user-confirmed values in the recorded order; each uses the shared baseline trajectory with recorded brush settings applied when rendering. |

Wetness entry `value` runs from 1 to 12 and `xst_value` gives the sample's normalized `w` command. The library uses 0.044, 0.058, 0.067, 0.095, 0.135, 0.27, 0.48, 0.55, 0.64, 0.72, 0.85, and 1.00. The lower bound of this sweep was selected by trial to exclude conditions with visibly interrupted strokes. The original Amami mapping remains in `parameters.json` as `amami_xst_values`.

`B` (brush size) has an officially documented meaning and canvas-unit value, but no official minimum/maximum. The user reports that the local Expresii UI shows 0–7 and confirms size 0 draws; this project uses that user-provided interval, not an official published range. The eight levels are `0, 1, 2, 3, 4, 5, 6, 7`. Level 05 (size 4) is the shared baseline. Size 0 remains in the sweep as a boundary condition. The official format document's approximate default is ~4.

Pitch and Roll each sweep 11 target angles from -75 to +75 degrees in 15-degree increments. Both endpoints were observed in the Cloudia contact nodes. Amami documents the same generation cap. Turn stays fixed at 10 degrees. Pitch varies with Roll fixed at -73 degrees. Roll varies with Pitch fixed at 29 degrees.

Percentages are progress along the X span of the shared trajectory. Pitch ramps linearly from the shared baseline at 0% to the target at 50%, then returns linearly to the baseline at 100%. Roll ramps to the target from 16% to 34%, holds from 34% to 66%, and returns to the baseline from 66% to 84%. Each group displays the shared baseline as a separate tile.

Color loading `l` is documented as indexed RGBA gradient stops. It is not treated as an independent “color density” parameter: changing its channels would change the actual color/gradient, not isolate wetness or pigment concentration. It is therefore not included as a parameter group. The observed legacy Cloudia lines also omit alpha, while the current format reference specifies RGBA; those files are not used as generated input.

### Preset comparison and other native-UI settings

First Try, Fine, All Purpose, and Large use the same test trajectory with the brush settings recorded in `preset.XST`. First Try is the reference for the preset group. The numeric groups use the synthetic baseline values.

| Preset | B | w | i | f |
|---|---|---|---|---|
| First Try | 4 | 0.19 | 1 | absent |
| Fine | 3 | 0.19 | 0 | 0.5 |
| All Purpose | 4 | 0.19 | 0.5 | 0.5 |
| Large | 2 | 0.19 | 1 | 1 |

`preset2.XST` corroborates the size sequence and records different starting wetness and scratchiness. In that recording Large retains the preceding `i 0.5` and `f 0.5`. The library uses the complete first recording consistently. The meaning of `f` is unconfirmed. First Try omits it in both recordings, so select First Try in Expresii before capturing that sample to establish its native starting state.

The published XST v0.8 description does not name `Spread` or `Stiffness`, but the supplied `controls.XST` demonstrates that the native recorder writes additional commands beyond that description. The file contains `T`, `w`, `C`, `B`, `i`, `L`, `e`, `k`, `a`, `b`, `f`, and `s`; the official XST Editor source recognizes `T`, `w`, `C`, `B`, `e`, `k`, and `i` as scalar commands, labels only `T` as time, `w` as wetness, `B` as brush size, and `i` as scratch/ink, and preserves `f` as an unknown command. This proves some control data is recorded, but does not establish which command corresponds to Spread or Stiffness. Their proposed `0, 0.5, 1` values are recorded in `parameters.json` as candidate UI test points, not confirmed XST ranges; the groups remain `range_pending` until the command mapping is verified.

The baseline X/Y path is a shallow S-curve from (-5, 0) to (4.4, 0), with 193 evenly spaced contact samples along X and two pen-up nodes. The entire stroke uses the same side-brush orientation, with pitch 29 degrees, roll -73 degrees, and turn 10 degrees. All contact nodes share the same Z and orientation sequence across the numeric groups. The synthetic base stroke uses fixed paper/background color and loading stops so those fields cannot drift between generated levels. Keep paper material and layer selection fixed for all renders. Keep the brush preset fixed for every other group; the preset group varies the recorded brush settings.

### Shared control

Every numeric group uses `strokes/baseline.xst` as its control and changes only its target parameter. The shared settings are `B 4`, `w 0.058`, `i 0.5`, and contact pressure 0.500061035. Trial renders confirmed continuous baseline coverage. At low pressure the side-brush stroke can show long light streaks. Higher pressure levels look similar with this brush orientation. High scratchiness also exposes paper within the stroke. The preset group uses the same trajectory and compares the recorded sets of brush settings.

## Entry format

`entries/brush_size.json` contains eight entries, `entries/wetness.json` contains twelve, the scratchiness and pressure files contain five each, and `entries/brush_preset.json` contains four categorical entries. Entries share the same fields; wetness additionally records `xst_value`, and preset entries retain the observed raw `f` command value as metadata:

```json
{
  "id": "wetness-level-02",
  "group": "wetness",
  "parameter": "wetness",
  "value": 2,
  "unit": "Library wetness level (1-12)",
  "xst_value": 0.058,
  "xst_unit": "XST normalized value",
  "image": "images/wetness-level-02.png",
  "xst": "strokes/wetness-level-02.xst",
  "baseline": true,
  "render_status": "pending_render"
}
```

For pressure, `value` is a scalar for the constant contact pressure. The first and last pen-up nodes stay at pressure `0`; every contact node uses the entry's `value`. All entries point to an expected image path, but no image is claimed to exist until rendering is done. A pending image is reported by the validator; a rendered entry must have its image file.

## Generate and validate

Requires Python 3; no third-party packages are used.

```powershell
python .\generate.py
python .\validate.py
python -m unittest discover -s .\tests -v
```

Generation writes the baseline and 56 variants under `strokes\` (52 numeric variants and four preset variants), plus one JSON entry file per included group under `entries\`. Re-running it deterministically regenerates only those project outputs.

A read-only scan of all 14 Cloudia XSTs found contact pressure from 0.00012207 (lychee.XST) to 1.0 (mushroom.XST), excluding 2,201 zero-pressure nodes. The five levels are `0.00012207, 0.2500915525, 0.500061035, 0.7500305175, 1.0`. Level 03 is the arithmetic midpoint. Level 01 is a near-zero boundary sample and can produce incomplete marks. Within each variant, every contact node holds the selected pressure and the two pen-up nodes remain at zero. Coordinates, Z, pitch, roll, and turn are fixed across the sweep.

The wetness group uses twelve library levels with the exact applied `w` stored in `xst_value`. Scratchiness levels are `0.00, 0.25, 0.50, 0.75, 1.00`.

The validator checks entry shape, the configured number of entries and its baseline reference, the configured official or user-reported range, XST/image references, and that each numeric variant differs from the shared baseline only at its target field. Images marked `pending_render` are expected to be absent; use `--require-rendered` after image capture to make missing images a validation error.

## Rendered samples

The standalone baseline and six numeric groups are rendered by the local Expresii Command Console. Each render uses a separate clear-current-layer request and checks its returned image for residual ink before sending the XST. The PNGs use the same 2432 x 640 crop from the native 3072 x 2048 canvas. The crop keeps stroke position, scale, and width comparable across levels. Each group has a labeled comparison with full strokes and a native-pixel detail crop for every level. Comparison sheets are available for [brush_preset](comparisons/brush_preset-comparison.png), [brush_size](comparisons/brush_size-comparison.png), [pitch](comparisons/pitch-comparison.png), [pressure](comparisons/pressure-comparison.png), [roll](comparisons/roll-comparison.png), [scratchiness](comparisons/scratchiness-comparison.png), [wetness](comparisons/wetness-comparison.png).

The preset PNGs use the same crop and shared trajectory. Render on layer 0 with the common recording setup (`L 0`, `e 0`, `k 0`), then clear and check the canvas before each XST. The First Try preview inherits the current brush's `f` because the recorder omitted it. To reproduce First Try from its native starting state, select First Try in Expresii before sending that XST. The other three XSTs explicitly set their recorded `f`.

Run `python .\validate.py --require-rendered` to verify all image references.
