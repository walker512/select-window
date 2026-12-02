"""Local Kindle eBook review planner. It does not change or authorize listings."""
import argparse
import csv
from datetime import date
from html import escape
import io
import json
from pathlib import Path
import sys

FIELDS = ("reference", "state", "term_end", "renewal", "planned_date")
STATES = {"unknown", "active", "paused", "not-enrolled-confirmed"}
RENEWAL = {"on", "off", "unknown"}
MAX_BYTES = 256 * 1024
AMAZON = "https://www.aboutamazon.in/news/company-news/kindle-ebooks-purchase-india"
KDP = "https://kdp.amazon.com/en_US/help/topic/GD9PMU58BV24QFZ7"
MILESTONES = [
    ("2027-01-27", "India KU membership starts and renewals stop"),
    ("2027-02-26", "Last announced day of India KU and Prime Reading access"),
    ("2027-02-27", "Kindle purchases in India move to Amazon.com"),
]
LABELS = {
    "hold_unverified": "Hold: confirm the KDP Select status",
    "hold_paused": "Hold: verify the paused term and remaining exclusivity",
    "hold_within_term": "Hold: proposed date is on or before the recorded term end",
    "hold_renewal": "Hold: automatic renewal is on or unknown",
    "recheck_after_term": "After the term: confirm it ended before listing elsewhere",
    "check_other_rights": "No Select enrollment reported; verify other distribution rights",
}


def iso_date(value):
    result = date.fromisoformat(value)
    if result.isoformat() != value:
        raise ValueError("use YYYY-MM-DD")
    return result


def load(path):
    with path.open("rb") as handle:
        data = handle.read(MAX_BYTES + 1)
    if len(data) > MAX_BYTES:
        raise ValueError("file too large")
    rows = csv.reader(io.StringIO(data.decode("utf-8-sig"), newline=""), strict=True)
    if tuple(next(rows, [])) != FIELDS:
        raise ValueError("wrong header")
    seen = set()
    output = []
    for row in rows:
        if len(row) != len(FIELDS) or len(output) >= 1000:
            raise ValueError("wrong column or row count")
        ref, state, end, renewal, proposed = row
        if (not ref.strip() or len(ref) > 120 or any(not ch.isprintable() for ch in ref)
                or ref in seen or state not in STATES or renewal not in RENEWAL):
            raise ValueError("invalid or duplicate row")
        if state == "not-enrolled-confirmed" and (end or renewal != "unknown"):
            raise ValueError("not-enrolled row contradicts term or renewal")
        seen.add(ref)
        output.append((ref, state, iso_date(end) if end else None, renewal, iso_date(proposed)))
    if not output:
        raise ValueError("no books")
    return output


def evaluate(row, as_of):
    ref, state, end, renewal, proposed = row
    if state == "paused":
        status = "hold_paused"
    elif state == "not-enrolled-confirmed":
        status = "check_other_rights"
    elif state != "active" or end is None:
        status = "hold_unverified"
    elif proposed <= end:
        status = "hold_within_term"
    elif renewal != "off":
        status = "hold_renewal"
    else:
        status = "recheck_after_term"
    follow_up = max(as_of, proposed) if status == "recheck_after_term" else as_of
    return {"reference": ref, "status": status, "recorded_term_end": end.isoformat() if end else None,
            "proposed": proposed.isoformat(), "review_on": follow_up.isoformat(),
            "proposal_in_past": proposed < as_of}


def dashboard(records, as_of):
    def esc(value):
        return escape(str(value), quote=True)
    rows = ""
    for entry in records:
        dates = (entry["recorded_term_end"] or "Unknown", entry["proposed"], entry["review_on"])
        rows += ("<tr><th scope=row>" + esc(entry["reference"]) + "</th>"
                 + "".join(f"<td>{esc(d)}</td>" for d in dates)
                 + f"<td>{esc(LABELS[entry['status']])}"
                 + (" · Proposed date has passed" if entry["proposal_in_past"] else "")
                 + "</td></tr>\n")
    timeline = "".join(f"<li><time>{when}</time> {esc(label)}</li>" for when, label in MILESTONES)
    return f"""<!doctype html><html lang="en"><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>Select Window · Review dashboard</title>
<style>
:root{{color-scheme:dark;--ink:#e8edf4;--muted:#b7c7ce;--frame:#304350}}
*{{box-sizing:border-box}}body{{margin:0;font:16px/1.55 system-ui,sans-serif;color:var(--ink);background:#101a23}}
main{{max-width:74rem;margin:auto;padding:clamp(1rem,4vw,3.5rem)}}header,section{{border:1px solid var(--frame);border-radius:18px;background:#172733;padding:clamp(1rem,3vw,2rem);margin-bottom:1rem}}
h1{{font-size:clamp(2.1rem,6vw,4rem);line-height:1.05;margin:.4rem 0 1rem}}h2{{margin-top:0}}
p,caption{{color:var(--muted)}}a,time{{color:#9ff2cb}}time{{font-variant-numeric:tabular-nums;margin-right:.4em}}
p.eyebrow{{color:#9ff2cb;letter-spacing:.12em;text-transform:uppercase;font-size:.8rem}}.scroll{{overflow-x:auto}}
table{{border-collapse:collapse;width:100%;min-width:44rem}}td,th{{text-align:left;vertical-align:top;padding:.75rem;border-bottom:1px solid var(--frame);overflow-wrap:anywhere}}
caption{{text-align:left;margin-bottom:.7rem}}li:not(:last-child){{margin-bottom:.5rem}}.flag{{color:#ffdc91}}
</style><main>
<header><p class="eyebrow">Local publishing planner · {as_of.isoformat()}</p>
<h1>Select Window</h1><p>Separate your book’s exclusivity term from the India Kindle transition.</p>
<p class="flag">Review aid only. No row authorizes a listing or changes your enrollment.</p></header>
<section><h2>Book-by-book review</h2><div class="scroll" tabindex="0" role="region" aria-label="Book review table">
<table><caption>{len(records)} local records · recorded end dates are treated as inclusive</caption>
<thead><tr><th>Reference</th><th>Term ends</th><th>Proposed date</th><th>Review on</th><th>Next check</th></tr></thead>
<tbody>{rows}</tbody></table></div></section>
<section><h2>India dates, separate from Select terms</h2><ul>{timeline}</ul>
<p><a href="{AMAZON}">Amazon India announcement</a> · <a href="{KDP}">KDP Select enrollment guide</a></p>
<p>Private report: the book references you entered are included. Nothing is sent by this tool.</p></section>
</main></html>
"""


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("books", type=Path)
    parser.add_argument("--as-of", required=True, type=iso_date)
    parser.add_argument("--html", type=Path, help="write a new private HTML report")
    args = parser.parse_args(argv)
    try:
        rows = [evaluate(row, args.as_of) for row in load(args.books)]
        if args.html:
            import os
            report = dashboard(rows, args.as_of)
            fd = os.open(args.html, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
            with os.fdopen(fd, "w", encoding="utf-8") as handle:
                handle.write(report)
        else:
            print(json.dumps({"as_of": args.as_of.isoformat(), "books": rows,
                              "india_milestones": MILESTONES}, ensure_ascii=True, indent=2))
        return 0
    except (OSError, ValueError, csv.Error):
        print("Cannot plan: invalid input or unavailable/new output path. See README.", file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
