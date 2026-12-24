"""Summarise saved results: python3 report.py [--stage first_smash | --all]

Reads the newest results folder of every scenario under results/ and writes
reports/report.md, reports/summary.csv and reports/chart.svg. By default only scenarios on the
first_smash stage (the current rules) are included; --all includes every stage.
"""

import argparse
import csv
import json
import statistics
from pathlib import Path

ROOT = Path(__file__).parent
SEALS = ["knee", "shoulder", "palm", "forehead", "back", "chest"]  # columns shown only if used


def load(folder):
    # results folder -> list of fight dicts
    return [
        json.loads(line)
        for f in sorted(folder.glob("batch_*.jsonl"))
        for line in f.read_text().splitlines()
    ]


def pct(x):
    return f"{100 * x:.0f}%"


def summarise(name, fights, note):
    """One scenario's fights (dicts) as one summary row (a dict), with the characters in them."""
    n = len(fights)
    wins = [f["rounds"] for f in fights if f["win"]]
    chars = list(fights[0]["damage_taken"])
    row = {
        "scenario": name,
        "note": note,
        "fights": n,
        "win": len(wins) / n,
        "rounds_mean": statistics.mean(wins) if wins else None,
        "rounds_sd": statistics.pstdev(wins) if wins else None,
        "rounds_p10": statistics.quantiles(wins, n=10)[0] if len(wins) > 1 else None,
        "rounds_p90": statistics.quantiles(wins, n=10)[-1] if len(wins) > 1 else None,
        "retreat": sum(f.get("outcome") == "retreat" for f in fights) / n,
        "wipe": sum(f.get("outcome") == "wipe" for f in fights) / n,
        "timeout": sum(f.get("outcome") == "timeout" for f in fights) / n,
        "any_drop": sum(bool(f["dropped"]) for f in fights) / n,
        "any_death": sum(bool(f["dead"]) for f in fights) / n,
        "stagger_fights": sum(f["staggers"] > 0 for f in fights) / n,
        "staggers_avg": sum(f["staggers"] for f in fights) / n,
        "sweeps_blocked_avg": sum(f["sweeps_blocked"] for f in fights) / n,
        "sweeps_blocked_fights": sum(f["sweeps_blocked"] > 0 for f in fights) / n,
    }
    for c in chars:
        row[f"dmg_{c}"] = sum(f["damage_taken"][c] for f in fights) / n
        row[f"death_{c}"] = sum(c in f["dead"] for f in fights) / n
    for s in SEALS:
        rounds = [f["seal_broken"][s] for f in fights if s in f["seal_broken"]]
        row[f"{s}_broken"] = len(rounds) / n
        row[f"{s}_round"] = statistics.mean(rounds) if rounds else None
    return row, chars


def fmt(v, d=1):
    return "–" if v is None else f"{v:.{d}f}"


def chart(rows):
    """An SVG bar chart of the win and death rates of each scenario in rows."""
    bar_height, gap, left, width = 12, 10, 190, 300
    h = len(rows) * (2 * bar_height + gap) + 40
    out = [
        (
            f'<svg xmlns="http://www.w3.org/2000/svg" width="{left + width + 60}" height="{h}"'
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
    for i, r in enumerate(rows):
        y = 30 + i * (2 * bar_height + gap)
        label_y = y + bar_height + 4
        out.append(f'<text x="{left - 6}" y="{label_y}" text-anchor="end">{r["scenario"]}</text>')
        for j, (key, color) in enumerate([("win", "#3b7dd8"), ("any_death", "#d1495b")]):
            w = r[key] * width
            bar_y = y + j * bar_height
            out.append(
                f'<rect x="{left}" y="{bar_y}" width="{w:.0f}" height="{bar_height - 1}"'
                f' fill="{color}"/>'
            )
            text_y = bar_y + bar_height - 2
            out.append(f'<text x="{left + w + 4:.0f}" y="{text_y}">{pct(r[key])}</text>')
    return "\n".join(out + ["</svg>"])


def main():
    """The command line (see the top of this file)."""
    ap = argparse.ArgumentParser()
    ap.add_argument("--stage", default="first_smash")
    ap.add_argument("--all", action="store_true")
    args = ap.parse_args()
    rows, chars = [], []
    for scen in sorted((ROOT / "results").iterdir()):
        versions = [
            v for v in scen.iterdir() if (v / "scenario.json").exists() and any(v.glob("batch_*"))
        ]
        if not versions:
            continue
        newest = max(versions, key=lambda v: (v / "scenario.json").stat().st_mtime)
        meta = json.loads((newest / "scenario.json").read_text())
        if not args.all and meta.get("stage") != args.stage:
            continue
        note = meta.get("note", "")
        row, cs = summarise(scen.name, load(newest), note)
        rows.append(row)
        chars += [c for c in cs if c not in chars]
    rows.sort(key=lambda r: -r["win"])
    out = ROOT / "reports"
    out.mkdir(exist_ok=True)

    keys = list(dict.fromkeys(k for r in rows for k in r))
    with open(out / "summary.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=keys)
        w.writeheader()
        w.writerows(rows)
    (out / "chart.svg").write_text(chart(rows))

    md = [
        "# Golem fight report",
        "",
        (
            f"Stage: {'all' if args.all else args.stage}. Newest results of each scenario, best win"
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
    for r in rows:
        md.append(
            f"| {r['scenario']} | {r['fights']} | {pct(r['win'])} | {pct(r['retreat'])} |"
            f" {pct(r['wipe'])} | {pct(r['timeout'])} | {fmt(r['rounds_mean'])} ±"
            f" {fmt(r['rounds_sd'])} | {fmt(r['rounds_p10'], 0)}–{fmt(r['rounds_p90'], 0)} |"
            f" {pct(r['any_drop'])} | {pct(r['any_death'])} | {pct(r['stagger_fights'])} |"
            f" {fmt(r['sweeps_blocked_avg'], 2)} |"
        )
    md += [
        "",
        "## Damage taken per fight (average) and chance of dying",
        "",
        "| Scenario | " + " | ".join(chars) + " |",
        "|---|" + "---|" * len(chars),
    ]
    for r in rows:
        md.append(
            f"| {r['scenario']} | "
            + " | ".join(
                f"{fmt(r.get('dmg_' + c))} ({pct(r['death_' + c])})" if f"dmg_{c}" in r else "out"
                for c in chars
            )
            + " |"
        )
    used = [s for s in SEALS if any(r[s + "_broken"] > 0 for r in rows)]
    md += [
        "",
        "## Seals: how often each breaks, and the average round it breaks",
        "",
        "| Scenario | " + " | ".join(used) + " |",
        "|---|" + "---|" * len(used),
    ]
    for r in rows:
        md.append(
            f"| {r['scenario']} | "
            + " | ".join(f"{pct(r[s + '_broken'])}, round {fmt(r[s + '_round'])}" for s in used)
            + " |"
        )
    md += ["", "## Scenarios", ""] + [f"- **{r['scenario']}**: {r['note']}" for r in rows]
    (out / "report.md").write_text("\n".join(md) + "\n")
    print(f"Wrote {out / 'report.md'}, summary.csv and chart.svg ({len(rows)} scenarios)")


if __name__ == "__main__":
    main()
