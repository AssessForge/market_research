#!/usr/bin/env python3
"""Generate markdown report from deep research JSON results."""

import json
import os
import glob
import re
import yaml

RESULTS_DIR = "/mnt/d/Projects/AssessForge/coding-exercise-trails/results"
FIELDS_YAML = "/mnt/d/Projects/AssessForge/coding-exercise-trails/fields.yaml"
OUTPUT_FILE = "/mnt/d/Projects/AssessForge/coding-exercise-trails/report.md"
TOPIC = "Coding exercise trail structure for programming languages"

# TOC fields selected by user
TOC_FIELDS = ["founding_year", "business_model", "primary_languages"]

# Category key mapping (fields.yaml category -> possible JSON keys)
CATEGORY_MAPPING = {
    "basic_info": ["basic_info", "Basic Info", "basic info"],
    "trail_structure": ["trail_structure", "Trail Structure", "trail structure"],
    "exercise_design": ["exercise_design", "Exercise Design", "exercise design"],
    "narrative_and_gamification": ["narrative_and_gamification", "Narrative & Gamification", "narrative_gamification"],
    "technology_and_execution": ["technology_and_execution", "Technology & Execution", "technology_execution"],
    "content_and_coverage": ["content_and_coverage", "Content & Coverage", "content_coverage"],
}

INTERNAL_KEYS = {"uncertain", "_source_file"} | set(CATEGORY_MAPPING.keys())


def load_fields_yaml(path):
    with open(path) as f:
        data = yaml.safe_load(f)
    categories = {}
    defined_fields = set()
    for cat in data.get("fields", []):
        cat_key = cat.get("category", "")
        fields = [field["name"] for field in cat.get("fields", [])]
        categories[cat_key] = fields
        defined_fields.update(fields)
    return categories, defined_fields


def get_field_value(data, field_name):
    """Look up a field: top-level first, then nested categories."""
    # Top level
    if field_name in data:
        return data[field_name]
    # Inside category dicts
    for possible_keys in CATEGORY_MAPPING.values():
        for key in possible_keys:
            if key in data and isinstance(data[key], dict):
                if field_name in data[key]:
                    return data[key][field_name]
    return None


def is_uncertain(value, field_name, uncertain_list):
    if field_name in uncertain_list:
        return True
    if value is None or value == "":
        return True
    if isinstance(value, str) and "[uncertain]" in value:
        return True
    return False


def slugify(name):
    name = name.lower()
    name = re.sub(r"[^a-z0-9\s-]", "", name)
    name = re.sub(r"[\s]+", "-", name.strip())
    return name


def format_value(value, indent=0):
    prefix = "  " * indent
    if isinstance(value, list):
        if not value:
            return ""
        if all(isinstance(v, dict) for v in value):
            lines = []
            for item in value:
                parts = [f"**{k}**: {v}" for k, v in item.items()]
                lines.append(prefix + " | ".join(parts))
            return "\n".join(lines)
        elif len(value) <= 6:
            return ", ".join(str(v) for v in value)
        else:
            return "\n" + "\n".join(f"{prefix}- {v}" for v in value)
    elif isinstance(value, dict):
        lines = []
        for k, v in value.items():
            formatted = format_value(v, indent + 1)
            if "\n" in formatted:
                lines.append(f"{prefix}**{k}**:\n{formatted}")
            else:
                lines.append(f"{prefix}**{k}**: {formatted}")
        return "\n".join(lines)
    else:
        s = str(value)
        if len(s) > 120:
            # Insert line breaks at sentence boundaries
            s = re.sub(r"([.!?])\s+", r"\1<br>", s)
        return s


def toc_summary(data, uncertain_list):
    parts = []
    for field in TOC_FIELDS:
        val = get_field_value(data, field)
        if is_uncertain(val, field, uncertain_list):
            continue
        if field == "founding_year":
            parts.append(f"Founded {val}")
        elif field == "business_model":
            # Shorten to first 40 chars
            short = str(val).split(".")[0].split(",")[0][:40]
            parts.append(f"Model: {short}")
        elif field == "primary_languages":
            if isinstance(val, list):
                langs = val[:4]
                suffix = "…" if len(val) > 4 else ""
                parts.append(f"Languages: {', '.join(langs)}{suffix}")
            else:
                parts.append(f"Languages: {str(val)[:50]}")
    return " | ".join(parts)


