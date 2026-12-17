"""
Reproducible, leakage-resistant ablation benchmark for Safe-Net Guard.

Compares up to three modes on the exact same domain-deduplicated URL dataset:
  1. `rules` — deterministic rule engine (`_rule_score`)
  2. `bert`  — raw upstream BERT-large classifier (`ealvaradob/bert-finetuned-phishing`)
  3. `blend` — hybrid policy (`_blend`)

Anti-leakage & methodology safeguards:
  - Deduplicates URLs by exact string AND optionally by registrable domain
    (default: `--dedup-domain`) so repeated domains from one campaign do not
    inflate recall or precision.
  - Supports separate benign slices (`--benign` for standard Tranco URLs and
    `--hard-benign` for realistic internal/login/file-extension/.rf/subdomain
    URLs) so shortcut overfitting on bare `https://domain/` URLs is exposed.
  - Runs the pinned BERT-large checkpoint once per URL and applies `_blend` to
    the exact same probability, guaranteeing strict apples-to-apples ablation.
  - Reports Precision, Recall, F1, FPR, Balanced Accuracy, Confusion Matrix,
    Wilson 95% confidence intervals, and latency p50 / p95 (ms) at canonical
    policy thresholds (`31` = suspicious+, `70` = danger).
  - Never fabricates BERT results if the checkpoint is unavailable; marks them
    explicitly as `NOT_TESTED`.
"""

from __future__ import annotations

import argparse
import csv
import json
import math
import platform
import statistics
import sys
import time
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Iterable
from urllib.parse import urlsplit

sys.path.insert(0, str(Path(__file__).parent.parent))

from app.features import extract_features, split_domain  # noqa: E402
from app.model import (  # noqa: E402
    HF_MODEL_ID,
    HF_MODEL_REVISION,
    _blend,
    _rule_score,
)
from app.schemas import sanitize_url_for_analysis  # noqa: E402


@dataclass(frozen=True)
class Sample:
    url: str
    label: int  # 1 = phishing, 0 = benign
    segment: str
    source: str
    registrable_domain: str


def wilson_ci(successes: int, total: int, z: float = 1.959964) -> tuple[float, float]:
    if total == 0:
        return 0.0, 0.0
    p = successes / total
    denom = 1.0 + (z * z) / total
    center = (p + (z * z) / (2.0 * total)) / denom
    half = (z * math.sqrt((p * (1.0 - p) + (z * z) / (4.0 * total)) / total)) / denom
    return max(0.0, center - half), min(1.0, center + half)


def percentile(values: list[float], p: float) -> float:
    if not values:
        return 0.0
    ordered = sorted(values)
    k = (len(ordered) - 1) * (p / 100.0)
    f = math.floor(k)
    c = math.ceil(k)
    if f == c:
        return ordered[int(k)]
    return ordered[f] * (c - k) + ordered[c] * (k - f)


def normalize_url_candidate(raw: str) -> str | None:
    url = raw.strip()
    if not url:
        return None
    if "://" not in url:
        url = f"https://{url}"
    try:
        return sanitize_url_for_analysis(url)
    except ValueError:
        return None


def registrable_of(url: str) -> str:
    try:
        host = (urlsplit(url).hostname or "").lower()
    except Exception:
        host = ""
    _subs, _sld, _tld, reg = split_domain(host)
    return reg or host


