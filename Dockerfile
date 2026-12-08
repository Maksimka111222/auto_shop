# syntax=docker/dockerfile:1

# ============ Етап 1: збираємо залежності у віртуальне середовище ============
FROM python:3.13-slim AS builder

RUN python -m venv /opt/venv
ENV PATH="/opt/venv/bin:$PATH"

WORKDIR /build
# Спочатку лише requirements.txt: поки він не змінився, цей шар береться з кешу
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# ============ Етап 2: легкий фінальний образ ============
FROM python:3.13-slim

ENV PATH="/opt/venv/bin:$PATH" \
    PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1 \
    DATABASE_PATH=/app/data/database.db

# Звичайний користувач без прав root: безпечніше
RUN useradd --create-home --uid 1000 --shell /usr/sbin/nologin app

WORKDIR /app

# Беремо з першого етапу лише готові пакети (без кешу pip і тимчасових файлів)
COPY --from=builder /opt/venv /opt/venv

# Папка для БД: створюємо і віддаємо користувачу app. Docker скопіює ці права у новий named volume
RUN mkdir -p /app/data && chown app:app /app/data

# Код копіюємо ОСТАННІМ: зміна коду не скидає кеш шару з пакетами
COPY --chown=app:app . .

USER app

EXPOSE 5000

# Порт береться зі змінної PORT (Render задає її сам, наприклад 10000); без неї це 5000.
# У slim-образі немає curl/wget, зате є Python
HEALTHCHECK --interval=30s --timeout=3s --start-period=15s --retries=3 \
  CMD ["python", "-c", "import os, urllib.request; urllib.request.urlopen('http://127.0.0.1:%s/health' % os.environ.get('PORT', '5000'), timeout=2)"]

# --preload: застосунок імпортується один раз до запуску воркерів, тому init_db() і AUTO_SEED не виконуються двічі одночасно.
# --threads 4: порожні з'єднання браузера не блокують воркер (інакше буде WORKER TIMEOUT).
# exec: Gunicorn стає головним процесом контейнера і коректно отримує сигнал зупинки.
CMD ["sh", "-c", "exec gunicorn --bind 0.0.0.0:${PORT:-5000} --workers 2 --threads 4 --preload --access-logfile - --error-logfile - app:app"]
