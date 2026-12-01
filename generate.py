import argparse
import json
from pathlib import Path


ROOT = Path(__file__).resolve().parent
COMMANDS = {
    "brush_size": "B",
    "wetness": "w",
    "scratchiness": "i",
    "pressure": "s",
    "pitch": "s",
    "roll": "s",
}


NODE_FIELDS = {"pitch": 4, "roll": 5, "pressure": 7}
ANGLE_WINDOWS = {
    "pitch": (0.0, 0.5, 0.5, 1.0),
    "roll": (0.16, 0.34, 0.66, 0.84),
}


def number_text(value):
    return format(value, ".12g")


def transform_xst(text, parameter, value):
    if parameter not in COMMANDS:
        raise ValueError("Unsupported generated parameter: " + parameter)

    target_command = COMMANDS[parameter]
    if parameter in ANGLE_WINDOWS:
        node_x = [
            float(line.split()[1])
            for line in text.splitlines()
            if line.lstrip().startswith("s ")
        ]
        if len(node_x) < 2 or node_x[0] == node_x[-1]:
            raise ValueError("Angle transition requires a baseline with a nonzero X span")
        first_x, last_x = node_x[0], node_x[-1]
        start, hold, release, end = ANGLE_WINDOWS[parameter]
    output = []
    for line_number, line in enumerate(text.splitlines(), start=1):
        stripped = line.strip()
        if not stripped or stripped.startswith("#") or stripped.startswith("'"):
            output.append(line)
            continue

        parts = stripped.split()
        command = parts[0]
        if command != target_command:
            output.append(line)
            continue

        if parameter in NODE_FIELDS:
            if len(parts) != 8:
                raise ValueError(
                    "Malformed s command on line {}: expected 7 values".format(
                        line_number
                    )
                )
            if parameter in ANGLE_WINDOWS:
                progress = (float(parts[1]) - first_x) / (last_x - first_x)
                ramp_in = (progress - start) / (hold - start)
                ramp_out = (end - progress) / (end - release)
                weight = max(0.0, min(1.0, ramp_in, ramp_out))
                field = NODE_FIELDS[parameter]
                reference = float(parts[field])
                parts[field] = number_text(reference + weight * (value - reference))
            elif float(parts[7]) != 0.0:
                parts[7] = number_text(value)
        else:
            if len(parts) != 2:
                raise ValueError(
                    "Malformed {} command on line {}: expected one value".format(
                        command, line_number
                    )
                )
            parts[1] = number_text(value)
        output.append(" ".join(parts))
    return "\n".join(output) + ("\n" if text.endswith("\n") else "")


def read_pressure_profile(text):
    profile = []
    for line_number, line in enumerate(text.splitlines(), start=1):
        parts = line.strip().split()
        if parts and parts[0] == "s":
            if len(parts) != 8:
                raise ValueError("Malformed s command on line {}".format(line_number))
            profile.append(float(parts[7]))
    if not profile:
        raise ValueError("Baseline XST contains no s stroke nodes")
    return profile


def apply_preset(text, parameter, index):
    settings = parameter["recorded_settings"][index]
    for name in ("brush_size", "wetness", "scratchiness"):
        text = transform_xst(text, name, settings[name])
    observed_f = parameter["observed_f_command_values"][index]
    if observed_f is not None:
        text = text.replace(
            "# End of Setup", "f " + number_text(observed_f) + "\n# End of Setup", 1
        )
    return text


def baseline_level(parameter, baseline_text):
    name = parameter["parameter"]
    if name == "brush_preset":
        return parameter["baseline_level"]
    baseline_tokens = baseline_text.split()
    for level, value in enumerate(parameter.get("xst_values", parameter["levels"]), 1):
        if transform_xst(baseline_text, name, value).split() == baseline_tokens:
            return level
    return None


def entry_id(parameter_name, level, value):
    if parameter_name == "brush_preset":
        preset_slug = "-".join(value.lower().split())
        return "preset-" + preset_slug
    return "{}-level-{:02d}".format(parameter_name, level)


