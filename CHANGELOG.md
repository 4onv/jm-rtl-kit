# Changelog

## Unreleased

- Keep the first duplicate root HTML attribute in the Python checker, matching the browser edition and HTML parsing; add parity regression tests.
- Detect asymmetric four-value CSS shorthands in Python and the browser, with logical property suggestions.
- Review CSS inside supported HTML style elements (thanks to @4onv in [#2](https://github.com/jafarweb/jm-rtl-kit/pull/2)).
- Public browser edition for local single-file HTML/CSS review, including supported embedded CSS; bilingual UI and JSON export. Browser code and tests are in `web/`.

## 0.2.0 (experimental)

- Opt-in recursive scanning of local source directories with deterministic discovery, path deduplication, common directory exclusions and bounded file/byte/entry/finding budgets.
- Clear errors for unsupported paths, empty directory scans, symbolic links passed directly and exhausted scan budgets.
- Added an example GitHub Actions workflow and updated English and Arabic documentation.
- Retained the existing CLI JSON schema and exit codes. Standalone CSS and HTML root checks are otherwise unchanged.

## 0.1.0 (experimental)

- Initial local CSS/HTML direction review, Python CLI, source examples and MIT license.
