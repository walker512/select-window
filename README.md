# Select Window

A local, per-eBook review planner for authors affected by the India Kindle
changes. A public transition date is not the end of any book’s KDP Select term.

```sh
python planner.py demo.csv --as-of 2026-12-02
python planner.py demo.csv --as-of 2026-12-02 --html report.html
python -m unittest discover -s tests -v
```

Open the generated HTML in a browser. Python 3.10+; no dependencies, accounts,
uploads, scripts in the HTML, or API keys. The sample is fictional. Use a new
output file; the tool won't overwrite an existing one. Reports contain any
book references entered. Keep them private and avoid entering customer data.

## Input and interpretation

Copy the CSV header from the example. Use aliases for book references if desired.
Get the current per-eBook dates and renewal status from your own KDP Bookshelf.
Dates are YYYY-MM-DD; the recorded end date is treated as inclusive as a
conservative planning rule, not a determination of when a contract ends.

- `state`: `active`, `paused`, `unknown` or `not-enrolled-confirmed`. For the
  last state, leave term end blank and set renewal to `unknown`.
- `term_end`: blank if not verified. `renewal`: `on`, `off`, or `unknown`.
- `planned_date`: date you were considering for another digital storefront.

A term or renewal that blocks your proposed date is surfaced even when the
India store has switched. An elapsed date does not clear a paused enrollment.
A row marked for recheck never instructs you to publish: confirm actual KDP
status and any other rights or obligations. This cannot verify your account,
turn off renewal, approve a date, distribute a title, or advise on legal terms.
Exit 0 means report generated, not that the books are cleared. Exit 2 means
invalid input or output failure.

## Why not just set a calendar reminder?

The same February 27 date applied to all six fictional titles misses books
still within a term, with renewal on, paused, or with unknown status. Select
Window distinguishes those from post-term rechecks and books reported as not
enrolled. It does not replace distribution services. See the synthetic examples
and tests for the exact decision rules; no market-wide superiority claimed.

Sources: [Amazon India’s December 1 announcement](https://www.aboutamazon.in/news/company-news/kindle-ebooks-purchase-india)
and [KDP Select enrollment guide](https://kdp.amazon.com/en_US/help/topic/GD9PMU58BV24QFZ7).
The India dates are an explicit snapshot of the announcement, not live policy
updates. Not affiliated with Amazon. MIT · walker512.
