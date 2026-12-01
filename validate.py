import argparse
import json
import math
from pathlib import Path

from generate import COMMANDS, NODE_FIELDS, apply_preset, baseline_level, transform_xst


ROOT = Path(__file__).resolve().parent
INCLUDED = {**COMMANDS, "brush_preset": None}


def safe_project_path(root, relative_path):
    candidate = (root / relative_path).resolve()
    if candidate != root.resolve() and root.resolve() not in candidate.parents:
        raise ValueError("Path escapes project directory: " + relative_path)
    return candidate


def normalized_lines(text, target_command, node_field=7):
    normalized = []
    for line in text.splitlines():
        stripped = line.strip()
        if not stripped or stripped.startswith("#") or stripped.startswith("'"):
            normalized.append(line)
            continue
        parts = stripped.split()
        if parts[0] == target_command:
            if target_command == "s":
                if len(parts) != 8:
                    raise ValueError("Malformed s command")
                parts[node_field] = "<TARGET>"
            else:
                if len(parts) != 2:
                    raise ValueError("Malformed {} command".format(target_command))
                parts[1] = "<TARGET>"
            normalized.append(" ".join(parts))
        else:
            normalized.append(line)
    return normalized


def read_target_values(text, target_command, node_field=7):
    values = []
    for line_number, line in enumerate(text.splitlines(), start=1):
        parts = line.strip().split()
        if not parts or parts[0] != target_command:
            continue
        expected = 8 if target_command == "s" else 2
        if len(parts) != expected:
            raise ValueError(
                "Malformed {} command on line {}".format(target_command, line_number)
            )
        values.append(float(parts[node_field] if target_command == "s" else parts[1]))
    return values


def expected_values(parameter, definitions, baseline_text):
    return parameter["levels"]


def expected_xst_values(parameter, value, baseline_text):
    if parameter["parameter"] == "pressure":
        return [
            0.0 if pressure == 0.0 else value
            for pressure in read_target_values(baseline_text, "s")
        ]
    name = parameter["parameter"]
    if name in NODE_FIELDS:
        return read_target_values(transform_xst(baseline_text, name, value), "s", NODE_FIELDS[name])
    return [value]


