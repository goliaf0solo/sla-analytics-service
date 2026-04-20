FROM python:3.13-slim

# Устанавливаем рабочие переменные
ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1

WORKDIR /app

# Устанавливаем системные зависимости для psycopg
RUN apt-get update && apt-get install -y --no-install-recommends \
    gcc \
    libpq-dev \
    && rm -rf /var/lib/apt/lists/*

# Копируем зависимости и устанавливаем их
COPY requirements.txt .
RUN pip install --upgrade pip && pip install -r requirements.txt

# Копируем весь проект
COPY . .

# Создаём папку для логов (если нужно)
RUN mkdir -p /app/logs

# Открываем порт для FastAPI
EXPOSE 8000

# Команда запуска (uvicorn с reload выключен для prod)
CMD ["uvicorn", "main:app", "--host", "0.0.0.0", "--port", "8000"]