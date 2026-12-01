# Expresii Parameter Library

A controlled reference set for Expresii XST v0.8. It contains one synthetic S-curve baseline and 56 rendered variants. Each numeric group changes one field of the shared baseline. The preset group compares recorded combinations of brush settings on the same trajectory.

[Baseline XST](strokes/baseline.xst) defines the shared stroke and its parameter values. Numeric baseline markers in the entry files are derived from that XST.

## Comparisons

| Group | Samples | How the samples were made |
| --- | ---: | --- |
| [Brush size](comparisons/brush_size-comparison.png) | 8 | Integer sizes 0–7 from the observed Expresii UI range. |
| [Wetness](comparisons/wetness-comparison.png) | 12 | Trial-selected XST `w` values from 0.044 to 1. Each sheet label shows the actual command value. |
| [Scratchiness](comparisons/scratchiness-comparison.png) | 5 | Even steps of 0.25 over the documented `i` range of 0–1. |
| [Pressure](comparisons/pressure-comparison.png) | 5 | Evenly spaced contact pressures between 0.00012207 and 1, the nonzero extremes of 14 reference recordings. Pen-up pressure is zero. |
| [Pitch](comparisons/pitch-comparison.png) | 11 | Targets from −75° to +75° in 15° steps. Pitch ramps linearly from 29° to the target at the midpoint, then returns to 29°. |
| [Roll](comparisons/roll-comparison.png) | 11 | Same angle grid. Roll ramps from −73° over 16–34% of the X span, holds the target over 34–66%, then returns over 66–84%. |
| [Brush presets](comparisons/brush_preset-comparison.png) | 4 | First Try, Fine, All Purpose, and Large use `B`, `w`, `i`, and available `f` settings from `preset.XST`. First Try inherits the active `f` setting. |

The angle sweep uses endpoints observed in the reference recordings and matches the [Amami XST generator cap](https://github.com/expresii-paint/Amami/blob/main/ExpresiiStrokeFileFormatDescription.txt). Each comparison shows the full stroke and a detail crop at the same position across levels.

## Files and validation

- [parameters.json](parameters.json) records sample values and their sources. [entries/](entries/) maps each sample to its [XST](strokes/) and [PNG](images/).
- Expresii Web Control rendered the PNGs with the current layer cleared between samples. Every image uses the same 2432 × 640 crop.
- Run `python validate.py --require-rendered` to verify the library. To regenerate XSTs and entry files in a separate directory, run `python generate.py --output-dir <output-dir>`. Rendering is a separate step.
