# Products API (Django REST Framework)

Бэкенд для фронтенда `Frontend-master` (React + Vite). Реализует контракт из `src/api/productsApi.js`.

## Запуск

```bash
python -m venv .venv
.venv\Scripts\activate          # Windows  (Linux/macOS: source .venv/bin/activate)
pip install -r requirements.txt
python manage.py migrate
python manage.py seed_products   # необязательно: 8 тестовых товаров
python manage.py createsuperuser # необязательно: админка /admin/
python manage.py runserver
```

API: http://127.0.0.1:8000/api/products/

## Подключение фронтенда

В `.env` фронтенда:

```env
VITE_API_URL=/api            # через Vite proxy (или http://127.0.0.1:8000/api, CORS уже настроен)
VITE_USE_MOCK=false
VITE_PAGE_SIZE=6             # должен совпадать с ProductPagination.page_size
```

Перезапустите `npm run dev`.

## Эндпоинты

| Метод | URL | Описание |
|---|---|---|
| GET | `/api/products/?search=&category=&is_available=&ordering=&page=&page_size=` | список `{count,next,previous,results}` |
| GET | `/api/products/{id}/` | один товар |
| POST | `/api/products/` | создать (201) |
| PUT / PATCH | `/api/products/{id}/` | обновить |
| DELETE | `/api/products/{id}/` | удалить (204) |

Валидация: `name` ≥ 2 символа, `sku` уникален без учёта регистра (хранится в верхнем регистре), `price` > 0, `stock` ≥ 0, `category` из списка. Ошибки в формате DRF `{поле: ["текст"]}`.

Настройки через переменные окружения: `DJANGO_SECRET_KEY`, `DJANGO_DEBUG`, `DJANGO_ALLOWED_HOSTS`, `CORS_ALLOWED_ORIGINS`.

---

## Docker

```bash
cp .env.example .env        # Windows: copy .env.example .env
docker compose up --build
```

API: http://127.0.0.1:8000/api/products/ — при старте контейнера автоматически выполняется `migrate`
(и `seed_products`, если `SEED_PRODUCTS=1`). По умолчанию БД — SQLite в томе `sqlite_data`.

Полезные команды:

```bash
docker compose up -d --build                           # в фоне
docker compose logs -f backend                         # логи
docker compose exec backend python manage.py createsuperuser
docker compose exec backend python manage.py seed_products
docker compose down                                    # остановить (данные сохранятся)
docker compose down -v                                 # остановить и удалить том с SQLite
```

### PostgreSQL в Docker (команды на потом, в проект пока не добавлено)

1. Сеть и том:
```bash
docker network create products-net
docker volume create products_pgdata
```

2. Запуск Postgres:
```bash
docker run -d --name products-db --network products-net \
  -e POSTGRES_DB=products -e POSTGRES_USER=products -e POSTGRES_PASSWORD=products \
  -v products_pgdata:/var/lib/postgresql/data \
  -p 5432:5432 postgres:16
```

3. Подключение бэкенда: в `.env` раскомментируйте `DB_*` и поставьте `DB_HOST=products-db`, затем:
```bash
docker build -t products-backend .
docker run -d --name products-api --network products-net --env-file .env -p 8000:8000 products-backend
```

   Если бэкенд запущен без Docker (`runserver`), используйте `DB_HOST=127.0.0.1`.

4. Проверка и обслуживание:
```bash
docker exec -it products-db psql -U products -d products     # консоль psql
docker exec products-db pg_dump -U products products > backup.sql
docker stop products-db && docker start products-db
docker rm -f products-db && docker volume rm products_pgdata  # удалить БД полностью
```

Когда захотите перенести это в `docker-compose.yml`, достаточно добавить сервис `db` (image `postgres:16`)
с теми же переменными и `depends_on` для `backend`.
