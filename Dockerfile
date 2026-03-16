# python:3.12-slim — минимальный образ без лишних инструментов.
# Меньше размер → быстрее pull, меньше поверхность атаки.
FROM python:3.12-slim

WORKDIR /app

# ЗАЧЕМ копировать requirements.txt отдельно ДО кода:
#   Docker кэширует каждый слой. Если изменился только src/main.py —
#   слой с pip install берётся из кэша (не пересобирается).
#   Если скопировать всё сразу (COPY . .) — любое изменение кода
#   инвалидирует кэш pip install и зависимости ставятся заново.
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY . .

# ЗАЧЕМ alembic upgrade head в CMD, а не в RUN:
#   RUN выполняется при сборке образа — БД ещё не запущена.
#   CMD выполняется при старте контейнера — БД уже готова (depends_on healthcheck).
#   sh -c позволяет объединить две команды: сначала миграции, потом сервер.
CMD ["sh", "-c", "alembic upgrade head && uvicorn src.main:app --host 0.0.0.0 --port ${PORT:-8080}"]
