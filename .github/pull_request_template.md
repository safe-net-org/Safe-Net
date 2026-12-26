## Summary
- What changed and why:

## Verification
- [ ] `bun run check` (typecheck, lint, EN/RU catalog parity)
- [ ] `bun run validate:content` (course, lesson, and test schema checks)
- [ ] `bun run test` (API, `guard-core`, ML scoring/privacy/parity, extension privacy)
- [ ] `bun run build` and `bun run test:package`

## Security & Parity Checklist
- [ ] No real credentials, `.env` files, private keys, or personal paths in code or tests (`bun run test:secrets`)
- [ ] Any detection rule or dataset change in `packages/guard-core` is mirrored in `ml-service` and passes `test_parity.py`
- [ ] Fresh SafeNet Guard installs stay local-first (zero default network calls) and redact query strings before optional lookups
- [ ] Phishing simulator answer keys remain server-side only
