# Build context: repository root (needs ml/ and backend/)
FROM python:3.11-slim

ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 PIP_NO_CACHE_DIR=1 \
    HF_HOME=/models/hf TORCH_HOME=/models/torch

# ffmpeg: static build from PyPI (imageio-ffmpeg) — no apt needed (apt over HTTP is unreliable behind some proxies)
RUN pip install imageio-ffmpeg==0.5.1 \
    && ln -s "$(python -c 'import imageio_ffmpeg; print(imageio_ffmpeg.get_ffmpeg_exe())')" /usr/local/bin/ffmpeg \
    && ffmpeg -version | head -1

WORKDIR /app
ARG WITH_MODELS=1
COPY backend/requirements.txt backend/requirements-ml.txt ./
RUN pip install -r requirements.txt \
 && if [ "$WITH_MODELS" = "1" ]; then \
      pip install torch==2.5.1 torchaudio==2.5.1 --index-url https://download.pytorch.org/whl/cpu \
      && pip install -r requirements-ml.txt ; fi

COPY ml /ml
RUN pip install /ml

COPY backend /app
RUN chmod +x /app/docker-entrypoint.sh
EXPOSE 8000
ENTRYPOINT ["/app/docker-entrypoint.sh"]
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000", "--workers", "1"]
