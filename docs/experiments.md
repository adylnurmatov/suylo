# Протокол экспериментов (раздел 14 ТЗ → глава 5)

## 1. Произношение: GOP vs базовый подход

* Данные: записи 3–5 носителей (только калибровка) и 10–20 учащихся (калибровка / тест по дикторам, без пересечения дикторов).
* Разметка: преподаватель отмечает индексы ошибочных букв (Label Studio → `manifest.jsonl`).
* Запуск: `python ml/scripts/calibrate_pron.py data/pron/manifest.jsonl --out models/calibration.json --report reports/pron.json`
* Метрики: precision / recall / F1 обнаружения ошибочных звуков на тесте; базовый подход — распознать фразу, сравнить слова,
  пометить все буквы неверного слова.
* Критерий: F1(GOP) > F1(baseline). Дополнительно: F1 по звукам ө, ү, ң, ы; матрица «цель → likely_said».

## 2. Грамматика: rules / neural / hybrid

* Синтетический тест: `data/gec/test.jsonl` (из генератора, не пересекается с train по предложениям).
* Реальный тест: 200–300 предложений учащихся с исправлениями преподавателя.
* Запуск: `python ml/scripts/evaluate_gec.py <test> --model models/gec-byt5-small --wordlist data/gec/wordlist.txt`
* Метрика: F0.5 на уровне правок (точное совпадение позиции и исправления), recall по типам ошибок.
* Критерий: F0.5(hybrid) > max(F0.5(rules), F0.5(neural)).
* Абляции: доля синтетики по типам, ByT5 vs mT5, фильтр морфологии в hybrid вкл/выкл.

## 3. Скорость

`python backend/scripts/benchmark_latency.py --base https://<домен> --email ... --password ... --audio sample.webm --n 100`
Критерий: 95% запросов ≤ 3 с (произношение, фраза до 5 с) и ≤ 1 с (грамматика) на VPS 4 vCPU / 8 ГБ.

## 4. Объяснения

Выгрузить 50 случайных ошибок из `attempt_errors` / отчёта evaluate_gec, преподаватель отмечает корректность объяснения.
Критерий: ≥ 80% корректны.

## 5. Пользовательское тестирование

10–15 учащихся, 2 недели; до/после: тест произношения (средняя оценка по фиксированным фразам) и грамматики
(доля верных ответов); SUS после. Данные берутся из `attempts` (`GET /admin/stats`, выгрузка SQL).

## 6. Дообучение акустической модели (Colab / Kaggle, GPU T4)

Готовый ноутбук: [`ml/notebooks/finetune_ctc_colab.ipynb`](https://colab.research.google.com/github/adylnurmatov/suylo/blob/main/ml/notebooks/finetune_ctc_colab.ipynb) — открыть в Colab, выбрать T4 GPU, «Выполнить все». Ниже — те же шаги вручную.

```bash
git clone <repo> && cd suylo/ml && pip install -e ".[models,train]"
# 0. Сравнить кандидатов (CER на FLEURS-ky и скорость на CPU)
python scripts/eval_asr.py --models aismlv/wav2vec2-large-xlsr-kyrgyz facebook/mms-1b-all:kir --n 100
# 1a. Дообучить текущую модель на FLEURS + Common Voice (+ записи носителей)
python scripts/finetune_ctc.py --base aismlv/wav2vec2-large-xlsr-kyrgyz --data fleurs,cv --hf-token $HF_TOKEN --out models/pron-ctc-ky
# 1b. Или MMS-1B: обучается только кыргызский адаптер
python scripts/finetune_ctc.py --base facebook/mms-1b-all --target-lang kir --adapter-only --data fleurs,cv --lr 1e-3 --out models/pron-mms-ky
```

Скачать папку модели в `models/` проекта и указать в `.env`:
`PRON_MODEL_ID=/app/models/pron-ctc-ky` (для MMS также `PRON_TARGET_LANG=kir`), затем `docker compose up -d api`.
После смены модели калибровку (`calibrate_pron.py`) нужно пересчитать.
