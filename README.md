# SLA Analytics Service

REST API сервис для расчёта метрик SLA (Service Level Agreement) при обработке лидов. 
## Описание

Проект предоставляет REST API для:
- Загрузки данных о лидах из CSV/JSON с идемпотентной обработкой
- Расчёта временных метрик по воронкам B2C и Delivery
- Получения агрегированной статистики с детализацией по менеджерам
- Просмотра временной линии конкретной сделки

## Технологический стек

| Компонент | Технология |
|-----------|-----------|
| Язык | Python 3.13 |
| Фреймворк | FastAPI |
| База данных | PostgreSQL 17 |
| Валидация | Pydantic |
| Работа с БД | psycopg, SQLModel |
| Конфигурация | python-dotenv, PyYAML |
| Контейнеризация | Docker, Docker Compose |

## Архитектура

```
API_for_Hack/
├── app/
│   ├── main.py                 # Точка входа FastAPI
│   ├── db.py                   # Настройки подключения к БД
│   └── try_yaml.py             # Загрузка конфигурации
├── src/
│   ├── config.py               # Утилиты конфигурации
│   ├── models.py               # Pydantic-модели для расчётов
│   └── repositories/
│       ├── sla_repository.py   # Репозиторий для чтения событий
│       └── services/
│           └── sla_metrics_service.py  # Сервис расчёта метрик
├── loader/
│   ├── data_loader_repository.py  # Репозиторий для загрузки данных
│   └── data_loader_service.py     # Сервис загрузки данных
├── schemas/
│   └── models_load.py          # Модели для валидации загрузки
├── routers/
│   ├── tasks.py                # Основные эндпоинты API
│   └── to_db.py                # Эндпоинты управления БД
├── docs/
│   └── db_schema.jpg           # ERD-схема базы данных
├── sla_configs.yml             # Пороги SLA и настройки агрегации
├── new_base.dump               # Дамп базы данных
├── restore.sh                  # Скрипт восстановления БД
├── docker-compose.yml          # Оркестрация сервисов
├── Dockerfile                  # Образ приложения
├── requirements.txt            # Зависимости Python
└── README.md                   # Этот файл
```

## Схема БД

![db_schem.jpg](./docs/db_schem.jpg)

## Быстрый старт

### Вариант 1: Через Docker (рекомендуется)

1. **Клонируйте репозиторий и настройте окружение:**
```bash
git clone <repository_url>
cd API_for_Hack
cp .env.example .env
# Отредактируйте .env, укажите пароль для БД
```

2. **Запустите сервисы:**
```bash
docker-compose up --build
```

3. **Откройте в браузере:**
-  Документация API: http://localhost:8000/docs
-  Проверка здоровья: http://localhost:8000/api/sla/config

### Вариант 2: Локальная установка

1. **Создайте виртуальное окружение:**
```bash
python -m venv .venv
# Windows
.venv\Scripts\activate
# Linux/macOS
source .venv/bin/activate
```

2. **Установите зависимости:**
```bash
pip install -r requirements.txt
```

3. **Настройте базу данных:**
```bash
# Создайте БД
createdb -U postgres test_base

# Восстановите из дампа
psql -U postgres -d test_base -f new_base.sql
# или используйте скрипт
chmod +x restore.sh
./restore.sh
```

4. **Настройте переменные окружения:**
```bash
cp .env.example .env
# Отредактируйте параметры подключения
```

5. **Запустите сервер:**
```bash
uvicorn main:app --reload --host 0.0.0.0 --port 8000
```

## API Endpoints

### Загрузка данных

#### `POST /api/data/load`
Загрузка датасета (CSV или JSON) с идемпотентной обработкой.

**Параметры:**
- `file` (FormData, optional): CSV-файл с данными
- `json_data` (FormData, optional): JSON-строка с массивом объектов

**Пример запроса (CSV):**
```bash
curl -X POST http://localhost:8000/api/data/load \
  -F "file=@dataset.csv"
```

**Пример запроса (JSON):**
```bash
curl -X POST http://localhost:8000/api/data/load \
  -F 'json_data=[{"lead_id":"L001","lead_created_at":1770000000,"sale_ts":1770001000}]'
```

**Ответ:**
```json
{
  "loaded": 1000,
  "updated": 0,
  "skipped_duplicates": 5,
  "skipped_errors": 2,
  "errors": []
}
```

### Расчёт метрик

#### `GET /api/sla/b2c/summary`
Агрегированные метрики по воронке B2C.

**Параметры:**

| Параметр | Тип | Обязательный | Описание |
|----------|-----|-------------|----------|
| date_from | datetime | ✅ | Начало периода (ISO 8601) |
| date_to | datetime | ✅ | Конец периода (ISO 8601) |
| manager_id | string | ❌ | Фильтр по менеджеру |
| qualification | string | ❌ | Фильтр по квалификации лида |

**Пример:**
```bash
curl "http://localhost:8000/api/sla/b2c/summary?date_from=2025-11-01&date_to=2025-11-30"
```

**Ответ:**
```json
{
  "period": {"from": "2025-11-01", "to": "2025-11-30"},
  "pipeline": "b2c",
  "metrics": {
    "sla1_reaction_time": {
      "threshold_minutes": 30,
      "total_orders": 800,
      "met_count": 568,
      "met_percent": 71.0,
      "breach_count": 232,
      "breach_percent": 29.0,
      "avg_minutes": 1195.0,
      "median_minutes": 53.8,
      "p90_minutes": 2756.9,
      "breach_distribution": {
        "up_to_15min": 45,
        "15_to_60min": 98,
        "over_60min": 89
      }
    }
  }
}
```

