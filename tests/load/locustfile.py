"""
Нагрузочное тестирование с Locust.

Что такое нагрузочный тест?
    Проверяет, как система ведёт себя под нагрузкой: сколько запросов
    в секунду выдерживает, как растёт время ответа, есть ли деградация.
    Это НЕ проверка корректности — это проверка производительности.

Как запустить:
    1. Запустите приложение: docker compose up -d
    2. Запустите Locust:
       locust -f tests/load/locustfile.py --host http://localhost:8000
    3. Откройте http://localhost:8089 и задайте кол-во пользователей.

Два сценария:
    ShortenerUser — смешанная нагрузка: создание + редиректы.
    RedirectHeavyUser — только редиректы (оценка влияния кэша Redis).
"""

import random
import string

from locust import HttpUser, between, task


def random_url() -> str:
    """Генерирует случайный URL для тестовых данных."""
    slug = "".join(random.choices(string.ascii_lowercase, k=8))
    return f"https://{slug}.example.com"


class ShortenerUser(HttpUser):
    """
    Смешанный сценарий: 30% создание ссылок, 70% редиректы.

    wait_time = between(0.5, 2) — пауза между запросами от 0.5 до 2 секунд.
    Имитирует реального пользователя, который не шлёт запросы моментально.
    """
    wait_time = between(0.5, 2)
    short_codes: list[str] = []

    def on_start(self):
        """Создаём несколько ссылок при старте, чтобы было что редиректить."""
        for _ in range(3):
            resp = self.client.post("/links/shorten", json={"original_url": random_url()})
            if resp.status_code == 201:
                self.short_codes.append(resp.json()["short_code"])

    @task(3)
    def create_link(self):
        """Создание короткой ссылки — более редкая операция (вес 3)."""
        resp = self.client.post(
            "/links/shorten",
            json={"original_url": random_url()},
            name="/links/shorten",
        )
        if resp.status_code == 201:
            self.short_codes.append(resp.json()["short_code"])

    @task(7)
    def redirect(self):
        """
        Редирект — самая частая операция (вес 7).

        allow_redirects=False — не следуем за редиректом,
        иначе Locust сделает второй запрос к внешнему сайту.
        """
        if not self.short_codes:
            return
        code = random.choice(self.short_codes)
        self.client.get(
            f"/{code}",
            allow_redirects=False,
            name="/{short_code}",
        )


class RedirectHeavyUser(HttpUser):
    """
    Сценарий для оценки влияния кэша Redis.

    Многократно обращается к одним и тем же ссылкам.
    При включённом Redis второй и последующие запросы идут из кэша —
    в метриках Locust должно быть заметно снижение времени ответа.
    """
    wait_time = between(0.1, 0.5)
    short_codes: list[str] = []

    def on_start(self):
        """Создаём 5 ссылок — они будут прогреты в кэше Redis."""
        for _ in range(5):
            resp = self.client.post("/links/shorten", json={"original_url": random_url()})
            if resp.status_code == 201:
                self.short_codes.append(resp.json()["short_code"])

    @task
    def cached_redirect(self):
        """Повторные редиректы к тем же ссылкам — должны отдаваться из кэша."""
        if not self.short_codes:
            return
        code = random.choice(self.short_codes)
        self.client.get(
            f"/{code}",
            allow_redirects=False,
            name="/{short_code} [cached]",
        )
