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

```bash
python scripts/smoke_test.py                     # localhost:8080
python scripts/smoke_test.py http://<host>:8080  # удалённый сервер
```
