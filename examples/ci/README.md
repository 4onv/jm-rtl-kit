# Direction review in CI

The [sample workflow](rtl-check.yml) is a starting point for websites containing static HTML or CSS. Copy it to your own repository's `.github/workflows/rtl-check.yml` and change `site/` to the source directory you want to check.

It installs the versioned JM RTL Kit source into the workflow environment, scans the selected directory and uploads a JSON report even when an audit or input error occurs. It is intentionally in advisory mode: review hints alone do not fail CI. The workflow still fails if files cannot be read or scan limits are reached. Review findings in both directions before adding `--fail-on-findings`.

For a tighter supply-chain policy, pin third-party actions and the installation source to reviewed immutable commit SHAs. The version tag is an experimental release, not a production compliance guarantee. Only upload reports that contain nonconfidential paths and source-derived language attributes. This example does not automatically modify files.
