"""
URL feature extraction — mirrors extension/src/entities/analysis logic.
All features must stay in sync with the TypeScript implementation.

IMPORTANT: detection runs on the Unicode host. Browsers / urllib hand us IDN
hosts in punycode (`сбербанк.рф` → `xn--…`), which hides the Cyrillic
homoglyphs we need to catch, so every `xn--` label is decoded back first.
"""

import math
import re
import ipaddress
from dataclasses import dataclass
from urllib.parse import parse_qsl, urlparse

import tldextract

# Feature extraction is part of a request and must never trigger a background
# Public Suffix List download. The bundled snapshot is deterministic, works in
# offline deployments, and avoids an undeclared third-party network call.
TLD_EXTRACT = tldextract.TLDExtract(cache_dir=None, suffix_list_urls=())

# Visual homoglyph map — characters that look Latin but are not. Kept in sync
# with packages/guard-core/src/shared/brands.ts (CYRILLIC_TO_LATIN_MAP); the CI
# parity test fails if they drift. Covers Cyrillic, Greek, and fullwidth Latin.
CYRILLIC_TO_LATIN: dict[str, str] = {
    # Cyrillic
    "а": "a", "е": "e", "о": "o", "р": "p", "с": "c", "у": "y",
    "х": "x", "ѕ": "s", "і": "i", "ј": "j", "ԁ": "d", "һ": "h",
    "А": "A", "В": "B", "Е": "E", "К": "K", "М": "M", "Н": "H",
    "О": "O", "Р": "P", "С": "C", "Т": "T", "У": "Y", "Х": "X",
    "ї": "i", "ӓ": "a", "ё": "e",
    # Greek
    "ο": "o", "α": "a", "ε": "e", "ρ": "p", "ν": "v", "υ": "u",
    "ι": "i", "κ": "k", "χ": "x", "τ": "t", "ς": "c", "μ": "u",
    "Α": "A", "Β": "B", "Ε": "E", "Ζ": "Z", "Η": "H", "Ι": "I",
    "Κ": "K", "Μ": "M", "Ν": "N", "Ο": "O", "Ρ": "P", "Τ": "T",
    "Υ": "Y", "Χ": "X",
    # Fullwidth Latin
    "ａ": "a", "ｂ": "b", "ｃ": "c", "ｄ": "d", "ｅ": "e", "ｆ": "f",
    "ｇ": "g", "ｈ": "h", "ｉ": "i", "ｊ": "j", "ｋ": "k", "ｌ": "l",
    "ｍ": "m", "ｎ": "n", "ｏ": "o", "ｐ": "p", "ｑ": "q", "ｒ": "r",
    "ｓ": "s", "ｔ": "t", "ｕ": "u", "ｖ": "v", "ｗ": "w", "ｘ": "x",
    "ｙ": "y", "ｚ": "z",
}

# Phonetic transliteration (full alphabet) — ONLY for brand impersonation.
CYRILLIC_TRANSLIT: dict[str, str] = {
    "а": "a", "б": "b", "в": "v", "г": "g", "д": "d", "е": "e", "ё": "e",
    "ж": "zh", "з": "z", "и": "i", "й": "i", "к": "k", "л": "l", "м": "m",
    "н": "n", "о": "o", "п": "p", "р": "r", "с": "s", "т": "t", "у": "u",
    "ф": "f", "х": "h", "ц": "c", "ч": "ch", "ш": "sh", "щ": "sch", "ъ": "",
    "ы": "y", "ь": "", "э": "e", "ю": "yu", "я": "ya", "і": "i", "ј": "j",
    "ѕ": "s",
}

CYRILLIC_RE = re.compile(r"[Ѐ-ӿԀ-ԯ]")

