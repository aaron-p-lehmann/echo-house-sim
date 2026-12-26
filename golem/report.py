"""Summarise saved results: python3 -m golem.report [--fight golem_first_smash | --all]

Reads the newest results folder of every scenario under results/ and writes
reports/report.md, reports/summary.csv and reports/chart.svg. By default only scenarios of the
golem_first_smash fight (the current rules) are included; --all includes every fight.
"""

import argparse
import csv
import json
import statistics
import pathlib
import typing

import lib.settings

ROOT = pathlib.Path(__file__).parent
SEALS = ["knee", "shoulder", "palm", "forehead", "back", "chest"]  # columns shown only if used

# One scenario's summary, by column: its name and note, rates, counts, and rounds (None when no
# fight was won)
type Row = dict[str, typing.Any]


def load(folder: pathlib.Path) -> list[lib.settings.JsonObject]:
    # results folder -> list of fight dicts
    return [
        json.loads(line)
        for batch in sorted(folder.glob("batch_*.jsonl"))
        for line in batch.read_text().splitlines()
    ]


def pct(fraction: float) -> str:
    return f"{100 * fraction:.0f}%"


def summarise(
    name: str, fights: list[lib.settings.JsonObject], note: str
) -> tuple[Row, list[str]]:
    """One scenario's fights (dicts) as one summary row (a dict), with the characters in them."""
    count = len(fights)
    wins = [fight["rounds"] for fight in fights if fight["win"]]
    chars = list(fights[0]["damage_taken"])
    row: Row = {
        "scenario": name,
        "note": note,
        "fights": count,
        "win": len(wins) / count,
        "rounds_mean": statistics.mean(wins) if wins else None,
        "rounds_sd": statistics.pstdev(wins) if wins else None,
        "rounds_p10": statistics.quantiles(wins, n=10)[0] if len(wins) > 1 else None,
        "rounds_p90": statistics.quantiles(wins, n=10)[-1] if len(wins) > 1 else None,
        "retreat": sum(fight.get("outcome") == "retreat" for fight in fights) / count,
        "wipe": sum(fight.get("outcome") == "wipe" for fight in fights) / count,
        "timeout": sum(fight.get("outcome") == "timeout" for fight in fights) / count,
        "any_drop": sum(bool(fight["dropped"]) for fight in fights) / count,
        "any_death": sum(bool(fight["dead"]) for fight in fights) / count,
        "stagger_fights": sum(fight["staggers"] > 0 for fight in fights) / count,
        "staggers_avg": sum(fight["staggers"] for fight in fights) / count,
        "sweeps_blocked_avg": sum(fight["sweeps_blocked"] for fight in fights) / count,
        "sweeps_blocked_fights": sum(fight["sweeps_blocked"] > 0 for fight in fights) / count,
    }
    for character in chars:
        row[f"dmg_{character}"] = sum(fight["damage_taken"][character] for fight in fights) / count
        row[f"death_{character}"] = sum(character in fight["dead"] for fight in fights) / count
    for seal in SEALS:
        rounds = [fight["seal_broken"][seal] for fight in fights if seal in fight["seal_broken"]]
        row[f"{seal}_broken"] = len(rounds) / count
        row[f"{seal}_round"] = statistics.mean(rounds) if rounds else None
    return row, chars


def fmt(value: float | None, digits: int = 1) -> str:
    return "–" if value is None else f"{value:.{digits}f}"


def chart(rows: list[Row]) -> str:
    """An SVG bar chart of the win and death rates of each scenario in rows."""
    bar_height, gap, left, width = 12, 10, 190, 300
    height = len(rows) * (2 * bar_height + gap) + 40
    out = [
        (
            f'<svg xmlns="http://www.w3.org/2000/svg" width="{left + width + 60}" height="{height}"'
            ' font-family="sans-serif" font-size="12">'
        ),
        (
            f'<rect x="{left}" y="5" width="10" height="10" fill="#3b7dd8"/><text x="{left + 14}"'
            ' y="14">win</text>'
        ),
        (
            f'<rect x="{left + 60}" y="5" width="10" height="10" fill="#d1495b"/><text'
            f' x="{left + 74}" y="14">someone dies</text>'
        ),
    ]
    for index, row in enumerate(rows):
        row_y = 30 + index * (2 * bar_height + gap)
        out += scenario_bars(row, row_y, left, width, bar_height)
    return "\n".join(out + ["</svg>"])


def scenario_bars(row: Row, row_y: int, left: int, width: int, bar_height: int) -> list[str]:
    """One scenario's label and its win and death bars (SVG lines), starting at height row_y."""
    label_y = row_y + bar_height + 4
    out = [f'<text x="{left - 6}" y="{label_y}" text-anchor="end">{row["scenario"]}</text>']
    for bar_index, (key, color) in enumerate([("win", "#3b7dd8"), ("any_death", "#d1495b")]):
        bar_width = row[key] * width
        bar_y = row_y + bar_index * bar_height
        out.append(
            f'<rect x="{left}" y="{bar_y}" width="{bar_width:.0f}" height="{bar_height - 1}"'
            f' fill="{color}"/>'
        )
        text_y = bar_y + bar_height - 2
        out.append(f'<text x="{left + bar_width + 4:.0f}" y="{text_y}">{pct(row[key])}</text>')
    return out


