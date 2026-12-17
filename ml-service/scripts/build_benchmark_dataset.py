"""
Builds a reproducible, domain-deduplicated, overlap-free benchmark dataset
from freshly downloaded public feeds (OpenPhish, Phishing.Database, Tranco)
plus a curated realistic `hard_benign` slice (RU/EN login pages, `.рф`,
university/corporate `mail.*` subdomains, `.co.uk`/`.gov.ru` PSL domains,
file-extension paths, query parameters, and legitimate free-hosting docs).

All sampling uses fixed seed 20261217 and enforces strict registrable-domain
disjointness between phishing and benign slices.
"""

from __future__ import annotations

import csv
import hashlib
import json
import random
import sys
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import urlsplit

sys.path.insert(0, str(Path(__file__).parent.parent))

from app.features import split_domain  # noqa: E402
from app.schemas import sanitize_url_for_analysis  # noqa: E402

SEED = 20261217
BENCH_DIR = Path(__file__).parent.parent / "data" / "benchmark"

# Real, publicly known legitimate URLs that stress common phishing heuristics:
# login/account paths, file extensions (.html/.php/.pdf), query params, deep
# subdomains, multi-label PSL (.co.uk/.gov.ru/.msk.ru), Cyrillic .рф, mail.*,
# short dictionary domains, and legitimate free-hosting docs (github.io/etc.).
HARD_BENIGN_RU: list[str] = [
    "https://mail.hse.ru/",
    "https://hse.ru/en/index.html",
    "https://www.hse.ru/ba/ami/admission",
    "https://olymp.hse.ru/projects/login",
    "https://lk.hse.ru/auth?redirect=dashboard&lang=ru",
    "https://mail.msu.ru/",
    "https://cs.msu.ru/ru/index.php",
    "https://conf.profil.mos.ru/inj/about",
    "https://mgk.olimpiada.ru/login",
    "https://school1560.mskobr.ru/info_edu/all_docs",
    "https://dnevnik.mos.ru/student/diary?week=14",
    "https://login.mos.ru/sps/login/methods/password",
    "https://www.gosuslugi.ru/help/faq/login",
    "https://lk.gosuslugi.ru/profile/settings",
    "https://esia.gosuslugi.ru/login/",
    "https://госуслуги.рф/",
    "https://почта.рф/",
    "https://сбербанк.рф/",
    "https://президент.рф/events/news",
    "https://правительство.рф/docs/",
    "https://мвд.рф/contacts",
    "https://минздрав.рф/documents",
    "https://росреестр.рф/site/",
    "https://орех.рф/",
    "https://роса.рф/catalog/index.html",
    "https://сосна.рф/about.php",
    "https://online.sberbank.ru/CSAFront/index.do",
    "https://www.sberbank.ru/ru/person/bank_cards",
    "https://www.sber.ru/about",
    "https://www.tbank.ru/login/",
    "https://id.tbank.ru/auth/step?cid=12345",
    "https://www.vtb.ru/personal/online-servisy/",
    "https://online.vtb.ru/login",
    "https://alfabank.ru/make-money/deposits/",
    "https://nalog.gov.ru/rn77/service/",
    "https://lkfl2.nalog.ru/lkfl/login",
    "https://pfr.gov.ru/grazhdanam/",
    "https://fssp.gov.ru/iss/ip",
    "https://passport.yandex.ru/auth?origin=mail&retpath=inbox",
    "https://mail.yandex.ru/?uid=1001#inbox",
    "https://id.vk.com/auth?app_id=7913379",
    "https://e.mail.ru/inbox/",
    "https://account.mail.ru/login?page=inbox",
    "https://www.ozon.ru/my/orderlist",
    "https://seller.ozon.ru/app/registration/signin",
    "https://www.wildberries.ru/security/login",
    "https://www.avito.ru/profile/login",
    "https://www.pochta.ru/tracking",
    "https://www.cdek.ru/ru/tracking?order_id=100200",
    "https://www.rbc.ru/technology_and_media/index.html",
    "https://www.kommersant.ru/doc/7000001",
    "https://lenta.ru/rubrics/science/",
    "https://www.interfax.ru/russia/",
    "https://habr.com/ru/articles/800000/",
    "https://stepik.org/catalog?auth=login",
    "https://contest.yandex.ru/contest/1/problems/A/",
    "https://edu.sirius.online/login",
    "https://main.ru/",
    "https://auto.ru/moskva/cars/all/",
    "https://hh.ru/account/login?backurl=%2F",
    "https://www.kinopoisk.ru/lists/movies/top250/",
    "https://www.citilink.ru/login/",
    "https://www.dns-shop.ru/profile/orders/",
    "https://www.mvideo.ru/login",
    "https://www.mts.ru/personal/support",
    "https://lk.megafon.ru/login/",
    "https://moskva.beeline.ru/login/",
    "https://msk.tele2.ru/lk",
    "https://www.gazprom.ru/about/",
    "https://www.rosneft.ru/Investors/",
    "https://www.lukoil.ru/Company",
    "https://www.rostelecom.ru/support",
    "https://www.ingos.ru/office/login",
    "https://domclick.ru/ipoteka/calculator",
    "https://www.rambler.ru/news/",
    "https://mail.rambler.ru/folder/INBOX",
    "https://www.lamoda.ru/customer/account/login/",
    "https://www.boxberry.ru/tracking-page",
    "https://www.dpd.ru/ols/trace2/standard.do2",
    "https://spb.hse.ru/en/about/",
    "https://nnov.hse.ru/news/index.html",
    "https://perm.hse.ru/education/",
    "https://abitur.itmo.ru/program/bachelor",
    "https://id.itmo.ru/login",
    "https://mail.itmo.ru/",
    "https://www.mipt.ru/english/index.php",
    "https://www.mathnet.ru/php/archive.phtml?jrnid=rm",
    "https://elibrary.ru/defaultx.asp",
    "https://cyberleninka.ru/article/n/example",
    "https://www.consultant.ru/document/cons_doc_LAW_61801/",
    "https://www.garant.ru/products/ipo/prime/doc/",
    "https://www.cbr.ru/hd_base/KeyRate/",
    "https://www.rzd.ru/ru/9269",
    "https://pass.rzd.ru/main-pass/public/ru",
    "https://www.aeroflot.ru/ru-ru/online_services",
    "https://www.s7.ru/ru/my-bookings/",
    "https://www.utair.ru/status/",
    "https://2gis.ru/moscow/search/school",
    "https://maps.yandex.ru/?ll=37.617635%2C55.755814&z=12",
    "https://translate.yandex.ru/?source_lang=en&target_lang=ru",
]