# Kept in sync with packages/guard-core/src/shared/brands.ts. The international
# payment and tech brands are load-bearing: the courses teach paypa1.com and
# micros0ft-alerts.com as the canonical phishing examples, and the detector
# must not contradict its own curriculum.
TOP_RU_BRANDS: list[str] = [
    # Russian banks / gov / retail / telecom / media / logistics
    "sberbank", "sber", "tinkoff", "tbank", "vtb", "alfabank", "raiffeisen",
    "gosuslugi", "mos", "nalog", "pfr", "fssp", "fss", "esia",
    "gazprombank", "otkritie", "pochtabank", "rosbank", "mkb",
    "sovcombank", "rshb", "psbank", "uralsib", "promsvyazbank",
    "absolutbank", "citimoscow",
    "yandex", "vk", "ok", "mail", "rambler",
    "ozon", "wildberries", "avito", "domclick", "cdek",
    "youla", "lamoda", "mvideo", "eldorado", "citilink", "dns-shop",
    "svyaznoy", "boxberry", "pochta", "dpd", "sberlogistics",
    "lenta", "pinterest",
    "rostelecom", "megafon", "mts", "beeline", "tele2",
    "gazprom", "lukoil", "rosneft", "sberinsurance", "ingos",
    "mvd", "fsb", "minzdrav", "rosreestr", "egov",
    "rbc", "kommersant", "ria", "interfax",
    # Global messengers and social
    "google", "microsoft", "apple", "amazon", "facebook",
    "instagram", "twitter", "telegram", "whatsapp", "youtube",
    "linkedin", "discord", "tiktok", "snapchat", "reddit",
    # Global tech and cloud
    "outlook", "office365", "icloud", "dropbox", "github",
    "gitlab", "adobe", "zoom", "slack", "notion",
    "netflix", "spotify", "steam", "epicgames", "roblox",
    # Global payments and finance — the classic phishing targets
    "paypal", "stripe", "revolut", "wise", "visa", "mastercard",
    "coinbase", "binance", "metamask", "blockchain", "kraken",
    # Global shipping
    "dhl", "fedex", "ups", "usps",
]
BRAND_SET = set(TOP_RU_BRANDS)

GENERIC_SUBDOMAIN_BRANDS: set[str] = {"mail", "ok", "mos", "ria", "ups", "dpd"}

FILE_EXTENSIONS_NOT_TLDS: set[str] = {
    "html", "htm", "php", "asp", "aspx", "jsp", "js", "mjs", "cjs", "css",
    "png", "jpg", "jpeg", "gif", "svg", "webp", "ico", "pdf", "doc", "docx",
    "xls", "xlsx", "ppt", "pptx", "txt", "xml", "json", "csv", "zip", "tar",
    "gz", "mp4", "mp3", "woff", "woff2", "map", "md", "exe", "msi", "dmg", "apk",
}

OFFICIAL_BRAND_DOMAINS: set[str] = {
    # Russian banks
    "sberbank.ru", "sber.ru", "сбербанк.рф", "tinkoff.ru", "tbank.ru", "vtb.ru",
    "alfabank.ru", "raiffeisen.ru", "gazprombank.ru", "otkritie.ru", "pochtabank.ru",
    "rosbank.ru", "mkb.ru", "sovcombank.ru", "rshb.ru", "psbank.ru", "uralsib.ru",
    "promsvyazbank.ru", "absolutbank.ru", "citimoscow.ru",
    # Russian government services
    "gosuslugi.ru", "госуслуги.рф", "nalog.ru", "nalog.gov.ru", "pfr.gov.ru",
    "fss.ru", "mos.ru", "esia.gosuslugi.ru", "fssp.gov.ru", "mvd.ru", "мвд.рф",
    "fsb.ru", "фсб.рф", "minzdrav.gov.ru", "минздрав.рф", "rosreestr.gov.ru",
    "росреестр.рф", "egov.kz", "президент.рф", "правительство.рф",
    # Russian energy and media
    "gazprom.ru", "lukoil.ru", "rosneft.ru", "sberinsurance.ru", "ingos.ru",
    "domclick.ru", "rostelecom.ru", "rbc.ru", "kommersant.ru", "interfax.ru",
    # Russian marketplaces, retail, telecom
    "ozon.ru", "wildberries.ru", "avito.ru", "youla.ru", "lamoda.ru", "mvideo.ru",
    "eldorado.ru", "citilink.ru", "dns-shop.ru", "svyaznoy.ru", "beeline.ru",
    "megafon.ru", "mts.ru", "tele2.ru",
    # Russian portals and media
    "yandex.ru", "yandex.com", "mail.ru", "vk.com", "vk.ru", "ok.ru",
    "rambler.ru", "lenta.ru", "ria.ru",
    # Russian logistics
    "cdek.ru", "boxberry.ru", "pochta.ru", "почта.рф", "dpd.ru", "sberlogistics.ru",
    # Global messengers and social
    "telegram.org", "t.me", "whatsapp.com", "instagram.com", "facebook.com",
    "twitter.com", "linkedin.com", "discord.com", "tiktok.com", "snapchat.com",
    "reddit.com", "pinterest.com",
    # Global tech and cloud
    "youtube.com", "google.com", "google.ru", "google.co.uk", "apple.com",
    "microsoft.com", "amazon.com", "amazon.co.uk", "outlook.com", "office365.com",
    "icloud.com", "dropbox.com", "github.com", "gitlab.com", "adobe.com",
    "zoom.us", "slack.com", "notion.so", "netflix.com", "spotify.com",
    "steam.com", "steampowered.com", "epicgames.com", "roblox.com",
    # Global payments and finance
    "paypal.com", "stripe.com", "revolut.com", "wise.com", "visa.com",
    "mastercard.com", "coinbase.com", "binance.com", "metamask.io",
    "blockchain.com", "kraken.com",
    # Global shipping
    "dhl.com", "fedex.com", "ups.com", "usps.com",
}

