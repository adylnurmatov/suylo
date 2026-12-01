# Süylö (Сүйлө)

Система автоматической оценки произношения и исправления грамматических ошибок для изучающих кыргызский язык
(дипломный проект по ТЗ `Техническое задание Süylö`).

```
ml/        ИИ-модули (Python-пакет suylo_ml): произношение (CTC + forced alignment + GOP), грамматика (правила + ByT5 + гибрид),
           генератор синтетических ошибок, метрики, скрипты экспериментов
backend/   REST API: FastAPI, SQLAlchemy, Alembic, JWT, API-ключи, rate limit, Storage (local / S3)
web/       Сайт: React + TypeScript (Vite), React Router, TanStack Query, i18next (ru/ky), Tailwind, MediaRecorder
deploy/    Nginx с HTTPS (Let's Encrypt) для VPS
docs/      Статус требований ТЗ, деплой, протокол экспериментов
scripts/   Резервное копирование
```

## Запуск одной командой

```bash
cp .env.example .env        # необязательно: у всех переменных есть значения по умолчанию
docker compose up --build
```

* Сайт: http://localhost (запись с микрофона на localhost работает без HTTPS)
* Swagger UI: http://localhost/api/docs
* Администратор по умолчанию: `admin@suylo.local` / `admin12345` (поменяйте в `.env`)
* При первом старте API скачивает акустическую модель `aismlv/wav2vec2-large-xlsr-kyrgyz` (~1,2 ГБ) в том `hf_cache`.

Быстрый запуск без PyTorch (только для разработки интерфейса — оценка произношения «фальшивая»):

```bash
WITH_MODELS=0 PRON_BACKEND=mock docker compose up --build
```

Продакшн на VPS с HTTPS — см. [docs/deploy.md](docs/deploy.md).

## Разработка без Docker

```bash
python -m venv .venv && . .venv/bin/activate            # Windows: .venv\Scripts\activate
pip install -e ml -r backend/requirements.txt -r backend/requirements-dev.txt
pytest ml/tests backend/tests                           # 98 тестов: G2P, выравнивание, GOP, правила, генератор, API

cd backend
export DATABASE_URL=sqlite:///./dev.db PRON_BACKEND=mock ADMIN_EMAIL=admin@suylo.local ADMIN_PASSWORD=admin12345
alembic upgrade head && python -m app.seed
uvicorn app.main:app --reload                           # http://localhost:8000/api/docs

cd ../web && npm install && npm run dev                 # http://localhost:5173 (прокси /api → :8000)
```

Для реальной модели произношения: `pip install -e "ml[models]"` и `PRON_BACKEND=hf`. Нужен `ffmpeg` в PATH
(конвертация WebM/Opus, MP4/AAC, Ogg → WAV 16 кГц).

## Как это работает

**Произношение** (`ml/suylo_ml/pronunciation`): ffmpeg → 16 кГц моно → VAD (Silero, иначе энергетический) и проверки
(пусто / тишина / тихо / шумно / коротко / длиннее 10 с) → нормализация текста (числа словами) → целевые звуки
(G2P: я→й+а, ю→й+у, ё→й+о, е→й+э в начале слова и после гласной; если буква есть в словаре модели — выравнивается
сама буква) → CTC-матрица log-вероятностей → принудительное выравнивание (Viterbi, NumPy) → GOP = средн.
[log P(цель) − max log P(конкурент)] → шкала 0–100 по калибровке на носителях → «правильно/неуверенно/ошибка» →
диагностика замен (ө→о, ү→у, ң→н, ы→и …) с подсказками → «сказана другая фраза» при низком совпадении.
Базовый подход для сравнения — `pronunciation/baseline.py` (распознать фразу и сравнить слова).

**Грамматика** (`ml/suylo_ml/grammar`): токенизация с позициями → морфология (генерация/разбор цепочек аффиксов
с сингармонизмом и ассимиляцией согласных, Apertium — опционально) → правила (сингармонизм, начальный согласный
аффикса, падежи и управление глаголов бар-/жаша-, ө/ү/ң по словарю, порядок аффиксов, местоимения) → нейросеть
(ByT5/mT5, дообученная на синтетике) → объединение (правила в приоритете; правка нейросети принимается, только
если слово проходит морфологическую проверку) → извлечение правок → классификация и объяснения (ru + ky).

## Эксперименты (глава 5)

См. [docs/experiments.md](docs/experiments.md) и [ml/README.md](ml/README.md): генерация корпуса, обучение ByT5,
F0.5 для rules / neural / hybrid, калибровка порогов и F1 против базового подхода, замер задержки.

## Статус по ТЗ

Подробная таблица — [docs/tz-status.md](docs/tz-status.md).