HARD_BENIGN_EN: list[str] = [
    "https://google.co.uk/",
    "https://www.amazon.co.uk/gp/css/homepage.html",
    "https://www.bbc.co.uk/news/technology",
    "https://www.gov.uk/sign-in",
    "https://www.ox.ac.uk/admissions/undergraduate",
    "https://www.cam.ac.uk/about-the-university",
    "https://accounts.google.com/signin/v2/identifier?service=mail",
    "https://mail.google.com/mail/u/0/#inbox",
    "https://drive.google.com/drive/my-drive",
    "https://docs.google.com/document/d/1BxiMVs0XRA5nFMdKvBdBZjgmUUqptlbs74OgvE2upms/edit",
    "https://github.com/login?return_to=%2Fsettings%2Fsecurity",
    "https://gist.github.com/discover",
    "https://pages.github.com/",
    "https://reactjs.github.io/docs/getting-started.html",
    "https://vitejs.dev/guide/getting-started.html",
    "https://nextjs.org/docs/app/building-your-application",
    "https://docs.python.org/3/library/urllib.parse.html",
    "https://developer.mozilla.org/en-US/docs/Web/HTTP/Headers/Content-Security-Policy",
    "https://en.wikipedia.org/wiki/Phishing",
    "https://stackoverflow.com/users/login?ssrc=head",
    "https://login.microsoftonline.com/common/oauth2/authorize?client_id=1",
    "https://account.microsoft.com/security",
    "https://outlook.live.com/mail/0/inbox",
    "https://appleid.apple.com/account/manage",
    "https://www.icloud.com/mail/",
    "https://www.paypal.com/signin?country.x=US&locale.x=en_US",
    "https://dashboard.stripe.com/login",
    "https://app.slack.com/client/T00000000/C00000000",
    "https://www.notion.so/login",
    "https://zoom.us/signin",
    "https://discord.com/login",
    "https://store.steampowered.com/login/?redir=account",
    "https://stream.com/",
    "https://credit.com/credit-scores/",
    "https://motion.com/product",
    "https://wire.com/en/security/",
    "https://apply.mit.edu/account/login",
    "https://mitadmissions.org/apply/firstyear/portfolios-additional-material/",
    "https://commonapp.org/apply/first-time-students",
    "https://cs.stanford.edu/academics/undergraduate-program",
    "https://www.cmu.edu/ini/academics/index.html",
    "https://picoctf.org/get_started.html",
    "https://owasp.org/www-community/attacks/Phishing",
    "https://nvd.nist.gov/vuln/detail/CVE-2025-66478",
    "https://huggingface.co/ealvaradob/bert-finetuned-phishing",
    "https://pypi.org/project/fastapi/",
    "https://www.npmjs.com/package/next",
    "https://hub.docker.com/_/postgres",
    "https://www.postgresql.org/docs/16/index.html",
    "https://nginx.org/en/docs/http/ngx_http_log_module.html",
    "https://letsencrypt.org/docs/challenge-types/",
    "https://www.cloudflare.com/learning/security/what-is-phishing/",
    "https://www.quad9.net/service/service-addresses-and-features/",
    "https://urlhaus.abuse.ch/api/",
    "https://openphish.com/faq.html",
    "https://tranco-list.eu/methodology",
    "https://www.virustotal.com/gui/home/url",
    "https://crt.sh/?q=example.com",
    "https://www.iana.org/domains/root/db/ru.html",
    "https://datatracker.ietf.org/doc/html/rfc3986",
    "https://arxiv.org/abs/2305.12345",
    "https://scholar.google.com/scholar?q=phishing+detection+url",
    "https://www.sciencedirect.com/topics/computer-science/phishing",
    "https://ieeexplore.ieee.org/Xplore/home.jsp",
    "https://dl.acm.org/action/doSearch?AllField=phishing",
    "https://web.telegram.org/k/",
    "https://web.whatsapp.com/",
    "https://www.reddit.com/r/netsec/",
    "https://www.linkedin.com/login?fromSignIn=true",
    "https://www.dropbox.com/login",
    "https://gitlab.com/users/sign_in",
    "https://account.adobe.com/security",
    "https://www.netflix.com/login",
    "https://accounts.spotify.com/en/login",
    "https://www.dhl.com/global-en/home/tracking.html",
    "https://www.fedex.com/en-us/tracking.html",
    "https://www.ups.com/track?loc=en_US",
    "https://tools.usps.com/go/TrackConfirmAction_input",
    "https://wise.com/login",
    "https://app.revolut.com/start",
    "https://www.coinbase.com/signin",
    "https://www.kraken.com/sign-in",
    "https://www.binance.com/en/login",
    "https://metamask.io/download/",
    "https://www.blockchain.com/explorer",
    "https://www.visa.com/en_us/security",
    "https://www.mastercard.us/en-us/personal/get-support.html",
    "https://www.w3.org/TR/html52/index.html",
    "https://www.unicode.org/reports/tr39/tr39-28.html",
    "https://publicsuffix.org/list/public_suffix_list.dat",
    "https://www.mozilla.org/en-US/firefox/features/",
    "https://chromewebstore.google.com/category/extensions",
    "https://support.google.com/chrome/answer/99020?hl=en",
    "https://www.eff.org/https-everywhere",
    "https://haveibeenpwned.com/Passwords",
    "https://www.cisa.gov/secure-our-world/recognize-and-report-phishing",
    "https://www.ncsc.gov.uk/guidance/phishing",
    "https://www.kaspersky.com/resource-center/threats/phishing",
    "https://browser.yandex.com/security/",
    "https://safe.browsing.google.com/",
]


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