MULTI_LABEL_PUBLIC_SUFFIXES: set[str] = {
    "co.uk", "org.uk", "ac.uk", "gov.uk", "me.uk", "net.uk",
    "com.ru", "org.ru", "net.ru", "gov.ru", "msk.ru", "spb.ru",
    "edu.ru", "ac.ru", "mil.ru", "int.ru", "pp.ru",
    "com.ua", "org.ua", "net.ua", "gov.ua", "kiev.ua",
    "com.au", "org.au", "net.au", "gov.au", "edu.au",
    "co.jp", "ne.jp", "or.jp", "go.jp", "ac.jp",
    "com.br", "org.br", "gov.br",
    "com.cn", "org.cn", "gov.cn",
    "co.in", "org.in", "gov.in",
    "com.tr", "org.tr", "gov.tr",
    "co.nz", "co.za", "com.mx", "com.ar", "com.sg", "com.hk",
    "com.tw", "co.kr", "co.il", "com.pl", "eu.org",
}


def split_domain(hostname: str) -> tuple[list[str], str, str, str]:
    """Mirrors packages/guard-core/src/shared/domain.ts::splitDomain."""
    cleaned = hostname.lower().rstrip(".")
    parts = [p for p in cleaned.split(".") if p]
    if len(parts) <= 1:
        sld = parts[0] if parts else ""
        return [], sld, "", sld
    if len(parts) >= 3:
        last_two = f"{parts[-2]}.{parts[-1]}"
        if last_two in MULTI_LABEL_PUBLIC_SUFFIXES:
            sld = parts[-3]
            return parts[:-3], sld, last_two, f"{sld}.{last_two}"
    sld, tld = parts[-2], parts[-1]
    return parts[:-2], sld, tld, f"{sld}.{tld}"

SUSPICIOUS_WORDS: set[str] = {
    "login", "signin", "account", "secure", "security", "verify", "verification",
    "update", "confirm", "password", "passwd", "credential", "banking", "bank",
    "payment", "pay", "billing", "invoice", "wallet", "card", "credit", "debit",
    "support", "help", "service", "center", "official", "auth", "authenticate",
    "recovery", "restore", "unlock", "reset", "activate",
    "vhod", "вход", "lichniy", "kabinet", "oplata", "platezh",
}

SUSPICIOUS_TLDS: set[str] = {
    "tk", "ml", "ga", "cf", "gq", "xyz", "top", "club", "online",
    "site", "website", "space", "fun", "host", "click", "link", "work",
    "uno", "rest", "bid", "trade", "loan", "win", "racing", "review",
    "download", "accountant", "date", "faith", "men", "party",
}

FREE_HOSTING_DOMAINS: set[str] = {
    "github.io", "gitlab.io", "netlify.app", "vercel.app", "pages.dev",
    "web.app", "firebaseapp.com", "glitch.me", "000webhostapp.com",
    "weebly.com", "wixsite.com", "wordpress.com", "blogspot.com",
    "neocities.org", "surge.sh", "render.com", "railway.app",
    "pythonanywhere.com", "repl.co", "replit.dev",
}

