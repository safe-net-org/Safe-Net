# Safe-Net Guard — Независимый ablation-бенчмарк (2026)

- **Дата прогона (UTC):** `2026-12-17T15:45:24.978726+00:00`
- **Окружение:** `arm64` / Python `3.12.13` / BERT device: `mps`
- **Объём выборки (после дедупликации по registrable domain):** **2862 URL** (фишинг: **1297**, легитимные: **1565**, отброшено дублей: `35`)
- **Сегменты выборки:** `benign_tranco_global`=1000, `benign_tranco_ru`=400, `hard_benign_en`=90, `hard_benign_ru`=75, `phish_openphish`=47, `phish_phishdb_http`=350, `phish_phishdb_https`=900
- **Зафиксированный чекпоинт BERT:** `ealvaradob/bert-finetuned-phishing@fa8fb73a007174c410ab7160d4e4c6e6b8d998d4` *(сторонний чекпоинт; Safe-Net его не обучал)*

## 1. Сводное сравнение режимов — порог ≥ 31 (`suspicious` + `danger`)

| Режим | Precision | Recall (95% CI) | F1 | FPR (95% CI) | Balanced Acc | TP / FP / TN / FN | Latency p50 / p95 (ms) |
| --- | ---: | ---: | ---: | ---: | ---: | :---: | ---: |
| `rules` | 0.9331 | 0.2475 [0.225, 0.272] | 0.3912 | 0.0147 [0.010, 0.022] | 0.6164 | 321 / 23 / 1542 / 976 | 0.61 / 1.53 |
| `bert` | 0.6150 | 0.9275 [0.912, 0.940] | 0.7396 | 0.4812 [0.457, 0.506] | 0.7232 | 1203 / 753 / 812 / 94 | 13.15 / 103.44 |
| `blend` | 0.6237 | 0.9391 [0.925, 0.951] | 0.7495 | 0.4696 [0.445, 0.494] | 0.7347 | 1218 / 735 / 830 / 79 | 13.88 / 104.16 |

## 2. Строгий порог — порог ≥ 70 (`danger` / полноэкранное предупреждение)

| Режим | Precision | Recall (95% CI) | F1 | FPR (95% CI) | Balanced Acc | TP / FP / TN / FN |
| --- | ---: | ---: | ---: | ---: | ---: | :---: |
| `rules` | 0.8421 | 0.0617 [0.050, 0.076] | 0.1149 | 0.0096 [0.006, 0.016] | 0.5260 | 80 / 15 / 1550 / 1217 |
| `bert` | 0.6166 | 0.9252 [0.910, 0.938] | 0.7401 | 0.4767 [0.452, 0.501] | 0.7243 | 1200 / 746 / 819 / 97 |
| `blend` | 0.9486 | 0.3130 [0.288, 0.339] | 0.4707 | 0.0141 [0.009, 0.021] | 0.6495 | 406 / 22 / 1543 / 891 |

## 3. Разбивка по сегментам (порог ≥ 31: Recall для фишинга / FPR для легитимных)

| Сегмент | N | `rules` | `bert` | `blend` |
| --- | ---: | ---: | ---: | ---: |
| `benign_tranco_global` | 1000 | FPR 0.015 (15/1000) | FPR 0.484 (484/1000) | FPR 0.485 (485/1000) |
| `benign_tranco_ru` | 400 | FPR 0.007 (3/400) | FPR 0.583 (233/400) | FPR 0.583 (233/400) |
| `hard_benign_en` | 90 | FPR 0.022 (2/90) | FPR 0.144 (13/90) | FPR 0.089 (8/90) |
| `hard_benign_ru` | 75 | FPR 0.040 (3/75) | FPR 0.307 (23/75) | FPR 0.120 (9/75) |
| `phish_openphish` | 47 | Recall 0.277 (13/47) | Recall 0.787 (37/47) | Recall 0.851 (40/47) |
| `phish_phishdb_http` | 350 | Recall 0.494 (173/350) | Recall 0.940 (329/350) | Recall 0.943 (330/350) |
| `phish_phishdb_https` | 900 | Recall 0.150 (135/900) | Recall 0.930 (837/900) | Recall 0.942 (848/900) |

## 4. Замер одиночной задержки BERT-large на CPU (n = 30)

- **CPU p50:** `55.52 ms`, **CPU p95:** `71.76 ms`, **CPU mean:** `58.39 ms`
- *Примечание:* полный прогон выполнен на `mps`; этот отдельный замер показывает реальную цену CPU-инференса на сервере без GPU.

## 5. Примеры ошибок (`blend`, порог ≥ 31) и угрозы валидности