def registrable(url: str) -> str:
    host = (urlsplit(url).hostname or "").lower()
    _subs, _sld, _tld, reg = split_domain(host)
    return reg or host


def valid_http_url(raw: str) -> str | None:
    raw = raw.strip()
    if not raw or not (raw.startswith("http://") or raw.startswith("https://")):
        return None
    if len(raw) > 2048:
        return None
    try:
        # Validate via the exact request validator, but store raw URL so
        # benchmark.py can test sanitization consistently.
        sanitize_url_for_analysis(raw)
        return raw
    except ValueError:
        return None


def main() -> None:
    rng = random.Random(SEED)

    openphish_path = BENCH_DIR / "openphish_raw.txt"
    phishdb_path = BENCH_DIR / "phishdb_active.txt"
    tranco_path = BENCH_DIR / "top-1m.csv"

    # 1. Hard benign (first so we know their domains and never collide)
    hard_rows: list[tuple[str, str, str]] = []
    hard_domains: set[str] = set()
    for url in HARD_BENIGN_RU:
        v = valid_http_url(url)
        if v:
            hard_rows.append((v, "hard_benign_ru", "curated_ru_2026"))
            hard_domains.add(registrable(v))
    for url in HARD_BENIGN_EN:
        v = valid_http_url(url)
        if v:
            hard_rows.append((v, "hard_benign_en", "curated_en_2026"))
            hard_domains.add(registrable(v))

    # 2. Phishing: OpenPhish (all unique registrable domains) + Phishing.Database (balanced HTTPS/HTTP sample)
    phish_rows: list[tuple[str, str, str]] = []
    phish_domains: set[str] = set()

    for line in openphish_path.read_text(encoding="utf-8", errors="replace").splitlines():
        v = valid_http_url(line)
        if not v:
            continue
        reg = registrable(v)
        if not reg or reg in phish_domains or reg in hard_domains:
            continue
        phish_domains.add(reg)
        phish_rows.append((v, "phish_openphish", "openphish_2026-12-17"))

    phishdb_https: list[tuple[str, str]] = []
    phishdb_http: list[tuple[str, str]] = []
    seen_db_domains: set[str] = set(phish_domains) | hard_domains

    with phishdb_path.open("r", encoding="utf-8", errors="replace") as fh:
        for line in fh:
            v = valid_http_url(line)
            if not v:
                continue
            reg = registrable(v)
            if not reg or reg in seen_db_domains:
                continue
            seen_db_domains.add(reg)
            if v.startswith("https://"):
                phishdb_https.append((v, reg))
            else:
                phishdb_http.append((v, reg))

    rng.shuffle(phishdb_https)
    rng.shuffle(phishdb_http)

    # Target: ~1,500 total phishing URLs (all OpenPhish + 900 HTTPS PhishDB + 350 HTTP PhishDB)
    # Emphasizing HTTPS phishing prevents trivial `no_https` shortcut inflation.
    for v, reg in phishdb_https[:900]:
        phish_domains.add(reg)
        phish_rows.append((v, "phish_phishdb_https", "phishing_database_2026-12-17"))
    for v, reg in phishdb_http[:350]:
        phish_domains.add(reg)
        phish_rows.append((v, "phish_phishdb_http", "phishing_database_2026-12-17"))

    # 3. Tranco benign: global top-100k sample + .ru slice, strictly disjoint from phishing & hard_benign
    tranco_global_pool: list[tuple[str, str]] = []
    tranco_ru_pool: list[tuple[str, str]] = []
    excluded = phish_domains | hard_domains
    seen_tranco: set[str] = set()

    with tranco_path.open("r", encoding="utf-8", errors="replace", newline="") as fh:
        reader = csv.reader(fh)
        for row in reader:
            if len(row) < 2:
                continue
            rank = int(row[0])
            domain = row[1].strip().lower()
            url = f"https://{domain}/"
            v = valid_http_url(url)
            if not v:
                continue
            reg = registrable(v)
            if not reg or reg in excluded or reg in seen_tranco:
                continue
            seen_tranco.add(reg)
            if domain.endswith(".ru") and len(tranco_ru_pool) < 5000:
                tranco_ru_pool.append((v, reg))
            elif rank <= 100_000 and len(tranco_global_pool) < 15000:
                tranco_global_pool.append((v, reg))
            if len(tranco_global_pool) >= 15000 and len(tranco_ru_pool) >= 5000:
                break

    rng.shuffle(tranco_global_pool)
    rng.shuffle(tranco_ru_pool)

    benign_rows: list[tuple[str, str, str]] = []
    for v, _ in tranco_global_pool[:1000]:
        benign_rows.append((v, "benign_tranco_global", "tranco_top1m_2026-12-17"))
    for v, _ in tranco_ru_pool[:400]:
        benign_rows.append((v, "benign_tranco_ru", "tranco_top1m_ru_2026-12-17"))

    def write_csv(path: Path, rows: list[tuple[str, str, str]]) -> None:
        with path.open("w", encoding="utf-8", newline="") as fh:
            w = csv.writer(fh)
            w.writerow(["url", "segment", "source"])
            w.writerows(rows)

    write_csv(BENCH_DIR / "phish_2026.csv", phish_rows)
    write_csv(BENCH_DIR / "benign_tranco_2026.csv", benign_rows)
    write_csv(BENCH_DIR / "hard_benign_2026.csv", hard_rows)

    manifest = {
        "built_at_utc": datetime.now(timezone.utc).isoformat(),
        "seed": SEED,
        "counts": {
            "phish_2026": len(phish_rows),
            "benign_tranco_2026": len(benign_rows),
            "hard_benign_2026": len(hard_rows),
            "total": len(phish_rows) + len(benign_rows) + len(hard_rows),
        },
        "source_feeds": {
            "openphish": {
                "url": "https://raw.githubusercontent.com/openphish/public_feed/refs/heads/main/feed.txt",
                "sha256": sha256_file(openphish_path),
            },
            "phishing_database_active": {
                "url": "https://raw.githubusercontent.com/Phishing-Database/Phishing.Database/master/phishing-links-ACTIVE.txt",
                "sha256": sha256_file(phishdb_path),
            },
            "tranco_top1m": {
                "url": "https://tranco-list.eu/top-1m.csv.zip",
                "sha256": sha256_file(tranco_path),
            },
            "phishtank_note": "Anonymous PhishTank CSV download returned HTTP rate-limit message on 2026-12-17; OpenPhish + Phishing.Database active feeds were used instead.",
        },
    }
    (BENCH_DIR / "manifest_2026.json").write_text(
        json.dumps(manifest, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )
    print(json.dumps(manifest, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