URL_SHORTENERS = {"bit.ly", "goo.gl", "t.co", "tinyurl.com", "ow.ly", "is.gd", "buff.ly", "clck.ru", "vk.cc", "cutt.ly", "rb.gy", "shorturl.at", "t.me", "u.to"}
DANGEROUS_EXTENSIONS = {".exe", ".scr", ".bat", ".cmd", ".pif", ".msi", ".apk", ".dmg", ".jar", ".vbs", ".ps1", ".hta", ".lnk"}
CREDENTIAL_PARAMS = {"token", "password", "passwd", "pwd", "auth", "session", "sessionid", "key", "secret", "access_token", "api_key", "apikey", "otp", "pin"}


@dataclass
class UrlFeatures:
    # IDN / homoglyph
    idn_homograph: bool
    mixed_script: bool
    has_cyrillic: bool
    has_punycode: bool

    # Brand impersonation
    brand_impersonation: bool
    impersonated_brand: str

    # Typosquatting
    is_typosquat: bool
    nearest_brand: str
    typosquat_distance: int

    # Advanced
    is_leet_squat: bool
    leet_brand: str
    has_brand_token: bool
    brand_token: str
    brand_token_via_leet: bool
    has_excessive_encoding: bool

    # Structure
    has_ip: bool
    is_https: bool
    url_length: int
    domain_length: int
    path_length: int
    subdomain_depth: int
    dot_count: int
    hyphen_count: int

    # Entropy
    domain_entropy: float

    # Suspicious tokens
    has_at_sign: bool
    has_double_slash_redirect: bool
    suspicious_word_count: int
    path_suspicious_words: int
    multiple_domains_in_url: bool

    # TLD
    tld: str
    tld_suspicious: bool
    free_hosting: bool

    # Misc
    has_port: bool
    query_param_count: int
    fragment_present: bool

    # The registrable domain is itself a recognised brand (github.com,
    # google.com). Lets the scorer refuse to let a nervous neural net block a
    # site everyone uses.
    registrable_is_brand: bool

    credential_in_query: bool = False
    dangerous_extension: bool = False
    is_url_shortener: bool = False
    is_tld_swap: bool = False
    has_hex_encoding: bool = False
    has_base64_in_path: bool = False
    non_standard_port: bool = False
    has_data_uri: bool = False
    has_suspicious_scheme: bool = False
    is_encoded_ip: bool = False


def punycode_to_unicode(host: str) -> str:
    """Decode every xn-- label back to Unicode; leave bad labels untouched."""
    out: list[str] = []
    for label in host.split("."):
        if label.lower().startswith("xn--"):
            try:
                out.append(label[4:].encode("ascii").decode("punycode"))
            except Exception:
                out.append(label)
        else:
            out.append(label)
    return ".".join(out)


def transliterate(text: str) -> str:
    return "".join(CYRILLIC_TRANSLIT.get(ch, ch) for ch in text)


def visual_normalize(text: str) -> str:
    return "".join(CYRILLIC_TO_LATIN.get(ch, ch) for ch in text)


def shannon_entropy(s: str) -> float:
    if not s:
        return 0.0
    freq = {c: s.count(c) / len(s) for c in set(s)}
    return -sum(p * math.log2(p) for p in freq.values())


def levenshtein(a: str, b: str) -> int:
    if a == b:
        return 0
    if len(a) < len(b):
        a, b = b, a
    prev = list(range(len(b) + 1))
    for i, ca in enumerate(a):
        curr = [i + 1]
        for j, cb in enumerate(b):
            curr.append(min(prev[j + 1] + 1, curr[j] + 1, prev[j] + (ca != cb)))
        prev = curr
    return prev[-1]


def _has_cyrillic(text: str) -> bool:
    return bool(CYRILLIC_RE.search(text))


def _has_latin(text: str) -> bool:
    return any(c.isascii() and c.isalpha() for c in text)


def _has_confusable(text: str) -> bool:
    """Any character that impersonates a Latin letter (Cyrillic/Greek/fullwidth)."""
    return any(ch in CYRILLIC_TO_LATIN for ch in text)


