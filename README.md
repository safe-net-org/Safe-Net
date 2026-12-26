<p align="center">
  <img src="assets/banner.png" alt="SafeNet — Cybersecurity LMS, Phishing Simulator &amp; Local-First URL Guard" width="100%" />
</p>

<p align="center">
  <a href="https://github.com/safe-net-org/Safe-Net/actions/workflows/ci.yml"><img src="https://github.com/safe-net-org/Safe-Net/actions/workflows/ci.yml/badge.svg" alt="CI" /></a>
  <a href="client/public/downloads/safenet-guard-release.json"><img src="https://img.shields.io/badge/Guard%20MV3-v0.2.0-6366f1.svg" alt="SafeNet Guard MV3 v0.2.0" /></a>
  <a href="LICENSE"><img src="https://img.shields.io/badge/license-MIT-blue.svg" alt="MIT License" /></a>
  <img src="https://img.shields.io/badge/locales-EN%20%7C%20RU-lightgrey.svg" alt="English and Russian" />
</p>

---

Safe-Net combines a bilingual cybersecurity learning platform, an interactive phishing simulator, a live web URL scanner, and a Manifest V3 Chrome extension around one shared detection engine. The web scanner and browser extension run the same dependency-free TypeScript package (`@safe-net/guard-core`), while an optional FastAPI/BERT service mirrors those rules in Python under automated cross-language parity checks.

## Interface Tour

<table>
  <tr>
    <td width="50%" valign="top">
      <img src="assets/screenshots/guard.jpg" alt="SafeNet Guard — Local-first URL scanner with explainable phishing verdict" width="100%" />
      <p align="center"><strong>Local-First URL Scanner (<code>/guard</code>)</strong><br /><sub>Runs <code>@safe-net/guard-core</code> directly in the browser with explainable risk signals and a separate opt-in ML second opinion.</sub></p>
    </td>
    <td width="50%" valign="top">
      <img src="assets/screenshots/simulator.jpg" alt="SafeNet Phishing Simulator — Interactive email inspection task" width="100%" />
      <p align="center"><strong>Interactive Phishing Simulator</strong><br /><sub>Highlight spoofed senders, lookalike domains, and pressure clues in simulated emails; server-side answer keys enforce exact detection.</sub></p>
    </td>
  </tr>
  <tr>
    <td width="50%" valign="top">
      <img src="assets/screenshots/courses.jpg" alt="SafeNet Course Catalog — Bilingual cybersecurity curriculum across 8 stages" width="100%" />
      <p align="center"><strong>Structured Bilingual Curriculum</strong><br /><sub>8 stages, 21 courses, 27 lessons, 163 practical tasks, and 21 final tests in English and Russian, validated by Zod before seeding.</sub></p>
    </td>
    <td width="50%" valign="top">
      <img src="assets/screenshots/lesson.jpg" alt="SafeNet Lesson View — Sourced theory blocks and practice progression" width="100%" />
      <p align="center"><strong>Sourced Lessons &amp; Practice</strong><br /><sub>Cited theory blocks, progressive tasks, XP and achievements, final tests, and verified course completion certificates.</sub></p>
    </td>
  </tr>
</table>

<details>
  <summary><strong>Dark &amp; Light themes side-by-side</strong></summary>
  <br />
  <table>
    <tr>
      <td width="50%"><img src="assets/screenshots/overview-dark.jpg" alt="SafeNet Dark theme" width="100%" /></td>
      <td width="50%"><img src="assets/screenshots/overview-light.jpg" alt="SafeNet Light theme" width="100%" /></td>
    </tr>
  </table>
</details>

## Features

