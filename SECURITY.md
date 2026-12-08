# Security Policy

## Supported versions

Only the latest release receives security fixes.

| Version | Supported |
|---|---|
| 1.x | ✅ |

## Reporting a vulnerability

Please **do not open a public issue** for security problems.

Use GitHub's private reporting instead: go to the repository's **Security** tab and choose **Report a vulnerability**. Include:

- what the problem is and its impact;
- steps to reproduce (a minimal repository layout or command line helps a lot);
- the version or commit you tested.

You can expect an acknowledgement within 7 days. Once a fix is available, the advisory is published and you are credited unless you prefer otherwise.

## Security design of this project

- The scanner is **read-only**: it never writes into the scanned repository and runs `git` with argument lists, never through a shell.
- Secret-bearing files (`.env`, `.env.*`, `*.pem`, `*.key`, `*.p12`, `*.pfx`, keystores, `id_rsa*`) are **never opened**, so their contents cannot leak into reports.
- The skill instructs Claude to redact anything that looks like a secret in a comment and to never create issues, edit code or push without an explicit request.

Reports of ways to bypass these guarantees are especially welcome.
