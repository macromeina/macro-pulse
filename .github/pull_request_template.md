## User-facing change

<!-- What a person using the CLI or the GitHub Pages dashboard will notice. -->

## Data-source assumptions

<!--
FRED series, units, Yahoo symbols, calendar sources, or "none".
Keep the default path zero-config: public FRED CSV and Yahoo chart endpoints, no API key.
If you add an optional key, name the environment variable and the keyless fallback.
Missing FRED values (`.` or blank) are skipped.
Net liquidity is WALCL - WTREGEN - RRPONTSYD after converting every term to billions
(WALCL and WTREGEN are millions of USD; RRPONTSYD is billions of USD).
-->

## Checks

- [ ] `ruff check` passes
- [ ] `pytest` passes

## Tests

<!--
What you added or updated for parsing, calculations, partial failures, CLI output, or HTML dashboard rendering.
Write "n/a" for a docs-only change.
-->