### Shared Detection Engine (`@safe-net/guard-core`)
- **Single source of truth:** Pure, zero-dependency TypeScript (no `browser.*` or Node I/O) imported directly by the Chrome extension and the Next.js `/guard` scanner, and mirrored in Python by `ml-service`.
- **Deterministic Layer 1 rules:** Built-in multi-label Public Suffix List, `OFFICIAL_BRAND_DOMAINS` allowlist (113 brands, 130 official domains, 79 confusables), native Cyrillic `.рф` handling, IDN homographs, Levenshtein typosquatting, leet-squatting (`paypa1`, `micros0ft`), brand-in-subdomain spoofing, and URL structure checks at `0.61 ms` median latency.
- **Cross-language parity gate:** `ml-service/scripts/test_parity.py` checks identical scores, verdict boundaries (`0–30` safe, `31–69` suspicious, `70–100` danger), and signal names across 41 shared URLs so lessons, web scans, and browser alerts agree.

### Bilingual LMS & Phishing Simulator
- **Schema-validated content pipeline:** 8 stages, 21 courses, 27 lessons, 163 practical tasks, 21 final tests, and 35 achievements authored as Markdown/YAML under `server/content/` and `server/content-ru/`. CI enforces citations, answer keys, per-option rationales, and difficulty ordering before seeding.
- **Server-side simulator grading:** In `PHISHING_EMAIL` and `PHISHING_SITE` tasks, learners mark suspicious text spans while `meta.redFlags` stays on the server; flagging innocent fragments fails the check.
- **Localization & theme gates:** Full English and Russian UI and content catalogs verified by `bun run check:i18n`, paired with persistent `system / light / dark` switching and centralized semantic color validation (`bun run check:colors`).

### SafeNet Guard Chrome Extension (MV3)
- **Zero-network default:** Built with WXT and React (`extension/`); a fresh install makes no network calls and scores committed navigations offline via Layer 1 rules.
- **Independent opt-in layers:** Threat intelligence (RDAP/WHOIS, DNS blocklists, URLhaus, Certificate Transparency, Quad9 DoH fallback) and optional BERT ML enrichment are off by default and strip usernames, passwords, query values, and fragments before transmission.
- **Live DOM analysis (Layer 4):** Inspects active pages locally for HTTP login forms, credential-harvesting patterns, and wallet-drainer indicators.
- **Verified downloadable package:** `bun run package:ext` builds the unpacked MV3 directory (`extension/.output/chrome-mv3`) and updates `client/public/downloads/safenet-guard-chrome.zip` alongside its SHA-256 manifest; `bun run test:package` validates checksum, locales, and zero-network first-run behavior directly against the ZIP.

