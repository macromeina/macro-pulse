# Contributing to macro-pulse

Thanks for helping improve the daily MacroMeina prep toolkit.

## Development setup

```bash
git clone https://github.com/macromeina/macro-pulse.git
cd macro-pulse
python -m venv .venv
source .venv/bin/activate
pip install -e ".[dev]"
```

## Checks

```bash
ruff check
pytest
```

Please keep the default path zero-config: FRED public CSV and Yahoo Finance chart endpoints should keep working without API keys. If you add an optional key, document the environment variable and keep the keyless fallback.

## Pull requests

1. Create a focused branch.
2. Add or update tests for parsing, calculations, partial failures, CLI output, and HTML dashboard rendering.
3. Run `ruff check` and `pytest`.
4. Describe the user-facing change and any data-source assumptions.

## Data notes

- FRED missing values arrive as `.` or blank fields and must be skipped.
- `WALCL` and `WTREGEN` are millions of USD; `RRPONTSYD` is billions of USD.
- Net liquidity is `WALCL - WTREGEN - RRPONTSYD` after converting every term to billions.
