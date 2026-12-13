#!/usr/bin/env python3
"""Embed generated comparison.md headline table into README.md between markers."""

from __future__ import annotations

from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
README = ROOT / "README.md"
COMPARISON = ROOT / "02-analytical" / "results" / "comparison.md"
START = "<!-- results:frequency-table:start -->"
END = "<!-- results:frequency-table:end -->"


def headline_table(md: str) -> str:
    lines = [ln for ln in md.strip().splitlines() if ln.startswith("|")]
    if len(lines) < 3:
        raise SystemExit(f"comparison.md table too short in {COMPARISON}")
    header = lines[0].split("|")
    # Mode | RR rebuilt | Beam FE | MYSTRAN | Thesis analytical | % diff RR...
    idx = {name.strip().lower(): i for i, name in enumerate(header) if name.strip()}
    pick = [
        "mode",
        "rr rebuilt (baseline, hz)",
        "beam fe converged (hz)",
        "mystran (hz)",
        "thesis analytical (hz, p.13)",
        "% diff rr rebuilt vs thesis analytical",
    ]
    out = []
    out.append("| Mode | RR rebuilt (baseline, Hz) | Beam FE (Hz) | MYSTRAN (Hz) | Thesis analytical (Hz, comparison) | % diff vs thesis |")
    out.append("| --- | ---: | ---: | ---: | --- | ---: |")
    for row in lines[2:]:
        cols = [c.strip() for c in row.split("|")[1:-1]]
        if len(cols) < len(header) - 2:
            continue
        def col(key: str) -> str:
            i = idx.get(key)
            return cols[i] if i is not None and i < len(cols) else ""
        out.append(
            "| {mode} | {rr} | {fe} | {mys} | {th} | {pct} |".format(
                mode=col("mode"),
                rr=col("rr rebuilt (baseline, hz)"),
                fe=col("beam fe converged (hz)"),
                mys=col("mystran (hz)"),
                th=col("thesis analytical (hz, p.13)"),
                pct=col("% diff rr rebuilt vs thesis analytical"),
            )
        )
    note = [ln for ln in md.splitlines() if ln.startswith("Note:")]
    block = "\n".join(out)
    if note:
        block += "\n\n" + note[0]
    block += "\n\n*Generated from `02-analytical/results/comparison.md` by `make results`; do not edit by hand.*"
    return block


def main() -> None:
    if not COMPARISON.is_file():
        raise SystemExit(f"Missing {COMPARISON}; run make results first")
    md = COMPARISON.read_text(encoding="utf-8")
    table = headline_table(md)
    text = README.read_text(encoding="utf-8")
    if START not in text or END not in text:
        raise SystemExit(f"README missing {START} / {END} markers")
    before, rest = text.split(START, 1)
    _, after = rest.split(END, 1)
    README.write_text(f"{before}{START}\n\n{table}\n{END}{after}", encoding="utf-8")
    print(f"Updated README frequency table from {COMPARISON}")


if __name__ == "__main__":
    main()