### Примеры False Positives (ошибки I рода)
- `https://sezane.com/` (`benign_tranco_global`, score=59)
- `https://adtelligent.com/` (`benign_tranco_global`, score=60)
- `https://genieesspv.jp/` (`benign_tranco_global`, score=60)
- `https://shengboglobal.com/` (`benign_tranco_global`, score=60)
- `https://sltrib.com/` (`benign_tranco_global`, score=60)
- `https://revolve.com/` (`benign_tranco_global`, score=75)

### Примеры False Negatives (ошибки II рода)
- `https://wwwhg1717.com/index.html` (`phish_openphish`, score=1)
- `http://www.mfab.hu/artworks/10478/` (`phish_openphish`, score=20)
- `https://reminders-timeline-19a4.62826877.workers.dev/Policy_Violation/` (`phish_openphish`, score=12)
- `https://www.homelifemoves.com/Home/Landing` (`phish_openphish`, score=0)
- `https://chtme.com/447xxx000` (`phish_openphish`, score=5)
- `https://openanthropic.com/view/b3a9e7acc9` (`phish_openphish`, score=0)

### Угрозы валидности (честные ограничения)
- **Неизвестный состав обучающей выборки стороннего BERT:** чекпоинт `ealvaradob/bert-finetuned-phishing` обучался на исторических публичных фидах; даже при использовании свежих срезов 2026 года возможно совпадение структурных паттернов и популярных брендов.
- **Структурный перекос Tranco:** домены из `benign_tranco_*` имеют вид `https://domain/`, тогда как реальный трафик содержит длинные пути и параметры. Поэтому критично смотреть отдельно на FPR в сегментах `hard_benign_ru` и `hard_benign_en`.
- **Ограничение статического анализа URL:** бенчмарк оценивает только URL-уровень (Layer 1 + Layer 3) без анализа DOM-контента страницы (Layer 4) и без сетевого Threat Intelligence (Layer 2).
- **Базовая частота (base rate):** выборка близка к 50/50 для устойчивой оценки Recall/FPR; в реальном браузере доля фишинга <1%, поэтому даже FPR 1–2% создаёт заметный поток ложных тревог.

## 6. Главные выводы ablation-исследования

1. **Провал наивного стороннего BERT на сдвиге домена (domain shift):** несмотря на заявленные в карточке HuggingFace `97.17%` accuracy и `2.49%` FPR, на свежем дедуплицированном срезе 2026 года (2 862 URL) чистый `BERT-large` даёт **48.12% FPR** на пороге `≥ 31` и **47.67% FPR** на пороге `≥ 70` (на российском Tranco `.ru` — **58.3% FPR**). Использовать сторонний чекпоинт без калибровки как самостоятельный блокировщик нельзя.
2. **Синергия гибрида `blend` на строгом пороге `danger (≥ 70)`:** политика `blendWithMl` удерживает полноэкранное предупреждение на **Precision = 94.86%** и **FPR = 1.41%** (в **33.8 раза** ниже FPR чистого BERT: 22 FP против 746 FP), одновременно увеличивая Recall в **5.1 раза** относительно одних правил (**31.30%** / 406 TP против **6.17%** / 80 TP) и F1 в **4.1 раза** (`0.4707` против `0.1149`).
3. **Защита от ложных тревог на `hard_benign`:** на сложных российских легитимных URL (`hard_benign_ru`: банки, Госуслуги, ВШЭ, `.рф`) чистый BERT ошибается в **30.7%** случаев (23/75), `blend` снижает FPR в **2.5 раза** до **12.0%** (9/75), а офлайн-правила `rules` держат **4.0%** (3/75) при задержке **0.61 ms p50** (в **91 раз** быстрее BERT на CPU `55.52 ms`).
4. **Честно выявленное слабое место для следующей итерации:** на мягком пороге `suspicious (≥ 31)` формула `0.6 * BERT` пропускает «нервозность» некалиброванного BERT на незнакомых доменах Tranco (`FPR = 46.96%`). Для практического использования ML на уровне `suspicious` требуется вероятностная калибровка (temperature scaling / Platt scaling) на отдельной калибровочной выборке либо дообучение лёгкой модели на свежем RU/EN трафике.
5. **Воспроизведение:**
   ```bash
   ml-service/.venv/bin/python ml-service/scripts/benchmark.py \
     --phish ml-service/data/benchmark/phish_2026.csv \
     --benign ml-service/data/benchmark/benign_tranco_2026.csv \
     --hard-benign ml-service/data/benchmark/hard_benign_2026.csv \
     --modes rules bert blend \
     --out-json ml-service/data/benchmark/results_2026.json \
     --out-md docs/BENCHMARK_2026.md
   ```
   Источники и SHA-256 исходных фидов зафиксированы в `ml-service/data/benchmark/manifest_2026.json` (анонимная выгрузка PhishTank 17.12.2026 вернула rate-limit, поэтому использованы открытые фиды OpenPhish и Phishing.Database active + Tranco Top-1M).