def build_library(project_root=ROOT, output_root=ROOT):
    project_root = Path(project_root)
    output_root = Path(output_root)
    parameter_file = project_root / "parameters.json"
    definitions = json.loads(parameter_file.read_text(encoding="utf-8"))
    baseline_path = Path(definitions["baseline"]["xst"])
    baseline_file = project_root / baseline_path
    baseline_text = baseline_file.read_text(encoding="utf-8")
    baseline_pressure = read_pressure_profile(baseline_text)
    if (
        len(baseline_pressure) < 3
        or baseline_pressure[0] != 0.0
        or baseline_pressure[-1] != 0.0
        or any(value <= 0.0 for value in baseline_pressure[1:-1])
    ):
        raise ValueError(
            "Baseline pressure must have zero-pressure lift endpoints and "
            "positive contact nodes"
        )

    (output_root / "parameters.json").write_text(
        parameter_file.read_text(encoding="utf-8"), encoding="utf-8"
    )
    strokes_dir = output_root / "strokes"
    entries_dir = output_root / "entries"
    images_dir = output_root / "images"
    strokes_dir.mkdir(parents=True, exist_ok=True)
    entries_dir.mkdir(parents=True, exist_ok=True)
    images_dir.mkdir(parents=True, exist_ok=True)
    (output_root / baseline_path).write_text(baseline_text, encoding="utf-8")

    variant_count = 0
    for parameter in definitions["candidate_parameters"]:
        if parameter["status"] != "included":
            continue
        name = parameter["parameter"]
        reference_level = baseline_level(parameter, baseline_text)
        records = []
        levels = list(enumerate(parameter["levels"], start=1))

        for level, value in levels:
            identifier = entry_id(name, level, value)
            xst_value = (
                parameter["xst_values"][level - 1]
                if name == "wetness"
                else value
            )
            if name == "brush_preset":
                output_text = apply_preset(baseline_text, parameter, level - 1)
            elif name == "pressure":
                output_text = transform_xst(baseline_text, name, value)
            else:
                command = COMMANDS[name]
                output_text = transform_xst(baseline_text, name, xst_value)
                if command not in {
                    line.strip().split()[0]
                    for line in output_text.splitlines()
                    if line.strip() and not line.strip().startswith("#")
                }:
                    raise ValueError("Baseline is missing command " + command)

            xst_path = strokes_dir / (identifier + ".xst")
            xst_path.write_text(output_text, encoding="utf-8")
            record = {
                "id": identifier,
                "group": name,
                "parameter": name,
                "value": value,
                "unit": parameter["unit"],
                "image": "images/{}.png".format(identifier),
                "xst": "strokes/{}.xst".format(identifier),
                "baseline": level == reference_level,
                "render_status": "pending_render",
            }
            if name == "wetness":
                record["xst_value"] = xst_value
                record["xst_unit"] = parameter["xst_unit"]
            if name == "brush_preset":
                record["recorded_settings"] = parameter["recorded_settings"][level - 1]
                record["observed_f_command_value"] = parameter[
                    "observed_f_command_values"
                ][level - 1]
            records.append(record)
            variant_count += 1
        (entries_dir / (name + ".json")).write_text(
            json.dumps(records, indent=2, ensure_ascii=False) + "\n",
            encoding="utf-8",
        )
    return variant_count


def main():
    parser = argparse.ArgumentParser(description="Generate controlled XST variants")
    parser.add_argument(
        "--output-dir",
        type=Path,
        default=ROOT,
        help="Project output directory (defaults to this project)",
    )
    args = parser.parse_args()
    variant_count = build_library(ROOT, args.output_dir)
    group_count = sum(
        1
        for parameter in json.loads(
            (ROOT / "parameters.json").read_text(encoding="utf-8")
        )["candidate_parameters"]
        if parameter["status"] == "included"
    )
    print(
        "Generated {} XST variants and {} entry files in {}".format(
            variant_count, group_count, args.output_dir
        )
    )


if __name__ == "__main__":
    main()