def load_all_results():
    files = sorted(glob.glob(f"{RESULTS_DIR}/*.json"))
    results = []
    for f in files:
        with open(f) as fp:
            data = json.load(fp)
        platform_name = get_field_value(data, "platform_name") or os.path.basename(f).replace(".json", "").replace("_", " ")
        uncertain_list = data.get("uncertain", [])
        results.append({
            "file": f,
            "name": platform_name,
            "data": data,
            "uncertain": uncertain_list,
        })
    return results


def generate_report(results, field_categories, defined_fields):
    lines = []

    # Title
    lines.append(f"# {TOPIC}\n")
    lines.append(f"*Research report — {len(results)} platforms analyzed*\n")

    # Table of Contents
    lines.append("## Table of Contents\n")
    for i, item in enumerate(results, 1):
        anchor = slugify(item["name"])
        summary = toc_summary(item["data"], item["uncertain"])
        lines.append(f"{i}. [{item['name']}](#{anchor}) — {summary}")
    lines.append("")

    # Detailed sections per platform
    lines.append("---\n")
    for item in results:
        data = item["data"]
        uncertain_list = item["uncertain"]
        name = item["name"]
        anchor_name = slugify(name)

        lines.append(f"## {name}\n")

        # Render each category in order
        for cat_key, fields in field_categories.items():
            # Find the JSON sub-dict for this category
            cat_data = None
            for possible in CATEGORY_MAPPING.get(cat_key, [cat_key]):
                if possible in data and isinstance(data[possible], dict):
                    cat_data = data[possible]
                    break

            # Determine section title from category key
            section_title = cat_key.replace("_", " ").title()
            section_lines = []

            for field_name in fields:
                if field_name in uncertain_list:
                    continue
                # Get value from category dict or fallback to full data
                if cat_data and field_name in cat_data:
                    val = cat_data[field_name]
                else:
                    val = get_field_value(data, field_name)

                if is_uncertain(val, field_name, uncertain_list):
                    continue

                label = field_name.replace("_", " ").title()
                formatted = format_value(val)
                if formatted:
                    section_lines.append(f"**{label}**: {formatted}")

            if section_lines:
                lines.append(f"### {section_title}\n")
                lines.extend(section_lines)
                lines.append("")

        # Extra / Other Info (fields in JSON not in fields.yaml)
        extra_lines = []
        for top_key, top_val in data.items():
            if top_key in INTERNAL_KEYS:
                continue
            if top_key in defined_fields:
                continue
            if isinstance(top_val, dict):
                for sub_key, sub_val in top_val.items():
                    if sub_key in INTERNAL_KEYS or sub_key in defined_fields:
                        continue
                    if sub_key in uncertain_list:
                        continue
                    if is_uncertain(sub_val, sub_key, uncertain_list):
                        continue
                    label = sub_key.replace("_", " ").title()
                    formatted = format_value(sub_val)
                    if formatted:
                        extra_lines.append(f"**{label}**: {formatted}")
            else:
                if top_key in uncertain_list:
                    continue
                if is_uncertain(top_val, top_key, uncertain_list):
                    continue
                label = top_key.replace("_", " ").title()
                formatted = format_value(top_val)
                if formatted:
                    extra_lines.append(f"**{label}**: {formatted}")

        if extra_lines:
            lines.append("### Other Info\n")
            lines.extend(extra_lines)
            lines.append("")

        lines.append("---\n")

    return "\n".join(lines)


def main():
    print(f"Loading fields from {FIELDS_YAML}...")
    field_categories, defined_fields = load_fields_yaml(FIELDS_YAML)
    print(f"  Found {len(field_categories)} categories, {len(defined_fields)} defined fields")

    print(f"Loading results from {RESULTS_DIR}...")
    results = load_all_results()
    print(f"  Found {len(results)} platforms")

    print("Generating report...")
    report = generate_report(results, field_categories, defined_fields)

    with open(OUTPUT_FILE, "w") as f:
        f.write(report)

    print(f"Report saved to {OUTPUT_FILE}")
    print(f"  Total lines: {len(report.splitlines())}")


if __name__ == "__main__":
    main()
