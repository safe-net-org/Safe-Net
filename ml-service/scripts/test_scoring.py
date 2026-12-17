"""
Deterministic scoring tests for the ML service.

Runs the rule layer only — no BERT download, no network — so it is fast and
CI-safe. These are the same two contracts the guard-core TypeScript tests
enforce: phishing is caught, and legitimate sites are left alone. The Python
heuristics are a hand-port of the TypeScript engine and drift silently; this is
what catches the drift.

    .venv/bin/python scripts/test_scoring.py
"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent))

from app.features import extract_features  # noqa: E402
from app.model import _blend, _rule_score, _rule_score_to_level, _score_to_level  # noqa: E402

DANGER = 70
WARN = 31

# (url, min_score) — the deterministic rules alone must reach this, with no help
# from the neural net, so detection survives the model being unavailable.
PHISHING = [
    ("https://sberbаnk.ru/login", DANGER),        # Cyrillic 'а' homograph
    ("https://paypαl.com", DANGER),                # Greek alpha homograph
    ("https://micrοsoft.com", DANGER),             # Greek omicron homograph
    ("https://tinkkoff.ru", DANGER),               # typosquat
    ("https://sb3rbank.ru", DANGER),               # leet-squat
    ("https://paypa1.com", DANGER),                # the courses' own example
    ("https://micros0ft-alerts.com", DANGER),      # leet brand + suffix
    ("https://sberbank.com.verify-account.info/login", DANGER),  # subdomain trick
]

# These must stay calm on the rules AND survive a maximally nervous neural net.
LEGIT = [
    "https://sberbank.ru",
    "https://sber.ru",
    "https://tbank.ru",
    "https://mail.google.com",   # BERT rates this ~0.98; must not block Gmail
    "https://ozon.ru",           # BERT rates this ~0.99
    "https://accounts.google.com",
    "https://github.com",
    "https://www.microsoft.com",
    "https://web.telegram.org",
    "https://google.co.uk",
    "https://госуслуги.рф",
    "https://почта.рф",
]

NEUTRAL_LEGIT = [
    "https://mail.hse.ru",
    "https://hse.ru/en/index.html",
    "https://орех.рф",
    "https://main.ru",
    "https://stream.com",
]

failures: list[str] = []


def check(cond: bool, msg: str) -> None:
    mark = "ok  " if cond else "FAIL"
    print(f"  [{mark}] {msg}")
    if not cond:
        failures.append(msg)


print("phishing is caught (rules alone):")
for url, floor in PHISHING:
    score = _rule_score(extract_features(url))
    check(score >= floor, f"{url} -> {score} (>= {floor})")

print("\nlegitimate sites stay safe, even against a certain-phishing net:")
for url in LEGIT:
    features = extract_features(url)
    rule = _rule_score(features)
    # Simulate the worst case: BERT screaming phishing at 100.
    blended, method = _blend(features, bert_score=100)
    check(
        rule < WARN and blended < WARN,
        f"{url} -> rule={rule} blended={blended} via={method} (both < {WARN})",
    )

print("\nnon-brand legitimate sites stay safe on deterministic rules:")
for url in NEUTRAL_LEGIT:
    rule = _rule_score(extract_features(url))
    check(rule < WARN, f"{url} -> rule={rule} (< {WARN})")

print("\nTLD-swap domains are never capped down to safe by the brand allowlist:")
tld_swap_features = extract_features("https://gosuslugi.top")
tld_swap_rule = _rule_score(tld_swap_features)
tld_swap_blended, tld_swap_method = _blend(tld_swap_features, bert_score=99)
check(
    tld_swap_rule >= WARN and tld_swap_blended >= DANGER and tld_swap_method != "rule-override",
    f"https://gosuslugi.top -> rule={tld_swap_rule} blended={tld_swap_blended} via={tld_swap_method}",
)

print("\nblend lets the net catch novel phishing the rules miss:")
# A domain with no rule signal but a confident net verdict should still rise.
neutral = extract_features("https://some-unknown-domain-xyz.com")
_, method = _blend(neutral, bert_score=95)
check(method in ("ml", "blend"), f"unknown domain + high BERT -> via={method}")

print("\nrule and blended verdict boundaries agree:")
for score, expected in (
    (30, "safe"), (31, "suspicious"), (39, "suspicious"),
    (40, "suspicious"), (69, "suspicious"), (70, "danger"),
    (71, "danger"),
):
    check(
        _rule_score_to_level(score) == expected and _score_to_level(score) == expected,
        f"score {score} -> {expected}",
    )

if failures:
    print(f"\n{len(failures)} failure(s).")
    sys.exit(1)
print("\nAll scoring tests passed.")