def detect_idn(unicode_host: str, has_punycode: bool) -> tuple[bool, bool, bool]:
    """Returns (is_homograph, mixed_script, has_cyrillic) on a Unicode host."""
    has_cyrillic = _has_cyrillic(unicode_host)
    labels = unicode_host.split(".")
    tld = labels[-1] if len(labels) >= 2 else ""
    is_native_cyrillic_tld = _has_cyrillic(tld) and not _has_latin(tld)

    # A label mixing real Latin with a confusable char (sberbаnk, paypαl).
    mixed_script = any(_has_confusable(lbl) and _has_latin(lbl) for lbl in labels)
    if mixed_script:
        return True, True, has_cyrillic

    # An all-confusable label that is a pure-Latin visual look-alike on a
    # non-Cyrillic TLD (avoids false positives on native `.рф` words like `орех.рф`).
    if not is_native_cyrillic_tld:
        for lbl in labels:
            if _has_confusable(lbl) and not _has_latin(lbl):
                norm = visual_normalize(lbl)
                if norm != lbl and re.fullmatch(r"[a-z0-9-]+", norm):
                    return True, False, has_cyrillic

    return False, False, has_cyrillic


def detect_brand_impersonation(unicode_host: str) -> tuple[bool, str]:
    """Cyrillic-spelled brand or brand-in-subdomain. Returns (flag, brand)."""
    normalized_host = re.sub(r"^www\.", "", unicode_host)
    subdomains, sld, _tld, registrable_domain = split_domain(normalized_host)

    if _has_cyrillic(sld) and registrable_domain not in OFFICIAL_BRAND_DOMAINS:
        core = re.sub(r"[^a-z0-9]", "", transliterate(sld).lower())
        if core in BRAND_SET:
            return True, core

    if subdomains and registrable_domain not in OFFICIAL_BRAND_DOMAINS:
        for lbl in subdomains:
            core = re.sub(r"[^a-z0-9]", "", transliterate(lbl).lower())
            if core in BRAND_SET and core not in GENERIC_SUBDOMAIN_BRANDS:
                return True, core

    return False, ""


LEET_MAP: dict[str, str] = {
    "0": "o", "1": "l", "3": "e", "4": "a", "5": "s",
    "6": "b", "7": "t", "8": "b", "9": "g", "$": "s", "@": "a",
    "|": "l", "!": "i",
}


def _de_leet(text: str) -> str:
    return "".join(LEET_MAP.get(ch, ch) for ch in text)


def detect_leet_squat(unicode_host: str) -> tuple[bool, str]:
    """Digit/symbol-substitution typosquat: paypa1, g00gle, sb3rbank."""
    _subs, raw, _tld, _reg = split_domain(re.sub(r"^www\.", "", unicode_host))
    if not re.search(r"[0-9$@|!]", raw):
        return False, ""
    norm = re.sub(r"[^a-z0-9]", "", transliterate(_de_leet(raw)).lower())
    if len(norm) < 4:
        return False, ""
    best, best_dist = "", 999
    for brand in TOP_RU_BRANDS:
        d = levenshtein(norm, brand)
        if d < best_dist:
            best_dist, best = d, brand
    threshold = 0 if len(best) <= 5 else 1
    return best_dist <= threshold, best


def detect_brand_token(unicode_host: str) -> tuple[bool, str, bool]:
    """
    Brand embedded as a token: sberbank-online.ru, login-tinkoff.com.
    Returns (found, brand, via_leet). `via_leet` is True when the token only
    matched after de-leeting (micros0ft) — deliberate evasion, scored higher.
    """
    _subs, sld, _tld, _reg = split_domain(re.sub(r"^www\.", "", unicode_host))
    translit = transliterate(sld)
    if re.sub(r"[^a-z0-9]", "", translit) in BRAND_SET:
        return False, "", False
    tokens = [t for t in re.split(r"[-_.]", translit) if len(t) >= 3]
    if len(tokens) < 2:
        return False, "", False
    for token in tokens:
        if token in BRAND_SET:
            return True, token, False
        de_leeted = re.sub(r"[^a-z0-9]", "", _de_leet(token))
        if de_leeted != token and de_leeted in BRAND_SET:
            return True, de_leeted, True
    return False, "", False


