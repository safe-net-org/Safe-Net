# Security Policy

## Reporting a Vulnerability

Please do **not** open a public GitHub issue for security bugs, authentication bypasses, privacy leaks, or detection-engine vulnerabilities.

Use GitHub's **Private Vulnerability Reporting** ("Report a vulnerability" under the **Security** tab of this repository).

When reporting, include:
- Safe-Net commit SHA or SafeNet Guard extension version, plus browser and OS details
- Steps to reproduce (redacting any real tokens, cookies, credentials, or personal email addresses)
- Affected component (`server`, `client`, `packages/guard-core`, `extension`, `ml-service`, or `deploy`)
- Observed impact and any suggested fix

## Security Scope

Issues in the following areas are treated as high priority:

- **Authentication & session integrity:** Expired or wrong-purpose JWT acceptance, refresh-token replay, incomplete session revocation on logout or password/email changes, or learner-to-admin privilege escalation.
- **Extension privacy & network boundaries:** Unexpected network calls from a fresh SafeNet Guard install, unredacted URL query parameters or credentials sent to optional threat-intelligence or ML endpoints, or private/intranet host exposure.
- **Detection engine & parity bypasses:** URL parser, Public Suffix List, or IDN homograph bypasses in `packages/guard-core`, or verdict drift between TypeScript and Python scoring in `ml-service`.
- **LMS grading & certificate integrity:** Leakage of server-side answer keys (`meta.redFlags`, test answers) to client payloads, XP double-awarding, or unauthorized certificate access.
- **Deployment & secret hygiene:** Raw reset tokens or scanned URLs appearing in production logs, or reverse-proxy trust-boundary issues under `deploy/`.

## Local Hygiene Reminder

Never commit `.env`, `server/.env`, `client/.env.local`, `deploy/.env.prod`, TLS private keys, or database dumps to Git. CI enforces `node tools/check-secret-files.cjs` to block tracked secret files.
