# Contributing to Safe-Net

Contributions, bug reports, curriculum improvements, and security reviews are welcome.

## Development Setup

Requirements: [Bun](https://bun.sh) `1.4.2+`, Docker (for PostgreSQL 16), and Python `3.12` (optional, only for `ml-service` and parity tests).

```sh
# Fresh local database: install deps, configure local env, migrate, and seed demo content
bun run setup:demo

# Start web (:3000), API (:4200), and PostgreSQL (:5433) without the optional ML service
bun run dev:no-ml
```

To run the optional ML service and Python parity tests as well:

```sh
bun run setup:ml
bun run dev
```

`bun run setup` applies migrations without touching existing users or progress; `bun run setup:demo` seeds curriculum and demo accounts into an empty local database only.

See [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md) for system boundaries and data flows.

## Non-Negotiable Invariants

Before opening a pull request, make sure your changes preserve these guarantees:

1. **Single detection source of truth & TS/Python parity:** Detection rules live in [`packages/guard-core`](packages/guard-core) (pure TypeScript, zero dependencies, no `browser.*` or I/O) and are mirrored in `ml-service`. Any heuristic, brand list, or confusable change must pass both `bun run test:guard` and `ml-service/scripts/test_parity.py`, and lessons referencing that rule must agree with the detector.
2. **Local-first extension privacy:** A fresh SafeNet Guard install sends zero network traffic. Threat intelligence and ML remain separate opt-in layers, and optional requests must redact URL query values and fragments.
3. **Server-side grading integrity:** Never expose phishing `meta.redFlags` or test answer keys in client payloads.
4. **Validated bilingual curriculum:** Source lessons and tests under `server/content` and `server/content-ru` are validated by a Zod schema (`server/src/content/validate-content.ts`) covering citations, answer keys, rationales, and difficulty progression. Keep English and Russian UI catalogs in parity (`bun run check:i18n`).
5. **Centralized theme tokens:** Keep client colors inside the semantic theme contract (`bun run check:colors`) and keep legacy admin modules unreachable (`bun run --cwd client check:legacy-admin`).
6. **No secrets in commits or production logs:** Never commit `.env` files, keys, or database dumps (`bun run test:secrets`), and never log raw password-reset tokens or scanned URLs in production.

## Pull Request Checklist

- `bun run check` passes (typecheck across all workspaces, client lint, EN/RU catalog parity)
- `bun run validate:content` passes
- `bun run test` passes (API, `guard-core`, ML scoring/privacy/parity, extension privacy)
- `bun run test:secrets`, `bun run build`, and `bun run test:package` pass
- New behavior includes focused tests
