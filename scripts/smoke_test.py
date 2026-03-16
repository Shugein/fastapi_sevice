"""
Smoke-тест запущенного сервиса.
Запуск: python scripts/smoke_test.py [BASE_URL]
По умолчанию: http://localhost:8000
"""

import sys
import time
import httpx

BASE_URL = sys.argv[1] if len(sys.argv) > 1 else "http://localhost:8000"

PASS = "\033[32m✓\033[0m"
FAIL = "\033[31m✗\033[0m"
INFO = "\033[34m→\033[0m"

errors = 0


def check(label: str, condition: bool, detail: str = ""):
    global errors
    if condition:
        print(f"  {PASS} {label}")
    else:
        print(f"  {FAIL} {label}" + (f": {detail}" if detail else ""))
        errors += 1


def section(title: str):
    print(f"\n{title}")
    print("─" * len(title))


# ── Хелпер ──────────────────────────────────────────────────────────────────

client = httpx.Client(base_url=BASE_URL, follow_redirects=False)

ts = int(time.time())
USERNAME = f"testuser_{ts}"
EMAIL    = f"test_{ts}@example.com"
PASSWORD = "testpass123"


# ── 1. Auth ──────────────────────────────────────────────────────────────────

section("1. Регистрация и логин")

r = client.post("/register", json={"username": USERNAME, "email": EMAIL, "password": PASSWORD})
check("POST /register → 201", r.status_code == 201, r.text)
check("ответ содержит username", r.json().get("username") == USERNAME)

r2 = client.post("/register", json={"username": USERNAME, "email": EMAIL, "password": PASSWORD})
check("повторная регистрация → 400", r2.status_code == 400)

r = client.post("/login", data={"username": USERNAME, "password": PASSWORD})
check("POST /login → 200", r.status_code == 200, r.text)
token = r.json().get("access_token", "")
check("токен получен", bool(token))
auth = {"Authorization": f"Bearer {token}"}

r = client.post("/login", data={"username": USERNAME, "password": "wrong"})
check("неверный пароль → 401", r.status_code == 401)


# ── 2. Создание ссылок ───────────────────────────────────────────────────────

section("2. Создание ссылок")

r = client.post("/links/shorten", json={"original_url": "https://example.com"}, headers=auth)
check("POST /links/shorten (auth) → 201", r.status_code == 201, r.text)
code = r.json().get("short_code", "")
check("short_code в ответе", bool(code))
check("short_url содержит код", code in r.json().get("short_url", ""))

r = client.post("/links/shorten", json={"original_url": "https://anon.com"})
check("POST /links/shorten (анон) → 201", r.status_code == 201, r.text)
anon_code = r.json().get("short_code", "")

r = client.post("/links/shorten", json={"original_url": "https://google.com", "custom_alias": f"ggl{ts}"})
alias = f"ggl{ts}"
check(f"custom_alias '{alias}' → 201", r.status_code == 201, r.text)
check("short_code == alias", r.json().get("short_code") == alias)

r = client.post("/links/shorten", json={"original_url": "https://google.com", "custom_alias": alias})
check("дублирующий alias → 400", r.status_code == 400)


# ── 3. Редирект ──────────────────────────────────────────────────────────────

section("3. Редирект")

r = client.get(f"/{code}")
check(f"GET /{code} → 302", r.status_code == 302, r.text)
check("Location: https://example.com/", r.headers.get("location") == "https://example.com/")

# Второй запрос — cache HIT
r = client.get(f"/{code}")
check(f"GET /{code} повторно (cache HIT) → 302", r.status_code == 302)

r = client.get("/nonexistent_code_xyz")
check("несуществующий код → 404", r.status_code == 404)


# ── 4. Статистика ────────────────────────────────────────────────────────────

section("4. Статистика")

time.sleep(0.3)  # ждём BackgroundTask increment_click
r = client.get(f"/links/{code}/stats")
check("GET /links/{code}/stats → 200", r.status_code == 200, r.text)
stats = r.json()
check("click_count >= 1", stats.get("click_count", 0) >= 1, str(stats))
check("original_url присутствует", "original_url" in stats)
check("created_at присутствует", "created_at" in stats)

# Второй запрос — cache HIT (stats кэшируются)
r2 = client.get(f"/links/{code}/stats")
check("повторный stats → 200 (cache HIT)", r2.status_code == 200)


# ── 5. Поиск ─────────────────────────────────────────────────────────────────

section("5. Поиск")

r = client.get("/links/search", params={"original_url": "https://example.com/"})
check("GET /links/search → 200", r.status_code == 200, r.text)
check("найдена хотя бы 1 ссылка", len(r.json()) >= 1)

r = client.get("/links/search", params={"original_url": "https://neverexisted.example/"})
check("поиск несуществующего → []", r.json() == [])


# ── 6. Обновление ────────────────────────────────────────────────────────────

section("6. Обновление")

r = client.put(f"/links/{code}", json={"original_url": "https://updated.com"}, headers=auth)
check("PUT /links/{code} → 200", r.status_code == 200, r.text)
check("original_url обновлён", r.json().get("original_url") == "https://updated.com/")

# Редирект теперь должен вести на новый URL (кэш инвалидирован)
r = client.get(f"/{code}")
check("редирект после PUT → новый URL", r.headers.get("location") == "https://updated.com/")

r = client.put(f"/links/{code}", json={"original_url": "https://x.com"})
check("PUT без токена → 401", r.status_code == 401)


# ── 7. Защита владельца ──────────────────────────────────────────────────────

section("7. Защита владельца (owner-check)")

ts2 = ts + 1
r = client.post("/register", json={"username": f"bob_{ts2}", "email": f"bob_{ts2}@x.com", "password": PASSWORD})
r = client.post("/login", data={"username": f"bob_{ts2}", "password": PASSWORD})
bob_auth = {"Authorization": f"Bearer {r.json()['access_token']}"}

r = client.delete(f"/links/{code}", headers=bob_auth)
check("DELETE чужой ссылки → 403", r.status_code == 403)

r = client.put(f"/links/{code}", json={"original_url": "https://hacked.com"}, headers=bob_auth)
check("PUT чужой ссылки → 403", r.status_code == 403)


# ── 8. Удаление ──────────────────────────────────────────────────────────────

section("8. Удаление")

r = client.delete(f"/links/{code}", headers=auth)
check("DELETE /links/{code} → 204", r.status_code == 204, r.text)

r = client.get(f"/links/{code}/stats")
check("stats после удаления → 404", r.status_code == 404)

r = client.get(f"/{code}")
check("редирект после удаления → 404", r.status_code == 404)

r = client.delete(f"/links/{anon_code}")
check("DELETE анонимной ссылки без токена → 401", r.status_code == 401)


# ── Итог ─────────────────────────────────────────────────────────────────────

print(f"\n{'─'*40}")
if errors == 0:
    print(f"{PASS} Все тесты прошли")
else:
    print(f"{FAIL} Провалено: {errors}")
    sys.exit(1)