def has_excessive_encoding(raw_url: str) -> bool:
    encoded = len(re.findall(r"%[0-9a-fA-F]{2}", raw_url))
    double_encoded = bool(re.search(r"%25[0-9a-fA-F]{2}", raw_url))
    return encoded > 6 or double_encoded


def detect_typosquat(unicode_host: str) -> tuple[bool, str, int]:
    """Returns (is_typosquat, nearest_brand, distance) on a Unicode host."""
    _subs, raw, _tld, _reg = split_domain(re.sub(r"^www\.", "", unicode_host))
    domain = re.sub(r"[^a-z0-9]", "", transliterate(raw).lower())
    if not domain or domain in BRAND_SET:
        return False, domain if domain in BRAND_SET else "", 0

    best_brand = ""
    best_dist = 999
    for brand in TOP_RU_BRANDS:
        if len(brand) < 6:
            continue
        d = levenshtein(domain, brand)
        if d < best_dist:
            best_dist = d
            best_brand = brand

    if not best_brand:
        return False, "", 999

    threshold = 1 if len(best_brand) == 6 else 2
    return 0 < best_dist <= threshold and len(domain) >= 5, best_brand, best_dist


def extract_features(raw_url: str) -> UrlFeatures:
    try:
        parsed = urlparse(raw_url if "://" in raw_url else f"https://{raw_url}")
    except Exception:
        parsed = urlparse("https://unknown")

    raw_host = (parsed.hostname or "").lower()
    # WHATWG URL canonicalizes decimal and hex IPv4 spellings before the TS
    # scorer sees them. urllib does not, so normalize them here as well.
    if re.fullmatch(r"\d{8,12}|0x[0-9a-f]+", raw_host):
        try:
            raw_host = str(ipaddress.IPv4Address(int(raw_host, 0 if raw_host.startswith("0x") else 10)))
        except (ValueError, OverflowError):
            pass
    has_punycode = "xn--" in raw_host or "xn--" in raw_host.encode("idna").decode("ascii")
    unicode_host = punycode_to_unicode(raw_host)
    path = parsed.path or ""
    query = parsed.query or ""

    subdomains, _domain, tld, registrable_domain = split_domain(unicode_host)
    last_tld_label = tld.split(".")[-1] if tld else ""

    is_homograph, mixed_script, has_cyrillic = detect_idn(unicode_host, has_punycode)
    brand_imp, imp_brand = detect_brand_impersonation(unicode_host)
    is_typosquat, nearest_brand, typo_dist = detect_typosquat(unicode_host)
    is_leet_squat, leet_brand = detect_leet_squat(unicode_host)
    has_brand_token, brand_token, brand_token_via_leet = detect_brand_token(unicode_host)
    excessive_encoding = has_excessive_encoding(raw_url)

    has_ip = bool(
        re.fullmatch(r"\d{1,3}(\.\d{1,3}){3}", raw_host)
        or re.fullmatch(r"\[?[0-9a-f:]*:[0-9a-f:]*:[0-9a-f:]*\]?", raw_host, re.IGNORECASE)
    )
    is_https = parsed.scheme == "https"
    subdomain_depth = len(subdomains)

    url_lower = raw_url.lower()
    susp_in_url = sum(1 for w in SUSPICIOUS_WORDS if w in url_lower)
    susp_in_path = sum(1 for w in SUSPICIOUS_WORDS if w in path.lower())

    domain_pattern = re.compile(r"[a-z0-9-]+\.[a-z]{2,}", re.IGNORECASE)
    domain_matches = [
        m for m in domain_pattern.findall(raw_url)
        if m.rsplit(".", 1)[-1].lower() not in FILE_EXTENSIONS_NOT_TLDS
    ]
    multiple_domains = len(domain_matches) > 1

    free = any(unicode_host.endswith(fh) for fh in FREE_HOSTING_DOMAINS)
    port = parsed.port
    dangerous_extension = any(path.lower().endswith(ext) for ext in DANGEROUS_EXTENSIONS)
    has_base64_in_path = any(
        len(segment) >= 24 and re.fullmatch(r"[A-Za-z0-9+/_-]+={0,2}", segment)
        and re.search(r"[A-Z]", segment) and re.search(r"[a-z]", segment)
        and re.search(r"[0-9]", segment)
        for segment in re.split(r"[/?&=]", path)
    )

    registrable_is_brand = registrable_domain.lower() in OFFICIAL_BRAND_DOMAINS

    return UrlFeatures(
        idn_homograph=is_homograph,
        mixed_script=mixed_script,
        has_cyrillic=has_cyrillic,
        has_punycode=has_punycode,
        brand_impersonation=brand_imp,
        impersonated_brand=imp_brand,
        is_typosquat=is_typosquat,
        nearest_brand=nearest_brand,
        typosquat_distance=typo_dist,
        is_leet_squat=is_leet_squat,
        leet_brand=leet_brand,
        has_brand_token=has_brand_token,
        brand_token=brand_token,
        brand_token_via_leet=brand_token_via_leet,
        has_excessive_encoding=excessive_encoding,
        has_ip=has_ip,
        is_https=is_https,
        url_length=len(raw_url),
        domain_length=len(unicode_host),
        path_length=len(path),
        subdomain_depth=subdomain_depth,
        dot_count=raw_host.count("."),
        hyphen_count=unicode_host.count("-"),
        domain_entropy=shannon_entropy(unicode_host.replace(".", "")),
        has_at_sign="@" in raw_url,
        has_double_slash_redirect="//" in path,
        suspicious_word_count=susp_in_url,
        path_suspicious_words=susp_in_path,
        multiple_domains_in_url=multiple_domains,
        tld=tld,
        tld_suspicious=last_tld_label in SUSPICIOUS_TLDS,
        free_hosting=free,
        has_port=port is not None,
        query_param_count=len(query.split("&")) if query else 0,
        fragment_present=bool(parsed.fragment),
        registrable_is_brand=registrable_is_brand,
        credential_in_query=any(name.lower() in CREDENTIAL_PARAMS for name, _ in parse_qsl(query, keep_blank_values=True)),
        dangerous_extension=dangerous_extension,
        is_url_shortener=registrable_domain in URL_SHORTENERS,
        is_tld_swap=typo_dist == 0 and last_tld_label in SUSPICIOUS_TLDS,
        has_hex_encoding=bool(re.search(r"%[0-9a-fA-F]{2}", raw_url)),
        has_base64_in_path=has_base64_in_path,
        non_standard_port=port is not None and port not in (80, 443),
        has_data_uri=raw_url.startswith("data:"),
        has_suspicious_scheme=parsed.scheme not in ("http", "https"),
        is_encoded_ip=bool(re.fullmatch(r"0x[0-9a-f]+|\d{8,12}", raw_host)),
    )