### Hybrid ML Layer & 2026 Ablation Benchmark
- **Rule-anchored score blend:** `blendWithMl` preserves high-confidence deterministic signals and uses an optional third-party BERT checkpoint (`ealvaradob/bert-finetuned-phishing`) as a bounded second opinion.
- **Reproducible 2026 evaluation ([`docs/BENCHMARK_2026.md`](docs/BENCHMARK_2026.md)):** Tested on 2,862 domain-deduplicated URLs (OpenPhish, Phishing.Database, Tranco Top-1M global/`.ru`, and `hard_benign` RU/EN). At strict `danger` (`≥ 70`), `blend` achieves **94.86% precision**, **31.30% recall** (5.1× over rules-only), and **1.41% FPR** (33.8× lower than raw BERT's 47.67% FPR under domain shift). At the softer `suspicious` threshold (`≥ 31`), uncalibrated BERT still drives 46.96% FPR and requires probability calibration before standalone blocking.

### Auth Hardening & Deployment Kits
- **Account and session controls:** Argon2 password hashing, separate access and refresh JWT secrets with explicit purpose claims, HttpOnly cookies, cross-tab refresh coordination, CSRF origin validation, and full session revocation on logout, password reset, or email changes.
- **Direct VPS & offline demo scripts:** Includes a direct Ubuntu/Debian Docker Compose + Nginx deployment kit without Cloudflare (`deploy/deploy-ru-vps.sh`) and a one-command offline demonstration launcher (`deploy/demo-offline.sh`).

## Detection Layers & Stack

| Layer | What It Checks | Default | Runs In |
| --- | --- | --- | --- |
| **1. Local rules** | IDN homographs, typosquatting, leet-squatting, brand impersonation, URL structure | On (offline, 0 bytes sent) | `@safe-net/guard-core`, `/guard`, Extension, Python mirror |
| **2. Threat intel** | Domain age (RDAP/WHOIS), DNS blocklists, URLhaus, Certificate Transparency | Opt-in | Extension |
| **3. ML opinion** | Third-party fine-tuned BERT blended with deterministic rules via `blendWithMl` | Opt-in / optional | `ml-service` (FastAPI) |
| **4. Page DOM** | Login forms over HTTP, credential-harvesting cues, wallet-drainer signals | On locally | Extension content script |

| Service | Local URL | Stack | Purpose |
| --- | --- | --- | --- |
| **Web** | `http://localhost:3000` | Next.js 16, React 19, Tailwind 4 | LMS, phishing simulator, and `/guard` scanner |
| **API** | `http://localhost:4200` | NestJS 10, Prisma 7 | Auth, learning domain, server grading, content pipeline |
| **ML** | `http://localhost:8000` | FastAPI, PyTorch / Transformers | Optional BERT second-opinion endpoint |
| **Database** | `localhost:5433` | PostgreSQL 16 (Docker) | Persistent users, progress, attempts, certificates |

- **Prerequisites:** [Bun](https://bun.sh) `1.4.2+`, Docker (for PostgreSQL 16), and Python `3.12` (optional, only for `ml-service` and Python parity tests). Install dependencies from the repository root so the single workspace lockfile (`bun.lock`) stays consistent.

## Build & Run

```sh
# 1. Fresh local database only: install deps, configure env, start Postgres, migrate, and seed demo content
bun run setup:demo

# 2. Start web (:3000), API (:4200), and PostgreSQL (:5433) without the optional ML service
bun run dev:no-ml
```

> `bun run setup` configures missing env files and applies migrations while preserving existing users and progress. `bun run setup:demo` refuses a non-empty database and is disabled in production; back up existing data before seeding a fresh demo database. If `server/.env` already exists, setup validates `DATABASE_URL` and two distinct JWT secrets without overwriting it. See [docs/EMAIL_DELIVERY.md](docs/EMAIL_DELIVERY.md) for Resend or SMTP setup.

**Demo accounts** (development only; password `password123`):
- Learner: `demo@safe.net`
- Administrator: `admin@safe.net`

### Optional ML Service, Extension & Deployment

```sh
# Create ml-service/.venv and run the full stack including the optional BERT service
bun run setup:ml
bun run dev

# Build and package the SafeNet Guard Chrome extension (updates ZIP + SHA-256 manifest)
bun run package:ext

# One-command offline demonstration launcher (uses local rules and local Docker Postgres)
bash deploy/demo-offline.sh

# Direct Ubuntu/Debian VPS deployment (Docker Compose v2 + Nginx, no Cloudflare)
DOMAIN=safenet.example.ru bash deploy/deploy-ru-vps.sh
```

To install **SafeNet Guard** in Chrome: download the ZIP from `/guard` (or use [`client/public/downloads/safenet-guard-chrome.zip`](client/public/downloads/safenet-guard-chrome.zip)), unzip it, open `chrome://extensions`, enable **Developer mode**, and click **Load unpacked** (or select `extension/.output/chrome-mv3` after `bun run package:ext`).

## Scripts & Verification

```sh
bun run check             # Typecheck (api/web/ext/guard), client lint, and EN/RU catalog parity
bun run validate:content  # Validate curriculum YAML/Markdown schemas, sources, and answer keys
bun run test              # Run API, guard-core, ML scoring/privacy/parity, and extension privacy suites
bun run test:secrets      # Reject tracked .env files, private keys, and secret patterns
bun run build             # Package extension ZIP and build API and web apps for production
bun run test:package      # Check packaged extension ZIP SHA-256, locales, and zero-network first run
bun run test:http         # Isolated PostgreSQL + HTTP integration suite (empty safenet_e2e_* DB)
bun run test:mail         # EN/RU email verification and password reset tests against Mailpit
bun run verify            # Full local gate: check + test + test:secrets + build + test:package
```

## Privacy & Security Model

- **Local-first analysis:** Layer 1 URL scoring runs strictly inside the browser with zero outbound network traffic.
- **Sanitized optional requests:** Threat-intelligence and ML lookups require explicit opt-in, strip credentials, query values, and fragments, and block private/intranet hosts.
- **Server-side grading keys:** Phishing `meta.redFlags` and test answers are removed from learner payloads and evaluated exclusively by the API.
- **Session revocation:** Changing a password or email, resetting credentials, or signing out invalidates active sessions and stale recovery links for that account.
- **Certificate uniqueness:** The certificate uniqueness migration preserves existing records and halts if duplicate learner/course certificates require manual reconciliation.
- **Never commit local state:** Keep `.env`, `server/.env`, `client/.env.local`, `deploy/.env.prod`, private keys, and database dumps out of version control.

## Project Layout

```text
client/               Next.js 16 + React 19 + Tailwind 4 LMS, simulator, and /guard UI
server/               NestJS + Prisma + PostgreSQL API, auth, grading, and content validator
  content/            English curriculum source (8 stages, 21 courses, 27 lessons, 163 tasks)
  content-ru/         Russian curriculum source with parallel schema validation
packages/
  guard-core/         Shared, dependency-free TypeScript phishing rule engine & PSL
extension/            SafeNet Guard Manifest V3 Chrome extension (WXT + React)
ml-service/           Optional FastAPI + BERT second-opinion service and TS/Python parity suite
deploy/               Production Docker Compose, Nginx config, RU VPS installer, offline demo script
tools/                Extension packaging, secret gate, HTTP/email integration suites, CLI menu
docs/                 Architecture, 2026 ablation benchmark, evidence log, design system, defense pack
assets/               Repository banner, social preview, icon, and interface screenshots
```

## Documentation & Reviewer Guide

| Topic | Document |
| --- | --- |
| System boundaries and data flows | [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md) |
| Shared detection engine API | [packages/guard-core/README.md](packages/guard-core/README.md) |
| Independent 2026 ablation benchmark (2,862 URLs) | [docs/BENCHMARK_2026.md](docs/BENCHMARK_2026.md) |
| Verified local evidence and known limitations | [docs/EVIDENCE_AND_LIMITATIONS.md](docs/EVIDENCE_AND_LIMITATIONS.md) |
| Security, privacy, and product hardening plan | [docs/PRODUCT_HARDENING_PLAN.md](docs/PRODUCT_HARDENING_PLAN.md) |
| Design system and accessibility tokens | [docs/DESIGN_SYSTEM.md](docs/DESIGN_SYSTEM.md) |
| Resend and SMTP email delivery setup | [docs/EMAIL_DELIVERY.md](docs/EMAIL_DELIVERY.md) |
| Concise academic & portfolio narrative | [docs/PROJECT_STORY.md](docs/PROJECT_STORY.md) |
| Defense prep and jury Q&A (RU) | [DEFENSE_PREP_RU.md](docs/presentation/DEFENSE_PREP_RU.md) · [JURY_QA_RU.txt](docs/presentation/JURY_QA_RU.txt) |

## Contributing & Security

- See [CONTRIBUTING.md](CONTRIBUTING.md) for local verification commands and engineering invariants.
- See [SECURITY.md](SECURITY.md) for reporting vulnerabilities.

## Disclaimer

Safe-Net is an educational cybersecurity platform and a browser-side warning tool, not a replacement for commercial endpoint security software or professional incident response. Operational boundaries, unverified assumptions, and benchmark limitations are documented in [docs/EVIDENCE_AND_LIMITATIONS.md](docs/EVIDENCE_AND_LIMITATIONS.md) and [client/app/legal/security/page.tsx](client/app/legal/security/page.tsx).

## License

Released under the [MIT License](LICENSE).
