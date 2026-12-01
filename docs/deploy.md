# Развёртывание на VPS (4 vCPU / 8 ГБ, Ubuntu 22.04+)

1. Установить Docker и плагин compose. Направить A-запись домена на сервер.
2. Склонировать репозиторий в `/opt/suylo`, создать `.env`:
   ```
   ENVIRONMENT=prod
   SERVER_NAME=suylo.example.kg
   JWT_SECRET=<python -c "import secrets;print(secrets.token_hex(32))">
   POSTGRES_PASSWORD=<случайный>
   ADMIN_EMAIL=...
   ADMIN_PASSWORD=...
   ```
3. Первый сертификат (nginx ещё без HTTPS):
   ```bash
   docker compose up -d --build                       # HTTP на 80, отдаёт /.well-known/acme-challenge
   docker run --rm -v suylo_certbot_www:/var/www/certbot -v suylo_letsencrypt:/etc/letsencrypt \
     certbot/certbot:v2.11.0 certonly --webroot -w /var/www/certbot -d $SERVER_NAME --email you@example.kg --agree-tos -n
   ```
   (Имена томов — `<папка проекта>_certbot_www` и `<папка проекта>_letsencrypt`; для первого запуска их нужно
   смонтировать в web: проще всего сначала поднять prod-оверлей с закомментированным блоком `server 443`.)
4. Включить HTTPS:
   ```bash
   docker compose -f docker-compose.yml -f docker-compose.prod.yml up -d --build
   ```
   Сервис `certbot` продлевает сертификат, nginx перечитывает его каждые 12 ч.
5. Резервное копирование: `scripts/backup.sh` в cron (дамп PostgreSQL + архив `data/audio`), копировать `backups/` за пределы сервера.
6. Модели:
   * акустическая модель скачивается в том `hf_cache` при первом старте;
   * `models/calibration.json` — результат `ml/scripts/calibrate_pron.py`;
   * `models/gec-byt5-small/` — результат `ml/scripts/train_gec.py`, затем `GEC_MODEL_PATH=/app/models/gec-byt5-small`.
7. Эталонные аудио синтезом речи:
   `docker compose exec api python scripts/generate_reference_audio.py`

## Переход на MinIO / S3

`STORAGE_BACKEND=s3`, `S3_ENDPOINT_URL`, `S3_BUCKET`, `S3_ACCESS_KEY`, `S3_SECRET_KEY`; `pip install boto3` в образе.
Ключи файлов в БД (`attempts/{user}/{id}.wav`, `reference/{phrase}.wav`) не меняются — достаточно скопировать
`data/audio/*` в бакет с теми же путями.