def load_csv_samples(
    path: Path,
    label: int,
    default_segment: str,
    is_tranco: bool = False,
    limit: int | None = None,
) -> list[Sample]:
    samples: list[Sample] = []
    with path.open("r", encoding="utf-8", errors="replace", newline="") as fh:
        if is_tranco:
            reader = csv.reader(fh)
            for row in reader:
                if not row:
                    continue
                domain = row[1].strip() if len(row) >= 2 else row[0].strip()
                if not domain or domain.lower() == "domain":
                    continue
                norm = normalize_url_candidate(f"https://{domain}/")
                if not norm:
                    continue
                samples.append(
                    Sample(
                        url=norm,
                        label=label,
                        segment=default_segment,
                        source=path.name,
                        registrable_domain=registrable_of(norm),
                    )
                )
                if limit and len(samples) >= limit:
                    break
            return samples

        dict_reader = csv.DictReader(fh)
        if not dict_reader.fieldnames or "url" not in [f.strip().lower() for f in dict_reader.fieldnames]:
            raise ValueError(f"{path} must have a 'url' header column (or pass --tranco for rank,domain files)")
        url_col = next(f for f in dict_reader.fieldnames if f.strip().lower() == "url")
        for row in dict_reader:
            norm = normalize_url_candidate(row.get(url_col) or "")
            if not norm:
                continue
            segment = (row.get("segment") or default_segment).strip() or default_segment
            source = (row.get("source") or path.name).strip() or path.name
            samples.append(
                Sample(
                    url=norm,
                    label=label,
                    segment=segment,
                    source=source,
                    registrable_domain=registrable_of(norm),
                )
            )
            if limit and len(samples) >= limit:
                break
    return samples


def deduplicate(samples: Iterable[Sample], by_domain: bool) -> tuple[list[Sample], int]:
    seen_urls: set[str] = set()
    seen_domains: set[tuple[int, str]] = set()
    kept: list[Sample] = []
    dropped = 0
    for s in samples:
        if s.url in seen_urls:
            dropped += 1
            continue
        if by_domain and s.registrable_domain:
            key = (s.label, s.registrable_domain)
            if key in seen_domains:
                dropped += 1
                continue
            seen_domains.add(key)
        seen_urls.add(s.url)
        kept.append(s)
    return kept, dropped


def compute_metrics(
    labels: list[int],
    scores: list[int],
    threshold: int,
) -> dict:
    tp = tn = fp = fn = 0
    for y, score in zip(labels, scores):
        pred = 1 if score >= threshold else 0
        if y == 1 and pred == 1:
            tp += 1
        elif y == 0 and pred == 0:
            tn += 1
        elif y == 0 and pred == 1:
            fp += 1
        else:
            fn += 1
    pos = tp + fn
    neg = tn + fp
    precision = tp / (tp + fp) if (tp + fp) else 0.0
    recall = tp / pos if pos else 0.0
    fpr = fp / neg if neg else 0.0
    f1 = (2 * precision * recall / (precision + recall)) if (precision + recall) else 0.0
    bal_acc = 0.5 * (recall + (1.0 - fpr)) if (pos and neg) else 0.0
    rec_lo, rec_hi = wilson_ci(tp, pos)
    fpr_lo, fpr_hi = wilson_ci(fp, neg)
    return {
        "threshold": threshold,
        "tp": tp,
        "tn": tn,
        "fp": fp,
        "fn": fn,
        "precision": round(precision, 4),
        "recall": round(recall, 4),
        "recall_ci95": [round(rec_lo, 4), round(rec_hi, 4)],
        "f1": round(f1, 4),
        "fpr": round(fpr, 4),
        "fpr_ci95": [round(fpr_lo, 4), round(fpr_hi, 4)],
        "balanced_accuracy": round(bal_acc, 4),
    }


def load_bert_pipeline(prefer_device: str) -> tuple[object | None, str, str | None]:
    try:
        import torch  # type: ignore[import]
        from transformers import pipeline as hf_pipeline  # type: ignore[import]

        if prefer_device == "auto":
            if torch.cuda.is_available():
                device = "cuda"
            elif getattr(torch.backends, "mps", None) and torch.backends.mps.is_available():
                device = "mps"
            else:
                device = "cpu"
        else:
            device = prefer_device

        pipe = hf_pipeline(
            "text-classification",
            model=HF_MODEL_ID,
            revision=HF_MODEL_REVISION,
            trust_remote_code=False,
            truncation=True,
            max_length=128,
            device=device,
        )
        return pipe, device, None
    except Exception as exc:
        return None, "none", f"{type(exc).__name__}: {exc}"


def bert_phishing_prob(result: dict) -> float:
    label = str(result["label"]).lower()
    confidence = float(result["score"])
    is_phish = label in ("phishing", "label_1", "1", "malicious", "spam", "bad")
    return confidence if is_phish else 1.0 - confidence


