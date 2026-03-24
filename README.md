# URL Shortener

Сервис сокращения ссылок на FastAPI + PostgreSQL + Redis.

## Стек

- **FastAPI** — веб-фреймворк
- **PostgreSQL** — основное хранилище
- **Redis** — кэширование редиректов и статистики
- **SQLAlchemy 2.0** (async) — ORM
- **Alembic** — миграции схемы БД
- **JWT** — аутентификация

## Запуск

```bash
cp .env.example .env        # заполнить SECRET_KEY и пароли
docker compose up --build
```

Сервис будет доступен на `http://localhost:8080`.
Документация: `http://localhost:8080/docs`

## API

### Аутентификация

| Метод | Путь | Описание |
|---|---|---|
| `POST` | `/register` | Регистрация |
| `POST` | `/login` | Вход, возвращает JWT-токен |
| `GET` | `/users/me` | Профиль текущего пользователя |

### Ссылки

| Метод | Путь | Auth | Описание |
|---|---|---|---|
| `POST` | `/links/shorten` | опционально | Создать короткую ссылку |
| `GET` | `/{short_code}` | — | Редирект на оригинальный URL |
| `GET` | `/links/{short_code}/stats` | — | Статистика по ссылке |
| `PUT` | `/links/{short_code}` | обязательно | Обновить оригинальный URL |
| `DELETE` | `/links/{short_code}` | обязательно | Удалить ссылку |
| `GET` | `/links/search?original_url=` | — | Найти ссылки по оригинальному URL |

## Примеры запросов

**Регистрация:**
```bash
curl -X POST http://localhost:8080/register \
  -H "Content-Type: application/json" \
  -d '{"username": "alice", "email": "alice@example.com", "password": "secret123"}'
```

**Логин:**
```bash
curl -X POST http://localhost:8080/login \
  -d "username=alice&password=secret123"
# → {"access_token": "eyJ...", "token_type": "bearer"}
```

**Создать ссылку:**
```bash
curl -X POST http://localhost:8080/links/shorten \
  -H "Authorization: Bearer <token>" \
  -H "Content-Type: application/json" \
  -d '{"original_url": "https://example.com", "custom_alias": "ex", "expires_at": "2026-12-31T23:59:00Z"}'
# → {"short_code": "ex", "short_url": "http://localhost:8080/ex", ...}
```

**Редирект:**
```bash
curl -L http://localhost:8080/ex
```

**Статистика:**
```bash
curl http://localhost:8080/links/ex/stats
# → {"original_url": "...", "click_count": 5, "created_at": "...", ...}
```

**Обновить URL:**
```bash
curl -X PUT http://localhost:8080/links/ex \
  -H "Authorization: Bearer <token>" \
  -H "Content-Type: application/json" \
  -d '{"original_url": "https://updated.com"}'
```

**Удалить:**
```bash
curl -X DELETE http://localhost:8080/links/ex \
  -H "Authorization: Bearer <token>"
```

**Поиск:**
```bash
curl "http://localhost:8080/links/search?original_url=https://example.com/"
```

## Схема БД

### `users`
| Колонка | Тип | Описание |
|---|---|---|
| `id` | integer PK | — |
| `username` | varchar(50) unique | Логин |
| `email` | varchar(100) unique | Email |
| `hashed_password` | varchar | bcrypt-хэш пароля |
| `created_at` | timestamptz | Дата регистрации |

### `links`
| Колонка | Тип | Описание |
|---|---|---|
| `id` | integer PK | — |
| `original_url` | varchar | Оригинальный URL |
| `short_code` | varchar(20) unique | Короткий код |
| `user_id` | integer FK → users | Владелец (null — анонимная) |
| `created_at` | timestamptz | Дата создания |
| `expires_at` | timestamptz | Срок действия |
| `last_used_at` | timestamptz | Последний переход |
| `click_count` | integer | Число переходов |
| `is_deleted` | boolean | Soft delete |

## Кэширование

| Ключ | TTL | Инвалидация |
|---|---|---|
| `link:{code}` | 1 час | PUT, DELETE |
| `stats:{code}` | 5 минут | PUT, DELETE |

При недоступном Redis сервис продолжает работать через БД.

## Переменные окружения

| Переменная | Описание |
|---|---|
| `DATABASE_URL` | Строка подключения к PostgreSQL |
| `REDIS_URL` | Строка подключения к Redis (опционально) |
| `SECRET_KEY` | Секрет для подписи JWT |
| `ACCESS_TOKEN_EXPIRE_MINUTES` | Время жизни токена (по умолчанию 60) |
| `APP_BASE_URL` | Базовый URL сервиса |