#### `GET /api/sla/delivery/summary`
Агрегированные метрики по воронке доставки.

**Параметры:**

| Параметр | Тип | Обязательный | Описание |
|----------|-----|-------------|----------|
| date_from | datetime | ✅ | Начало периода |
| date_to | datetime | ✅ | Конец периода |
| manager_id | string | ❌ | Фильтр по ответственному |
| delivery_service | string | ❌ | Фильтр по службе доставки |

#### `GET /api/sla/full/summary`
Метрики полного цикла сделки (создание → закрытие).

#### `GET /api/sla/b2c/by-manager`
Разбивка B2C-метрик по менеджерам.

#### `GET /api/sla/delivery/by-manager`
Разбивка метрик доставки по ответственным.

#### `GET /api/orders/{lead_id}/timeline`
Временная линия конкретной сделки.

**Пример:**
```bash
curl "http://localhost:8000/api/orders/LEAD_0001/timeline"
```

**Ответ:**
```json
{
  "lead_id": "LEAD_0001",
  "timeline": [
    {
      "stage": "created",
      "timestamp": "2024-03-13T17:19:38",
      "duration_from_prev_min": 0.0,
      "sla_breach": false
    },
    {
      "stage": "sale",
      "timestamp": "2024-03-13T17:45:12",
      "duration_from_prev_min": 25.6,
      "sla_breach": false
    }
  ],
  "total_duration_min": 25.6
}
```

#### `GET /api/sla/config`
Текущие нормативы SLA из конфигурации.

## Конфигурация

### Файл `.env`
```env
# Database
DB_HOST=localhost
DB_PORT=5432
DB_NAME=test_base
DB_USER=postgres
DB_PASS=your_password

# Application
API_PORT=8000
```

### Файл `sla_configs.yml`
```yaml
sla:
  b2c:
    reaction_minutes: 30           # SLA-1: время реакции
    to_assembly_hours: 4           # SLA-2: до сборки
    assembly_to_delivery_days: 1   # SLA-3: сборка → доставка
    total_days: 2                  # B2C-total
  delivery:
    to_pvz_days: 5                 # SLA-4: до ПВЗ
    pvz_storage_days: 7            # SLA-5: хранение на ПВЗ
    total_days: 14                 # DEL-total
  full_cycle_days: 16              # FULL: полный цикл

breach_buckets:
  minutes: [15, 60]   # Интервалы для нарушений в минутах
  days: [1, 3]        # Интервалы для нарушений в днях
```

## Логика расчёта метрик

### SLA-1: Время реакции менеджера
```
sale_ts - lead_created_at ≤ 30 минут
```

### SLA-2: От реакции до сборки
```
assembly_date - sale_ts ≤ 4 часа
```

### SLA-3: Сборка до передачи в доставку
```
handed_to_delivery_ts - assembly_date ≤ 1 день
```

### B2C-total: Полный цикл B2C
```
handed_to_delivery_ts - lead_created_at ≤ 2 дня
```

### SLA-4: До ПВЗ
```
issued_or_pvz_ts - handed_to_delivery_ts ≤ 5 дней
```

### SLA-5: Хранение на ПВЗ
```
received/rejected_ts - issued_or_pvz_ts ≤ 7 дней
```

### DEL-total: Полный цикл доставки
```
closed_ts - handed_to_delivery_ts ≤ 14 дней
```

### FULL: Полный цикл сделки
```
closed_ts - lead_created_at ≤ 16 дней
```

### Агрегированные показатели
Для каждой метрики рассчитываются:
- `total_orders` — количество сделок в выборке
- `met_count` / `met_percent` — выполнено в срок
- `breach_count` / `breach_percent` — нарушено
- `avg_*` — среднее время
- `median_*` — медиана
- `p90_*` — 90-й перцентиль
- `breach_distribution` — распределение нарушений по интервалам

### Исключения из расчётов
- Лиды с `lifecycle_incomplete = true` исключаются из всех метрик
- Лиды с `outcome_unknown = true` исключаются из метрик доставки и полного цикла

## Управление через Docker

```bash
# Запуск
docker-compose up --build

# Запуск в фоновом режиме
docker-compose up -d

# Просмотр логов
docker-compose logs -f api

# Остановка
docker-compose down

# Полная очистка (с удалением данных БД)
docker-compose down -v
```

## Тестирование

```bash
# Запуск тестов
python -m pytest tests/

# Быстрая проверка эндпоинта
curl http://localhost:8000/api/sla/config
```

## Зависимости

Основные пакеты указаны в `requirements.txt`:
```txt
fastapi[standard]
pyyaml
sqlmodel
psycopg2-binary
python-dotenv
psycopg[binary]
```

## Технические особенности

### Идемпотентность загрузки
При повторной загрузке данных с тем же `lead_id` запись игнорируется (не обновляется) благодаря конструкции `ON CONFLICT DO NOTHING`.

### Кросс-проверка дублей
Внутри одного пакета данных происходит дедупликация по `lead_id` перед вставкой в БД.

### Bulk-операции
Используется `psycopg2.extras.execute_values` для массовой вставки, что ускоряет загрузку в 10-100 раз.

### Гибкая конфигурация
Пороги SLA задаются в YAML-файле и могут быть изменены без перекомпиляции сервиса.