def summarize_scores(
    samples: list[Sample],
    scores: list[int],
    latencies_ms: list[float],
    extra: dict | None = None,
) -> dict:
    labels = [s.label for s in samples]
    fp_examples: list[dict] = []
    fn_examples: list[dict] = []
    for s, score in zip(samples, scores):
        if s.label == 0 and score >= 31 and len(fp_examples) < 15:
            fp_examples.append({"url": s.url, "segment": s.segment, "score": score})
        if s.label == 1 and score < 31 and len(fn_examples) < 15:
            fn_examples.append({"url": s.url, "segment": s.segment, "score": score})

    by_segment: dict[str, dict] = {}
    for seg in sorted({s.segment for s in samples}):
        idx = [i for i, s in enumerate(samples) if s.segment == seg]
        seg_labels = [labels[i] for i in idx]
        seg_scores = [scores[i] for i in idx]
        by_segment[seg] = {
            "count": len(idx),
            "at_31": compute_metrics(seg_labels, seg_scores, 31),
            "at_70": compute_metrics(seg_labels, seg_scores, 70),
        }

    out = {
        "status": "OK",
        "overall_at_31": compute_metrics(labels, scores, 31),
        "overall_at_70": compute_metrics(labels, scores, 70),
        "by_segment": by_segment,
        "latency_ms": {
            "p50": round(percentile(latencies_ms, 50), 2),
            "p95": round(percentile(latencies_ms, 95), 2),
            "mean": round(statistics.mean(latencies_ms), 2) if latencies_ms else 0.0,
        },
        "sample_false_positives_at_31": fp_examples,
        "sample_false_negatives_at_31": fn_examples,
    }
    if extra:
        out.update(extra)
    return out