def features_to_dict(f: UrlFeatures) -> dict[str, float]:
    """Convert to numeric dict for XGBoost input."""
    return {
        "idn_homograph": float(f.idn_homograph),
        "mixed_script": float(f.mixed_script),
        "has_cyrillic": float(f.has_cyrillic),
        "has_punycode": float(f.has_punycode),
        "brand_impersonation": float(f.brand_impersonation),
        "is_typosquat": float(f.is_typosquat),
        "typosquat_distance": float(f.typosquat_distance),
        "is_leet_squat": float(f.is_leet_squat),
        "has_brand_token": float(f.has_brand_token),
        "has_excessive_encoding": float(f.has_excessive_encoding),
        "has_ip": float(f.has_ip),
        "is_https": float(f.is_https),
        "url_length": float(f.url_length),
        "domain_length": float(f.domain_length),
        "path_length": float(f.path_length),
        "subdomain_depth": float(f.subdomain_depth),
        "dot_count": float(f.dot_count),
        "hyphen_count": float(f.hyphen_count),
        "domain_entropy": f.domain_entropy,
        "has_at_sign": float(f.has_at_sign),
        "has_double_slash_redirect": float(f.has_double_slash_redirect),
        "suspicious_word_count": float(f.suspicious_word_count),
        "path_suspicious_words": float(f.path_suspicious_words),
        "multiple_domains_in_url": float(f.multiple_domains_in_url),
        "tld_suspicious": float(f.tld_suspicious),
        "free_hosting": float(f.free_hosting),
        "has_port": float(f.has_port),
        "query_param_count": float(f.query_param_count),
        "fragment_present": float(f.fragment_present),
        "registrable_is_brand": float(f.registrable_is_brand),
    }