def validate_library(root=ROOT, require_rendered=False):
    root = Path(root).resolve()
    errors = []
    warnings = []
    definitions = json.loads((root / "parameters.json").read_text(encoding="utf-8"))
    baseline_path = safe_project_path(root, definitions["baseline"]["xst"])
    if not baseline_path.is_file():
        return (
            ["Missing baseline XST: " + definitions["baseline"]["xst"]],
            warnings,
        )
    baseline_text = baseline_path.read_text(encoding="utf-8")

    for parameter in definitions["candidate_parameters"]:
        if parameter["status"] != "included":
            continue
        name = parameter["parameter"]
        command = INCLUDED[name]
        entries_path = root / "entries" / (name + ".json")
        if not entries_path.is_file():
            errors.append("Missing entry file: entries/{}.json".format(name))
            continue
        entries = json.loads(entries_path.read_text(encoding="utf-8"))
        if len(entries) != len(parameter["levels"]):
            errors.append(
                "{} must have exactly {} entries".format(
                    name, len(parameter["levels"])
                )
            )
            continue

        try:
            expected = expected_values(parameter, definitions, baseline_text)
        except ValueError as exc:
            errors.append("{} baseline XST is invalid: {}".format(name, exc))
            continue
        reference_level = baseline_level(parameter)
        baseline_count = sum(entry.get("baseline") is True for entry in entries)
        if reference_level is None:
            if baseline_count:
                errors.append("{} uses the separate shared baseline".format(name))
            if name not in NODE_FIELDS or any(
                value != parameter["baseline_value"]
                for value in read_target_values(baseline_text, "s", NODE_FIELDS[name])
            ):
                errors.append("{} shared baseline angle is incorrect".format(name))
        elif (
            baseline_count != 1
            or not 1 <= reference_level <= len(entries)
            or not entries[reference_level - 1].get("baseline")
        ):
            errors.append("{} level {} must be the only baseline".format(name, reference_level))

        for index, entry in enumerate(entries):
            if name == "brush_preset":
                preset_slug = "-".join(parameter["levels"][index].lower().split())
                entry_id = "preset-" + preset_slug
            else:
                entry_id = "{}-level-{:02d}".format(name, index + 1)
            required_keys = {
                "id",
                "group",
                "parameter",
                "value",
                "unit",
                "image",
                "xst",
                "baseline",
                "render_status",
            }
            if name == "wetness":
                required_keys.update({"xst_value", "xst_unit"})
            if name == "brush_preset":
                required_keys.add("observed_f_command_value")
                required_keys.add("recorded_settings")
            if not required_keys.issubset(entry):
                errors.append("{} is missing required fields".format(entry_id))
                continue
            if entry["id"] != entry_id or entry["group"] != name:
                errors.append("{} has inconsistent id/group".format(entry_id))
            if entry["parameter"] != name or entry["unit"] != parameter["unit"]:
                errors.append("{} has inconsistent parameter/unit".format(entry_id))
            if name == "wetness" and entry["xst_unit"] != parameter["xst_unit"]:
                errors.append("{} has inconsistent XST unit".format(entry_id))

            expected_value = expected[index]
            actual_value = entry["value"]
            if name == "brush_preset":
                if actual_value != expected_value:
                    errors.append("{} value differs from parameter definition".format(entry_id))
                expected_f = parameter["observed_f_command_values"][index]
                if entry["recorded_settings"] != parameter["recorded_settings"][index]:
                    errors.append("{} has incorrect recorded preset settings".format(entry_id))
                if entry["observed_f_command_value"] != expected_f:
                    errors.append(
                        "{} observed f metadata differs from source record".format(
                            entry_id
                        )
                    )
            else:
                if not isinstance(actual_value, (int, float)):
                    errors.append("{} value must be numeric".format(entry_id))
                    continue
                if not math.isclose(actual_value, expected_value, abs_tol=1e-10):
                    errors.append("{} value differs from parameter definition".format(entry_id))

                minimum = parameter.get(
                    "level_min",
                    parameter.get("effective_min", parameter["official_min"]),
                )
                maximum = parameter.get(
                    "level_max",
                    parameter.get("effective_max", parameter["official_max"]),
                )
                if actual_value < minimum - 1e-10 or actual_value > maximum + 1e-10:
                    errors.append("{} value is outside its configured range".format(entry_id))

            xst_entry_value = expected_value
            if name == "wetness":
                xst_entry_value = entry["xst_value"]
                mapped_value = parameter["xst_values"][index]
                if not isinstance(xst_entry_value, (int, float)) or not math.isclose(
                    xst_entry_value, mapped_value, abs_tol=1e-10
                ):
                    errors.append(
                        "{} xst_value does not match the configured level mapping".format(
                            entry_id
                        )
                    )
                    continue
                if (
                    xst_entry_value < parameter["official_min"] - 1e-10
                    or xst_entry_value > parameter["official_max"] + 1e-10
                ):
                    errors.append(
                        "{} XST wetness is outside the official range".format(entry_id)
                    )
                    continue

            try:
                xst_path = safe_project_path(root, entry["xst"])
                image_path = safe_project_path(root, entry["image"])
            except ValueError as exc:
                errors.append(str(exc))
                continue
            if not xst_path.is_file():
                errors.append("{} XST file is missing".format(entry_id))
                continue
            variant_text = xst_path.read_text(encoding="utf-8")
            try:
                if name == "brush_preset":
                    if variant_text != apply_preset(baseline_text, parameter, index):
                        errors.append(
                            "{} preset XST must match recorded settings on the shared trajectory".format(
                                entry_id
                            )
                        )
                else:
                    node_field = NODE_FIELDS.get(name, 7)
                    if normalized_lines(baseline_text, command, node_field) != normalized_lines(
                        variant_text, command, node_field
                    ):
                        errors.append("{} changes non-target XST content".format(entry_id))
                    if entry["baseline"] and variant_text.split() != baseline_text.split():
                        errors.append("{} must reproduce the shared baseline".format(entry_id))
                    actual_xst_values = read_target_values(variant_text, command, node_field)
            except ValueError as exc:
                errors.append("{} has invalid XST: {}".format(entry_id, exc))
                continue
            if name != "brush_preset":
                expected_values_for_xst = expected_xst_values(
                    parameter, xst_entry_value, baseline_text
                )
                if len(actual_xst_values) != len(expected_values_for_xst) or any(
                    not math.isclose(actual, wanted, abs_tol=1e-10)
                    for actual, wanted in zip(actual_xst_values, expected_values_for_xst)
                ):
                    errors.append("{} XST field does not match entry value".format(entry_id))

            if name == "pressure":
                contact_values = [
                    pressure
                    for pressure in actual_xst_values
                    if pressure != 0.0
                ]
                if not contact_values or any(
                    not math.isclose(value, expected_value, abs_tol=1e-10)
                    for value in contact_values
                ):
                    errors.append(
                        "{} contact-node pressures are not constant".format(entry_id)
                    )

            status = entry["render_status"]
            if status == "rendered":
                if not image_path.is_file():
                    errors.append("{} is marked rendered but image is missing".format(entry_id))
            elif status == "pending_render":
                if require_rendered:
                    errors.append("{} image is still pending".format(entry_id))
                elif image_path.exists():
                    warnings.append(
                        "{} has an image but is still marked pending_render".format(entry_id)
                    )
            else:
                errors.append("{} has unknown render_status".format(entry_id))

    return errors, warnings


def main():
    parser = argparse.ArgumentParser(description="Validate generated XST entries")
    parser.add_argument(
        "--require-rendered",
        action="store_true",
        help="Fail if any entry image is still pending or missing",
    )
    args = parser.parse_args()
    errors, warnings = validate_library(ROOT, args.require_rendered)
    for warning in warnings:
        print("WARNING: " + warning)
    for error in errors:
        print("ERROR: " + error)
    if errors:
        raise SystemExit(1)
    print("Validation passed; {} pending render(s).".format(
        sum(
            1
            for parameter in json.loads(
                (ROOT / "parameters.json").read_text(encoding="utf-8")
            )["candidate_parameters"]
            if parameter["status"] == "included"
            for entry in json.loads(
                (ROOT / "entries" / (parameter["parameter"] + ".json")).read_text(
                    encoding="utf-8"
                )
            )
            if entry["render_status"] == "pending_render"
        )
    ))


if __name__ == "__main__":
    main()