def render_markdown(report: dict) -> str:
    ds = report["dataset"]
    lines = [
        "# Safe-Net Guard — Независимый ablation-бенчмарк (2026)",
        "",
        f"- **Дата прогона (UTC):** `{report['generated_at_utc']}`",
        f"- **Окружение:** `{report['environment']['machine']}` / Python `{report['environment']['python']}` / BERT device: `{report['environment']['bert_device']}`",
        f"- **Объём выборки (после дедупликации по registrable domain):** **{ds['total']} URL** "
        f"(фишинг: **{ds['phishing']}**, легитимные: **{ds['benign']}**, отброшено дублей: `{ds['dropped_duplicates']}`)",
        f"- **Сегменты выборки:** " + ", ".join(f"`{k}`={v}" for k, v in ds["segments"].items()),
        f"- **Зафиксированный чекпоинт BERT:** `{report['model']['id']}@{report['model']['revision']}` *(сторонний чекпоинт; Safe-Net его не обучал)*",
        "",
        "## 1. Сводное сравнение режимов — порог ≥ 31 (`suspicious` + `danger`)",
        "",
        "| Режим | Precision | Recall (95% CI) | F1 | FPR (95% CI) | Balanced Acc | TP / FP / TN / FN | Latency p50 / p95 (ms) |",
        "| --- | ---: | ---: | ---: | ---: | ---: | :---: | ---: |",
    ]
    for mode, res in report["modes"].items():
        if res.get("status") != "OK":
            lines.append(f"| `{mode}` | NOT_TESTED | — | — | — | — | — | — |")
            continue
        m = res["overall_at_31"]
        lat = res["latency_ms"]
        lines.append(
            f"| `{mode}` | {m['precision']:.4f} | "
            f"{m['recall']:.4f} [{m['recall_ci95'][0]:.3f}, {m['recall_ci95'][1]:.3f}] | "
            f"{m['f1']:.4f} | "
            f"{m['fpr']:.4f} [{m['fpr_ci95'][0]:.3f}, {m['fpr_ci95'][1]:.3f}] | "
            f"{m['balanced_accuracy']:.4f} | "
            f"{m['tp']} / {m['fp']} / {m['tn']} / {m['fn']} | "
            f"{lat['p50']} / {lat['p95']} |"
        )

    lines.extend([
        "",
        "## 2. Строгий порог — порог ≥ 70 (`danger` / полноэкранное предупреждение)",
        "",
        "| Режим | Precision | Recall (95% CI) | F1 | FPR (95% CI) | Balanced Acc | TP / FP / TN / FN |",
        "| --- | ---: | ---: | ---: | ---: | ---: | :---: |",
    ])
    for mode, res in report["modes"].items():
        if res.get("status") != "OK":
            lines.append(f"| `{mode}` | NOT_TESTED | — | — | — | — | — |")
            continue
        m = res["overall_at_70"]
        lines.append(
            f"| `{mode}` | {m['precision']:.4f} | "
            f"{m['recall']:.4f} [{m['recall_ci95'][0]:.3f}, {m['recall_ci95'][1]:.3f}] | "
            f"{m['f1']:.4f} | "
            f"{m['fpr']:.4f} [{m['fpr_ci95'][0]:.3f}, {m['fpr_ci95'][1]:.3f}] | "
            f"{m['balanced_accuracy']:.4f} | "
            f"{m['tp']} / {m['fp']} / {m['tn']} / {m['fn']} |"
        )

    lines.extend([
        "",
        "## 3. Разбивка по сегментам (порог ≥ 31: Recall для фишинга / FPR для легитимных)",
        "",
        "| Сегмент | N | `rules` | `bert` | `blend` |",
        "| --- | ---: | ---: | ---: | ---: |",
    ])
    all_segments = sorted(ds["segments"].keys())
    for seg in all_segments:
        is_phish_seg = seg.startswith("phish")
        row_cells = [f"`{seg}`", str(ds["segments"][seg])]
        for mode in ("rules", "bert", "blend"):
            res = report["modes"].get(mode, {})
            if res.get("status") != "OK" or seg not in res.get("by_segment", {}):
                row_cells.append("—")
                continue
            sm = res["by_segment"][seg]["at_31"]
            if is_phish_seg:
                row_cells.append(f"Recall {sm['recall']:.3f} ({sm['tp']}/{sm['tp']+sm['fn']})")
            else:
                row_cells.append(f"FPR {sm['fpr']:.3f} ({sm['fp']}/{sm['tn']+sm['fp']})")
        lines.append("| " + " | ".join(row_cells) + " |")

    if report.get("cpu_single_url_latency_ms"):
        cpu = report["cpu_single_url_latency_ms"]
        lines.extend([
            "",
            "## 4. Замер одиночной задержки BERT-large на CPU (n = " + str(cpu["n"]) + ")",
            "",
            f"- **CPU p50:** `{cpu['p50']} ms`, **CPU p95:** `{cpu['p95']} ms`, **CPU mean:** `{cpu['mean']} ms`",
            f"- *Примечание:* полный прогон выполнен на `{report['environment']['bert_device']}`; этот отдельный замер показывает реальную цену CPU-инференса на сервере без GPU.",
        ])

    lines.extend([
        "",
        "## 5. Примеры ошибок (`blend`, порог ≥ 31) и угрозы валидности",
        "",
    ])
    blend_res = report["modes"].get("blend", {})
    if blend_res.get("status") == "OK":
        fps = blend_res.get("sample_false_positives_at_31", [])[:6]
        fns = blend_res.get("sample_false_negatives_at_31", [])[:6]
        lines.append("### Примеры False Positives (ошибки I рода)")
        if fps:
            for item in fps:
                lines.append(f"- `{item['url']}` (`{item['segment']}`, score={item['score']})")
        else:
            lines.append("- Не зафиксированы.")
        lines.append("")
        lines.append("### Примеры False Negatives (ошибки II рода)")
        if fns:
            for item in fns:
                lines.append(f"- `{item['url']}` (`{item['segment']}`, score={item['score']})")
        else:
            lines.append("- Не зафиксированы.")
        lines.append("")

    lines.extend([
        "### Угрозы валидности (честные ограничения)",
        "- **Неизвестный состав обучающей выборки стороннего BERT:** чекпоинт `ealvaradob/bert-finetuned-phishing` обучался на исторических публичных фидах; даже при использовании свежих срезов 2026 года возможно совпадение структурных паттернов и популярных брендов.",
        "- **Структурный перекос Tranco:** домены из `benign_tranco_*` имеют вид `https://domain/`, тогда как реальный трафик содержит длинные пути и параметры. Поэтому критично смотреть отдельно на FPR в сегментах `hard_benign_ru` и `hard_benign_en`.",
        "- **Ограничение статического анализа URL:** бенчмарк оценивает только URL-уровень (Layer 1 + Layer 3) без анализа DOM-контента страницы (Layer 4) и без сетевого Threat Intelligence (Layer 2).",
        "- **Базовая частота (base rate):** выборка близка к 50/50 для устойчивой оценки Recall/FPR; в реальном браузере доля фишинга <1%, поэтому даже FPR 1–2% создаёт заметный поток ложных тревог.",
    ])
    return "\n".join(lines) + "\n"


