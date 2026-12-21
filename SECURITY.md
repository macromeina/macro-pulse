# Security Policy

## Supported versions

Security fixes are made on the default branch (`main`). The current package line is 0.2.x.

## Reporting a vulnerability

Email the maintainer, Meina Zhou, at cryptomeina26@gmail.com.

Include a short description, the macro-pulse version (`macro-pulse --version`) or commit, and steps to reproduce if you have them. Say whether the default path is affected. That path uses public FRED CSV and Yahoo Finance chart endpoints and does not need an API key.

Please do not open a public issue or pull request for an unfixed vulnerability, and do not include exploit details or live secrets (including an optional `FRED_API_KEY`) in the report.

You should receive an acknowledgement by email. Fixes are applied on `main` and noted in CHANGELOG.md.