## Тестирование

### Автоматические тесты (pytest)

**Установка зависимостей:**
```bash
pip install -r requirements-test.txt
```

**Запустить все тесты:**
```bash
pytest tests/ -v
```

**Запустить только юнит-тесты:**
```bash
pytest tests/unit/ -v
```

**Запустить только функциональные тесты:**
```bash
pytest tests/functional/ -v
```

**Проверить покрытие кода:**
```bash
coverage run -m pytest tests/
coverage report
```

**Сгенерировать HTML-отчёт о покрытии:**
```bash
coverage run -m pytest tests/
coverage html
# Отчёт доступен в htmlcov/index.html (открыть в браузере)
```

Текущее покрытие: **96%**. Отчёт `scripts/index.html` включён в репозиторий.

Открыть в браузере:                                                                                              
  xdg-open scripts/index.html 

Результаты нагрузочного теста                                                                                    
                                                                                                                   
  Конфиг: 10 пользователей, 30 секунд, 2 типа сценариев                                                            
                                                                                                                   
  ┌────────────────────────┬──────────┬────────┬──────────┬────────┬───────┬──────┐                                
  │        Эндпоинт        │ Запросов │ Ошибок │ Avg (мс) │ Median │  Max  │ RPS  │                                
  ├────────────────────────┼──────────┼────────┼──────────┼────────┼───────┼──────┤                                
  │ POST /links/shorten    │ 75       │ 0%     │ 5 мс     │ 4 мс   │ 61 мс │ 2.5  │                                
  ├────────────────────────┼──────────┼────────┼──────────┼────────┼───────┼──────┤                                
  │ GET /{code} (без кэша) │ 80       │ 0%     │ 2 мс     │ 2 мс   │ 7 мс  │ 2.7  │                                
  ├────────────────────────┼──────────┼────────┼──────────┼────────┼───────┼──────┤                                
  │ GET /{code} [cached]   │ 478      │ 0%     │ 2 мс     │ 2 мс   │ 8 мс  │ 16.0 │                                
  └────────────────────────┴──────────┴────────┴──────────┴────────┴───────┴──────┘                                
                                                                                                                   
  ---                                                                                                              
  Что это показывает:
                     
  1. Нулевая ошибочность — все 633 запроса прошли без единой ошибки.
                                                                                                                   
  2. Влияние кэша — RedirectHeavyUser обращался к одним и тем же ссылкам:                                          
  - 16 RPS против 2.7 RPS у некэшированных редиректов — то есть кэш даёт ~6x прирост пропускной способности        
  - Медиана одинакова (2 мс), но P99 у cached = 5 мс vs 8 мс у некэшированных                                      
                                                                             
  3. Создание ссылок медленнее — 4-5 мс median, max 61 мс (первое обращение к БД холодное). Это норма для          
  write-операций.                                                                                                  
                                                                                                                   
  4. Редиректы очень быстрые — медиана 2 мс, это уже на уровне overhead самого HTTP.    
  
### Структура тестов

```
tests/
├── conftest.py                  # Фикстуры: SQLite in-memory, mock Redis, HTTP-клиент
├── unit/
│   ├── test_auth_service.py     # Юнит: хэширование паролей, генерация JWT
│   ├── test_links_service.py    # Юнит: генерация short_code
│   └── test_cache_client.py     # Юнит: Redis cache_get/set/delete (с AsyncMock)
└── functional/
    ├── test_auth.py             # API: регистрация, логин, /users/me
    ├── test_links.py            # API: CRUD ссылок, редирект, поиск, права доступа
    └── test_links_advanced.py   # API: кэшированный редирект, истёкшие ссылки, OpenAPI
```

### Нагрузочное тестирование (Locust)

```bash
# 1. Запустить сервис
docker compose up -d

# 2. Запустить Locust
locust -f tests/load/locustfile.py --host http://localhost:8080

# 3. Открыть http://localhost:8089 и задать количество пользователей
```

Два сценария:
- `ShortenerUser` — смешанная нагрузка (30% создание, 70% редиректы)
- `RedirectHeavyUser` — повторные редиректы к одним ссылкам (оценка влияния кэша)

### Дымовые тесты (smoke tests)

```bash
python scripts/smoke_test.py                     # localhost:8080
python scripts/smoke_test.py http://<host>:8080  # удалённый сервер
```
