# Архітектура Data Governance Solution

> Статус: v0.1, стартовий каркас. Формальних вимог ще немає, тому нижче явно перелічено припущення.
> Їх варто перевірити з бізнесом і за потреби скоригувати модель.

## 1. Що робить система (обсяг v0.1)

| Можливість | Що є зараз |
|---|---|
| **Каталог даних** | Активи (таблиці, view, файли, звіти, API) з колонками, тегами, пошуком і фільтрами |
| **Відповідальність** | Власник (data owner) і стюард (data steward) на кожному активі; власник домену |
| **Бізнес-глосарій** | Терміни зі статусом (чернетка → затверджено → застарілий), синоніми, прив'язка до активів і колонок |
| **Класифікація та PII** | 4 рівні чутливості; PII на рівні колонки автоматично позначає весь актив |
| **Якість даних** | Правила (not_null, unique, range, regex, freshness, custom_sql), прийом результатів перевірок, скоринг активу |
| **Політики доступу** | На конкретний актив або на клас чутливості; principal (група), рівень доступу, маскування колонок, термін дії |
| **Lineage** | Орієнтований граф upstream → downstream з захистом від циклів і обходом на задану глибину |
| **Аудит** | Журнал усіх змін: хто, що, коли, які поля |

## 2. Стек і чому саме він

| Шар | Технологія | Чому |
|---|---|---|
| Бекенд | **Python 3.13 + FastAPI** | Python — основна мова дата-команд; легко інтегрувати з dbt, Great Expectations, Spark. FastAPI дає OpenAPI-документацію автоматично |
| ORM / міграції | **SQLAlchemy 2 + Alembic** | Стандарт у Python-екосистемі, типізовані моделі, контрольовані міграції |
| БД | **PostgreSQL 17** | Надійна, підтримує JSON, повнотекстовий пошук і рекурсивні запити (для lineage) |
| Фронтенд | **React 19 + TypeScript + Vite** | Найпоширеніший стек, великий вибір UI-бібліотек і найму |
| Запуск | **Docker Compose** | Одна команда піднімає БД, API і UI |
| CI | **GitHub Actions** | Лінтер, міграції на справжньому Postgres, тести, збірка фронтенду |

Альтернатива, якщо команда переважно .NET (часто поруч з Microsoft 365): ASP.NET Core + EF Core. Модель даних і API від цього не зміняться.

## 3. Компоненти

```mermaid
flowchart LR
    UI[React SPA] -- /api/v1 --> API[FastAPI]
    API --> DB[(PostgreSQL)]
    subgraph Майбутні інтеграції
      SCAN[Сканери метаданих<br/>Postgres, MSSQL, Power BI]
      DQ[Виконавці перевірок<br/>dbt / Great Expectations]
      IDP[Microsoft Entra ID<br/>SSO + групи]
    end
    SCAN -- POST /assets, /lineage --> API
    DQ -- POST /quality/rules/:id/results --> API
    IDP -. OIDC токен .-> API
```

Бекенд — це «реєстр метаданих». Він не підключається до даних сам: сканери і виконавці перевірок
працюють окремо і надсилають результати через API. Так ядро лишається простим, а конектори можна додавати незалежно.

## 4. Модель даних

```mermaid
erDiagram
    USER ||--o{ DOMAIN : "володіє"
    USER ||--o{ DATA_ASSET : "owner / steward"
    DOMAIN ||--o{ DATA_ASSET : "містить"
    DOMAIN ||--o{ GLOSSARY_TERM : "містить"
    DATA_SOURCE ||--o{ DATA_ASSET : "джерело"
    DATA_ASSET ||--o{ ASSET_COLUMN : "має"
    DATA_ASSET }o--o{ GLOSSARY_TERM : "описується"
    ASSET_COLUMN }o--o| GLOSSARY_TERM : "означає"
    DATA_ASSET ||--o{ QUALITY_RULE : "перевіряється"
    QUALITY_RULE ||--o{ QUALITY_CHECK_RESULT : "результати"
    DATA_ASSET ||--o{ ACCESS_POLICY : "захищається"
    DATA_ASSET ||--o{ LINEAGE_EDGE : "upstream"
    DATA_ASSET ||--o{ LINEAGE_EDGE : "downstream"

    DATA_ASSET {
        int id
        string qualified_name "унікальне: db.schema.table"
        enum asset_type "table/view/file/report/api/dataset"
        enum classification "public/internal/confidential/restricted"
        bool contains_pii
        json tags
    }
    ACCESS_POLICY {
        int asset_id "або"
        enum classification "або"
        string principal "група Entra ID"
        enum permission "read/write/admin"
        json masked_columns
    }
```

Повний опис полів — у [`backend/app/models.py`](../backend/app/models.py). Окремо є таблиця `audit_log`.

## 5. API

Базовий шлях `/api/v1`, інтерактивна документація — `/api/docs`.

| Ресурс | Ендпоінти |
|---|---|
| `/users`, `/domains`, `/sources`, `/glossary`, `/policies` | CRUD: `GET` список, `GET /{id}`, `POST`, `PATCH /{id}`, `DELETE /{id}` |
| `/assets` | CRUD + пошук `?q=&domain_id=&classification=&owner_id=&contains_pii=` |
| `/assets/{id}/quality` | Зведення якості за останніми результатами |
| `/quality/rules`, `/quality/rules/{id}/results` | Правила та результати перевірок |
| `/lineage`, `/lineage/assets/{id}?direction=up\|down\|both&depth=3` | Зв'язки і граф походження |
| `/audit?entity_type=&entity_id=` | Журнал змін |

Помилки: `404` — не знайдено, `409` — дубль або посилання на неіснуючий запис, `422` — невалідні дані.

## 6. Припущення (перевірити з бізнесом)

1. **Користувачі входять через Microsoft Entra ID** (у компанії вже є Microsoft 365). Зараз автентифікації немає: автор змін береться з заголовка `X-User`.
2. **Ролі**: admin, data_owner, data_steward, consumer. Розмежування прав за ролями ще не застосовується.
3. **Політики доступу описують, а не застосовують** доступ. Синхронізація з реальними системами (гранти в БД, групи Entra) — окремий етап.
4. **Метадані потрапляють через API** (вручну або від сканерів), а не через пряме підключення до джерел.
5. **Перевірки якості виконуються зовнішніми інструментами**, система лише зберігає правила й результати.
6. Мова інтерфейсу — українська; багатомовність не потрібна на старті.
7. Масштаб: до десятків тисяч активів, тому вистачає Postgres без окремого пошукового рушія.

## 7. Наступні кроки

1. SSO через Entra ID (OIDC) і перевірка ролей на ендпоінтах.
2. Workflow затвердження термінів глосарія та запитів на доступ.
3. Сканер метаданих для першого джерела (наприклад, PostgreSQL/MSSQL або Power BI).
4. Візуальний граф lineage та форми редагування в UI.
5. Повнотекстовий пошук (Postgres `tsvector`) і дашборд якості даних.