def main() -> None:
    parser = argparse.ArgumentParser(description="Safe-Net Guard leakage-resistant ablation benchmark")
    parser.add_argument("--phish", type=Path, required=True, help="CSV with phishing URLs (column: url)")
    parser.add_argument("--benign", type=Path, required=True, help="CSV with benign URLs (column: url, or Tranco with --tranco)")
    parser.add_argument("--hard-benign", type=Path, help="Optional CSV with realistic hard benign URLs")
    parser.add_argument("--tranco", action="store_true", help="Parse --benign as headerless Tranco rank,domain CSV")
    parser.add_argument("--limit-per-file", type=int, default=None, help="Optional cap per CSV for fast dry runs")
    parser.add_argument("--no-dedup-domain", action="store_true", help="Disable per-domain deduplication")
    parser.add_argument("--modes", nargs="+", choices=("rules", "bert", "blend"), default=["rules"])
    parser.add_argument("--device", default="auto", choices=("auto", "cpu", "mps", "cuda"))
    parser.add_argument("--batch-size", type=int, default=32)
    parser.add_argument("--cpu-latency-n", type=int, default=30, help="Measure single-URL CPU latency on N samples when BERT runs on GPU/MPS")
    parser.add_argument("--out-json", type=Path, help="Write full machine-readable JSON report")
    parser.add_argument("--out-md", type=Path, help="Write Markdown summary report")
    args = parser.parse_args()

    raw_samples: list[Sample] = []
    raw_samples.extend(load_csv_samples(args.phish, label=1, default_segment="phishing", limit=args.limit_per_file))
    raw_samples.extend(
        load_csv_samples(
            args.benign,
            label=0,
            default_segment="benign_tranco" if args.tranco else "benign",
            is_tranco=args.tranco,
            limit=args.limit_per_file,
        )
    )
    if args.hard_benign:
        raw_samples.extend(load_csv_samples(args.hard_benign, label=0, default_segment="hard_benign", limit=args.limit_per_file))

    dedup_domain = not args.no_dedup_domain
    samples, dropped = deduplicate(raw_samples, by_domain=dedup_domain)

    # Always extract deterministic features once (fast, offline).
    features_list = []
    rule_scores: list[int] = []
    rule_latencies: list[float] = []
    for s in samples:
        t0 = time.perf_counter()
        feat = extract_features(s.url)
        sc = _rule_score(feat)
        rule_latencies.append((time.perf_counter() - t0) * 1000.0)
        features_list.append(feat)
        rule_scores.append(sc)

    mode_results: dict[str, dict] = {}
    if "rules" in args.modes:
        mode_results["rules"] = summarize_scores(samples, rule_scores, rule_latencies)

    need_bert = any(m in ("bert", "blend") for m in args.modes)
    bert_device = "none"
    cpu_latency_summary: dict | None = None

    if need_bert:
        pipe, bert_device, err = load_bert_pipeline(args.device)
        if pipe is None:
            for m in ("bert", "blend"):
                if m in args.modes:
                    mode_results[m] = {"status": "NOT_TESTED", "reason": err or "Model unavailable"}
        else:
            # Warmup 2 samples so cold-start compilation doesn't skew latency.
            for s in samples[:2]:
                pipe(s.url)  # type: ignore[operator]

            bert_scores: list[int] = []
            blend_scores: list[int] = []
            bert_latencies: list[float] = []
            blend_latencies: list[float] = []

            # Run batched inference for speed, and separately measure per-URL latency on 100 samples.
            urls = [s.url for s in samples]
            batch_size = max(1, args.batch_size)
            all_probs: list[float] = []
            for start in range(0, len(urls), batch_size):
                chunk = urls[start : start + batch_size]
                t0 = time.perf_counter()
                preds = pipe(chunk, batch_size=len(chunk))  # type: ignore[operator]
                per_item_ms = ((time.perf_counter() - t0) * 1000.0) / len(chunk)
                for p in preds:
                    all_probs.append(bert_phishing_prob(p))
                    bert_latencies.append(per_item_ms)

            for feat, prob, b_lat, r_lat in zip(features_list, all_probs, bert_latencies, rule_latencies):
                b_score = min(100, round(prob * 100))
                t0 = time.perf_counter()
                bl_score, _method = _blend(feat, b_score)
                bl_ms = (time.perf_counter() - t0) * 1000.0
                bert_scores.append(b_score)
                blend_scores.append(bl_score)
                blend_latencies.append(b_lat + r_lat + bl_ms)

            # Measure honest single-URL latency on the active device (n=50)
            single_lat: list[float] = []
            for s in samples[: min(50, len(samples))]:
                t0 = time.perf_counter()
                pipe(s.url)  # type: ignore[operator]
                single_lat.append((time.perf_counter() - t0) * 1000.0)

            if "bert" in args.modes:
                mode_results["bert"] = summarize_scores(
                    samples,
                    bert_scores,
                    single_lat,
                    extra={"batched_throughput_ms_per_url": round(statistics.mean(bert_latencies), 2)},
                )
            if "blend" in args.modes:
                single_blend = [sl + rl for sl, rl in zip(single_lat, rule_latencies[: len(single_lat)])]
                mode_results["blend"] = summarize_scores(
                    samples,
                    blend_scores,
                    single_blend,
                    extra={"batched_throughput_ms_per_url": round(statistics.mean(blend_latencies), 2)},
                )

            if bert_device != "cpu" and args.cpu_latency_n > 0:
                cpu_pipe, _dev, _err = load_bert_pipeline("cpu")
                if cpu_pipe is not None:
                    cpu_pipe(samples[0].url)  # type: ignore[operator]
                    cpu_lats: list[float] = []
                    for s in samples[: min(args.cpu_latency_n, len(samples))]:
                        t0 = time.perf_counter()
                        cpu_pipe(s.url)  # type: ignore[operator]
                        cpu_lats.append((time.perf_counter() - t0) * 1000.0)
                    cpu_latency_summary = {
                        "n": len(cpu_lats),
                        "p50": round(percentile(cpu_lats, 50), 2),
                        "p95": round(percentile(cpu_lats, 95), 2),
                        "mean": round(statistics.mean(cpu_lats), 2),
                    }

    report = {
        "generated_at_utc": datetime.now(timezone.utc).isoformat(),
        "environment": {
            "machine": platform.machine(),
            "platform": platform.platform(),
            "python": platform.python_version(),
            "bert_device": bert_device,
        },
        "model": {"id": HF_MODEL_ID, "revision": HF_MODEL_REVISION},
        "dataset": {
            "total": len(samples),
            "phishing": sum(1 for s in samples if s.label == 1),
            "benign": sum(1 for s in samples if s.label == 0),
            "dropped_duplicates": dropped,
            "dedup_by_domain": dedup_domain,
            "segments": {
                seg: sum(1 for s in samples if s.segment == seg)
                for seg in sorted({s.segment for s in samples})
            },
        },
        "modes": mode_results,
        "cpu_single_url_latency_ms": cpu_latency_summary,
    }

    rendered = json.dumps(report, ensure_ascii=False, indent=2)
    print(rendered)
    if args.out_json:
        args.out_json.parent.mkdir(parents=True, exist_ok=True)
        args.out_json.write_text(rendered + "\n", encoding="utf-8")
    if args.out_md:
        args.out_md.parent.mkdir(parents=True, exist_ok=True)
        args.out_md.write_text(render_markdown(report), encoding="utf-8")


if __name__ == "__main__":
    main()
