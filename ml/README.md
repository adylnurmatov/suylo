# suylo_ml

```bash
pip install -e .            # ядро: NumPy (правила, G2P, выравнивание, метрики)
pip install -e ".[models]"  # + PyTorch, Transformers, Silero VAD — реальная акустическая модель и ByT5
pip install -e ".[train]"   # + datasets/accelerate — обучение
pytest
```

## Модули

| Модуль | Что делает | Раздел ТЗ |
| --- | --- | --- |
| `text.py` | нормализация, числа словами, карта символов на исходный текст | 7.2 |
| `g2p.py` | буквы → звуки с привязкой к буквам | 7.3 |
| `pronunciation/audio.py` | ffmpeg, VAD, проверки записи (P-5) | 7.1 |
| `pronunciation/acoustic.py` | wav2vec2/MMS CTC (HF) и mock-модель | 7.4 |
| `pronunciation/align.py` | CTC forced alignment (Viterbi), GOP, greedy decode | 7.5–7.6 |
| `pronunciation/scorer.py` | пороги, вердикты, диагностика замен, «другая фраза», JSON | 7.7–7.10 |
| `pronunciation/baseline.py` | базовый подход: сравнение слов после распознавания | 7 |
| `grammar/morph.py` | генерация и разбор аффиксов (сингармонизм, ассимиляция), Apertium-обёртка | 8.2 |
| `grammar/rules.py` | слой правил | 8.3 |
| `grammar/neural.py` | seq2seq-корректор (ByT5/mT5) | 8.4 |
| `grammar/checker.py` | режимы rules / neural / hybrid, объединение | 8.5, G-5 |
| `grammar/edits.py` | извлечение и классификация правок | 8.6–8.7 |
| `grammar/explain.py` | шаблоны объяснений ru/ky | 8.7, G-4 |
| `grammar/synth.py` | генератор синтетических ошибок | 8 |
| `metrics.py` | P/R/F1, F0.5 | 14 |

Лексикон правил — `grammar/lexicon.py` (A1–A2, ~250 основ) + `data/lexicon_extra.txt` (`основа<TAB>N|V|A`).
Расширение лексикона напрямую повышает полноту слоя правил.

## Скрипты экспериментов

```bash
# 1. Синтетический корпус из Kyrgyz News Corpus (папка с .txt)
python scripts/build_synthetic_corpus.py data/raw/news --out data/gec --target 300000

# 2. Дообучение ByT5-small (Colab/Kaggle, GPU T4 ≈ несколько часов на 300k пар)
python scripts/train_gec.py --data data/gec --model google/byt5-small --out models/gec-byt5-small

# 3. F0.5 для трёх режимов: синтетический и реальный тест
python scripts/evaluate_gec.py data/gec/test.jsonl --model models/gec-byt5-small --wordlist data/gec/wordlist.txt --out reports/gec_synth.json
python scripts/evaluate_gec.py data/real/learners.jsonl --model models/gec-byt5-small --out reports/gec_real.json

# 4. Калибровка порогов произношения и сравнение с базовым подходом
python scripts/calibrate_pron.py data/pron/manifest.jsonl --out models/calibration.json --report reports/pron.json
```

Формат реальных данных учащихся (`learners.jsonl`): `{"src": "текст ученика", "tgt": "исправление преподавателя"}` —
эталонные правки извлекаются автоматически.

Формат манифеста записей: см. docstring `scripts/calibrate_pron.py`.