def main() -> None:
    """The command line (see the top of this file)."""
    ap = argparse.ArgumentParser()
    ap.add_argument("--fight", default="golem_first_smash")
    ap.add_argument("--all", action="store_true")
    args = ap.parse_args()
    rows, chars = collect_rows(args)
    rows.sort(key=lambda entry: -entry["win"])
    out = ROOT / "reports"
    out.mkdir(exist_ok=True)

    keys = list(dict.fromkeys(key for entry in rows for key in entry))
    with open(out / "summary.csv", "w", newline="", encoding="utf-8") as csv_file:
        writer = csv.DictWriter(csv_file, fieldnames=keys)
        writer.writeheader()
        writer.writerows(rows)
    (out / "chart.svg").write_text(chart(rows))

    md = (
        scenario_table(args, rows)
        + damage_table(rows, chars)
        + seal_table(rows)
        + ["", "## Scenarios", ""]
        + [f"- **{entry['scenario']}**: {entry['note']}" for entry in rows]
    )
    (out / "report.md").write_text("\n".join(md) + "\n")
    print(f"Wrote {out / 'report.md'}, summary.csv and chart.svg ({len(rows)} scenarios)")


def collect_rows(args: argparse.Namespace) -> tuple[list[Row], list[str]]:
    """The summary row of the newest results folder of each scenario of the fight asked for (or
    every fight), and all the characters in them."""
    rows: list[Row] = []
    chars: list[str] = []
    for scen in sorted((ROOT / "results").iterdir()):
        versions = [
            version
            for version in scen.iterdir()
            if (version / "scenario.json").exists() and any(version.glob("batch_*"))
        ]
        if not versions:
            continue
        newest = max(versions, key=lambda version: (version / "scenario.json").stat().st_mtime)
        meta = json.loads((newest / "scenario.json").read_text())
        if not args.all and meta.get("fight") != args.fight:
            continue
        note = meta.get("note", "")
        row, cs = summarise(scen.name, load(newest), note)
        rows.append(row)
        chars += [character for character in cs if character not in chars]
    return rows, chars


def scenario_table(args: argparse.Namespace, rows: list[Row]) -> list[str]:
    """The report's heading, chart and main table (one line per scenario), as markdown lines."""
    md = [
        "# Golem fight report",
        "",
        (
            f"Fight: {'all' if args.all else args.fight}. Newest results of each scenario, best win"
            " rate first. Rounds are for won fights only."
        ),
        "",
        "![win and death rates](chart.svg)",
        "",
        (
            "| Scenario | Fights | Win | Retreat | Wipe | Past 12 rounds | Rounds to win (mean ±"
            " sd) | 10–90% | Someone drops | Someone dies | Fights with a stagger | Sweeps blocked"
            " / fight |"
        ),
        "|---|---|---|---|---|---|---|---|---|---|---|---|",
    ]
    for entry in rows:
        md.append(
            f"| {entry['scenario']} | {entry['fights']} | {pct(entry['win'])} |"
            f" {pct(entry['retreat'])} | {pct(entry['wipe'])} | {pct(entry['timeout'])} |"
            f" {fmt(entry['rounds_mean'])} ± {fmt(entry['rounds_sd'])} |"
            f" {fmt(entry['rounds_p10'], 0)}–{fmt(entry['rounds_p90'], 0)} |"
            f" {pct(entry['any_drop'])} | {pct(entry['any_death'])} |"
            f" {pct(entry['stagger_fights'])} | {fmt(entry['sweeps_blocked_avg'], 2)} |"
        )
    return md


def damage_table(rows: list[Row], chars: list[str]) -> list[str]:
    """The table of each character's damage taken and chance of dying, as markdown lines."""
    md = [
        "",
        "## Damage taken per fight (average) and chance of dying",
        "",
        "| Scenario | " + " | ".join(chars) + " |",
        "|---|" + "---|" * len(chars),
    ]
    for entry in rows:
        md.append(
            f"| {entry['scenario']} | "
            + " | ".join(
                f"{fmt(entry.get('dmg_' + character))} ({pct(entry['death_' + character])})"
                if f"dmg_{character}" in entry
                else "out"
                for character in chars
            )
            + " |"
        )
    return md


def seal_table(rows: list[Row]) -> list[str]:
    """The table of how often each seal that ever breaks breaks, and when, as markdown lines."""
    used = [seal for seal in SEALS if any(entry[seal + "_broken"] > 0 for entry in rows)]
    md = [
        "",
        "## Seals: how often each breaks, and the average round it breaks",
        "",
        "| Scenario | " + " | ".join(used) + " |",
        "|---|" + "---|" * len(used),
    ]
    for entry in rows:
        md.append(
            f"| {entry['scenario']} | "
            + " | ".join(
                f"{pct(entry[seal + '_broken'])}, round {fmt(entry[seal + '_round'])}"
                for seal in used
            )
            + " |"
        )
    return md


if __name__ == "__main__":
    main()
