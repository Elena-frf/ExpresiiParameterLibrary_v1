import hashlib
import json
import math
import sys
import tempfile
import unittest
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT_ROOT))

import generate
import validate


def xst_hashes(directory):
    return {
        path.name: hashlib.sha256(path.read_bytes()).hexdigest()
        for path in sorted(Path(directory).glob("*.XST"))
    }


class LibraryTests(unittest.TestCase):
    def test_generation_and_validation(self):
        with tempfile.TemporaryDirectory() as temporary:
            output = Path(temporary)
            generate.build_library(PROJECT_ROOT, output)
            errors, warnings = validate.validate_library(output)
            self.assertEqual(errors, [])
            self.assertEqual(len(warnings), 0)
            expected_counts = {
                "brush_size": 8,
                "wetness": 12,
                "scratchiness": 5,
                "pressure": 5,
                "brush_preset": 4,
                "pitch": 11,
                "roll": 11,
            }
            for group, expected_count in expected_counts.items():
                entries = json.loads(
                    (output / "entries" / (group + ".json")).read_text(
                        encoding="utf-8"
                    )
                )
                self.assertEqual(len(entries), expected_count)
                self.assertEqual(sum(entry["baseline"] for entry in entries), int(group not in ("pitch", "roll")))
                self.assertTrue(all(entry["render_status"] == "pending_render" for entry in entries))
            definitions = json.loads(
                (output / "parameters.json").read_text(encoding="utf-8")
            )
            for parameter in definitions["candidate_parameters"]:
                if parameter["status"] == "range_pending":
                    self.assertFalse(
                        (output / "entries" / (parameter["parameter"] + ".json")).exists()
                    )

    def test_preset_entries_apply_recorded_settings_to_shared_trajectory(self):
        with tempfile.TemporaryDirectory() as temporary:
            output = Path(temporary)
            generate.build_library(PROJECT_ROOT, output)
            baseline = (output / "strokes" / "baseline.xst").read_text(
                encoding="utf-8"
            )
            entries = json.loads(
                (output / "entries" / "brush_preset.json").read_text(
                    encoding="utf-8"
                )
            )
            self.assertEqual(
                [entry["value"] for entry in entries],
                ["First Try", "Fine", "All Purpose", "Large"],
            )
            self.assertEqual(
                [entry["id"] for entry in entries],
                [
                    "preset-first-try",
                    "preset-fine",
                    "preset-all-purpose",
                    "preset-large",
                ],
            )
            self.assertEqual(
                [entry["observed_f_command_value"] for entry in entries],
                [None, 0.5, 0.5, 1.0],
            )
            self.assertTrue(entries[0]["baseline"])
            baseline_nodes = [line for line in baseline.splitlines() if line.startswith("s ")]
            for entry, size, scratchiness in zip(entries, (4, 3, 4, 2), (1, 0, 0.5, 1)):
                lines = (output / entry["xst"]).read_text(encoding="utf-8").splitlines()
                self.assertEqual([line for line in lines if line.startswith("s ")], baseline_nodes)
                self.assertIn(f"B {size}", lines)
                self.assertIn("w 0.19", lines)
                self.assertIn(f"i {scratchiness}", lines)
                observed_f = entry["observed_f_command_value"]
                self.assertEqual(
                    [line for line in lines if line.startswith("f ")],
                    [] if observed_f is None else [f"f {observed_f:g}"],
                )
            errors, _ = validate.validate_library(output)
            self.assertEqual(errors, [])

    def test_pressure_is_constant_on_contact_nodes_and_keeps_lift_nodes(self):
        with tempfile.TemporaryDirectory() as temporary:
            output = Path(temporary)
            generate.build_library(PROJECT_ROOT, output)
            base = (output / "strokes" / "baseline.xst").read_text(encoding="utf-8")
            base_nodes = [
                line.split()
                for line in base.splitlines()
                if line.strip().startswith("s ")
            ]
            entries = json.loads(
                (output / "entries" / "pressure.json").read_text(encoding="utf-8")
            )
            self.assertEqual(
                [entry["value"] for entry in entries],
                [0.00012207, 0.2500915525, 0.500061035, 0.7500305175, 1.0],
            )
            self.assertTrue(entries[2]["baseline"])
            for entry in entries:
                variant = (output / entry["xst"]).read_text(encoding="utf-8")
                nodes = [
                    line.split()
                    for line in variant.splitlines()
                    if line.strip().startswith("s ")
                ]
                self.assertEqual(len(nodes), len(base_nodes))
                for index, node in enumerate(nodes):
                    self.assertEqual(node[:7], base_nodes[index][:7])
                    base_pressure = float(base_nodes[index][7])
                    expected_pressure = 0.0 if base_pressure == 0.0 else entry["value"]
                    self.assertAlmostEqual(float(node[7]), expected_pressure)
                self.assertEqual(float(nodes[0][7]), 0.0)
                self.assertEqual(float(nodes[-1][7]), 0.0)

    def test_brush_size_levels_only_change_the_B_command(self):
        with tempfile.TemporaryDirectory() as temporary:
            output = Path(temporary)
            generate.build_library(PROJECT_ROOT, output)
            baseline = (output / "strokes" / "baseline.xst").read_text(
                encoding="utf-8"
            )
            entries = json.loads(
                (output / "entries" / "brush_size.json").read_text(
                    encoding="utf-8"
                )
            )
            self.assertEqual(
                [entry["value"] for entry in entries],
                [0.0, 1.0, 2.0, 3.0, 4.0, 5.0, 6.0, 7.0],
            )
            baseline_entry = next(entry for entry in entries if entry["baseline"])
            self.assertIn(f"B {generate.number_text(baseline_entry['value'])}", baseline.splitlines())
            baseline_without_b = [
                line for line in baseline.splitlines() if not line.startswith("B ")
            ]
            for entry in entries:
                variant = (output / entry["xst"]).read_text(encoding="utf-8")
                self.assertEqual(
                    [line for line in variant.splitlines() if not line.startswith("B ")],
                    baseline_without_b,
                )
                self.assertIn(
                    "B {}".format(generate.number_text(entry["value"])),
                    variant.splitlines(),
                )

    def test_wetness_entries_use_configured_xst_values(self):
        with tempfile.TemporaryDirectory() as temporary:
            output = Path(temporary)
            generate.build_library(PROJECT_ROOT, output)
            baseline = (output / "strokes" / "baseline.xst").read_text(
                encoding="utf-8"
            )
            entries = json.loads(
                (output / "entries" / "wetness.json").read_text(
                    encoding="utf-8"
                )
            )
            values = [entry["value"] for entry in entries]
            self.assertEqual(values, list(range(1, 13)))
            self.assertEqual(
                [entry["xst_value"] for entry in entries],
                [0.044, 0.058, 0.067, 0.095, 0.135, 0.27, 0.48, 0.55, 0.64, 0.72, 0.85, 1.0],
            )
            self.assertTrue(
                all(entry["xst_unit"] == "XST normalized value" for entry in entries)
            )
            baseline_entry = next(entry for entry in entries if entry["baseline"])
            self.assertIn(f"w {generate.number_text(baseline_entry['xst_value'])}", baseline.splitlines())
            baseline_without_w = [
                line for line in baseline.splitlines() if not line.startswith("w ")
            ]
            for entry in entries:
                variant = (output / entry["xst"]).read_text(encoding="utf-8")
                self.assertEqual(
                    [line for line in variant.splitlines() if not line.startswith("w ")],
                    baseline_without_w,
                )
                self.assertIn(
                    "w {}".format(generate.number_text(entry["xst_value"])),
                    variant.splitlines(),
                )

    def test_baseline_xy_nodes_form_a_densely_sampled_s_curve(self):
        lines = (PROJECT_ROOT / "strokes" / "baseline.xst").read_text(
            encoding="utf-8"
        ).splitlines()
        nodes = [line.split() for line in lines if line.startswith("s ")]
        self.assertEqual(len(nodes), 195)
        self.assertEqual(nodes[0][1:3], nodes[1][1:3])
        self.assertEqual(nodes[-1][1:3], nodes[-2][1:3])
        for index, node in enumerate(nodes[1:-1]):
            t = index / 192
            self.assertAlmostEqual(float(node[1]), -5 + 9.4 * t, places=5)
            self.assertAlmostEqual(float(node[2]), 0.58 * math.sin(2 * math.pi * t), places=5)
            self.assertEqual([float(value) for value in node[3:7]], [0.0, 29.0, -73.0, 10.0])
            self.assertEqual(float(node[7]), 0.500061035)

    def test_angle_variants_change_only_the_named_node_field(self):
        baseline = (PROJECT_ROOT / "strokes" / "baseline.xst").read_text(encoding="utf-8")
        for parameter, column in (("pitch", 4), ("roll", 5)):
            for angle in range(-75, 76, 15):
                actual = generate.transform_xst(baseline, parameter, angle)
                original_nodes = [line.split() for line in baseline.splitlines() if line.startswith("s ")]
                variant_nodes = [line.split() for line in actual.splitlines() if line.startswith("s ")]
                self.assertEqual(len(original_nodes), len(variant_nodes))
                self.assertEqual(
                    [line for line in actual.splitlines() if not line.startswith("s ")],
                    [line for line in baseline.splitlines() if not line.startswith("s ")],
                )
                for original, variant in zip(original_nodes, variant_nodes):
                    self.assertEqual(original[:column] + original[column + 1:],
                                     variant[:column] + variant[column + 1:])
                reference = float(original_nodes[0][column])
                self.assertEqual(float(variant_nodes[0][column]), reference)
                self.assertEqual(float(variant_nodes[len(variant_nodes) // 2][column]), angle)
                self.assertEqual(float(variant_nodes[-1][column]), reference)
                index = 55 if parameter == "pitch" else 49
                start, hold = (0.0, 0.5) if parameter == "pitch" else (0.16, 0.34)
                progress = (float(original_nodes[index][1]) + 5) / 9.4
                expected = reference + (angle - reference) * (progress - start) / (hold - start)
                self.assertAlmostEqual(float(variant_nodes[index][column]), expected, places=8)

    def test_unknown_commands_are_preserved_and_malformed_known_fields_fail(self):
        source = (
            "# Expresii Stroke File v0.8\n"
            "B 4\n"
            "vendor_future 7 keep-this\n"
            "s 0 0 0 0 0 0 0.5\n"
        )
        transformed = generate.transform_xst(source, "pressure", 0.25)
        self.assertIn("vendor_future 7 keep-this", transformed)
        self.assertIn("s 0 0 0 0 0 0 0.25", transformed)
        lifted = generate.transform_xst(
            "s 0 0 0.0625 0 0 0 0\n", "pressure", 0.25
        )
        self.assertIn("s 0 0 0.0625 0 0 0 0", lifted)
        with self.assertRaises(ValueError):
            generate.transform_xst("w 0.2 extra\n", "wetness", 0.4)

    def test_require_rendered_rejects_pending_images(self):
        with tempfile.TemporaryDirectory() as temporary:
            output = Path(temporary)
            generate.build_library(PROJECT_ROOT, output)
            errors, _ = validate.validate_library(output, require_rendered=True)
            self.assertEqual(len(errors), 56)
            self.assertTrue(all("image is still pending" in error for error in errors))

    def test_cloudia_originals_are_not_modified_by_generation(self):
        cloudia = Path.home() / "Desktop" / "Cloudia"
        if not cloudia.is_dir():
            self.skipTest("Cloudia folder is not present at the default Desktop path")
        before = xst_hashes(cloudia)
        with tempfile.TemporaryDirectory() as temporary:
            generate.build_library(PROJECT_ROOT, Path(temporary))
        self.assertEqual(before, xst_hashes(cloudia))


if __name__ == "__main__":
    unittest.main()
