# JM RTL Kit

Local, dependency-free review hints for right-to-left (RTL) websites. Designed for developers building Arabic, Persian, Hebrew and other bidirectional interfaces. Audit editable HTML and CSS source before visual testing, with actionable line numbers. No website requests, rendered-page inspection, or automatic rewrites.

**Status:** experimental v0.1.0. Findings are hints, not proof of a bug.

## Quick start

Python 3.10+ is required. From the project directory:

```sh
python -m jm_rtl_kit examples/page.html examples/style.css
python -m jm_rtl_kit examples/page.html examples/style.css --json
python -m jm_rtl_kit examples/style.css --fail-on-findings
```

Install locally (optional): `python -m pip install .` then run `jm-rtl-kit`.

The example intentionally reports four review hints: missing RTL direction for an Arabic root, two physical CSS properties, and a physical text alignment value.

## Checks

- HTML: an explicit document root whose declared language/script is likely RTL, but whose direction is absent or explicitly LTR; invalid explicit root direction.
- CSS: selected physical-side properties (margin, padding, border, position, corner and scroll offsets) and left/right values of text-align, float and clear. Suggested alternatives assume horizontal writing mode and a layout intended to follow reading direction.
- The same checks apply to HTML `<style>` blocks with an omitted or empty `type` or with `type="text/css"` (ASCII case-insensitive). Findings use the HTML line numbers, including in fragments.
- Files: supports local UTF-8 HTML/HTM and CSS (up to 1 MiB each); JSON includes rule, line, explanation and suggestion. Paths and file content are not sent anywhere.

Default exit status is 0 even with hints. With `--fail-on-findings`, status 1 means hints were found. Status 2 means at least one input couldn't be processed (or CLI misuse). Errors do not hide results for other valid files.

## Limits

This is a small heuristic checker, not a standards validator or a full CSS/HTML parser. It does not load linked CSS, inspect inline `style` attributes, compute cascades, evaluate script/templates, parse CSS escapes or custom-property brace blocks fully, determine whether physical sides are intentional, or validate complete BCP 47 language tags. HTML fragments have no root-level checks. Explicit `dir="auto"` is respected but not validated. Results can miss real issues or flag intentional physical positioning. Review in both RTL and LTR at mobile and desktop widths; use real assistive technology for accessibility checks.

## Development

```sh
python -m unittest discover -s tests -v
```

See [Arabic guide](README.ar.md) and [contribution guide](CONTRIBUTING.md). MIT license.
