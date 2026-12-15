# Data Governance Solution

Веб-застосунок для управління даними: каталог активів, відповідальні (власники й стюарди),
бізнес-глосарій, якість даних, політики доступу, походження даних (lineage) і журнал змін.

Архітектура, модель даних і припущення: [docs/architecture.md](docs/architecture.md).

## Структура

```
backend/    FastAPI + SQLAlchemy + Alembic (Python 3.13)
  app/models.py        модель даних
  app/schemas.py       схеми API
  app/api/             ендпоінти
  alembic/versions/    міграції БД
  tests/               тести API
frontend/   React + TypeScript + Vite
docs/       архітектура
```

## Швидкий старт (Docker)

```bash
docker compose up --build
docker compose exec backend python -m app.seed   # демо-дані (за бажанням)
```

- UI: http://localhost:5173
- API-документація: http://localhost:8000/api/docs

## Локальна розробка без Docker

Потрібні Python 3.12+, Node 22+ і PostgreSQL.

```bash
# бекенд
cd backend
python -m venv .venv && source .venv/bin/activate
pip install -e ".[dev]"
export DG_DATABASE_URL=postgresql+psycopg://dg:dg@localhost:5432/dg
alembic upgrade head
python -m app.seed            # демо-дані
uvicorn app.main:app --reload

# фронтенд (в іншому терміналі)
cd frontend
npm install
npm run dev
```

## Перевірки

```bash
cd backend && ruff check . && pytest      # тести використовують SQLite у пам'яті
cd frontend && npm run build
```

Нова міграція після зміни моделей: `alembic revision --autogenerate -m "опис"`.
