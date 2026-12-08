# rest-store

REST API интернет-магазина на Django + Django REST Framework. Проект реализует
полный сценарий покупки: регистрация пользователя, пополнение баланса, работа
с корзиной и оформление заказа с проверкой остатков и баланса.

---

## Стек

| Технология | Версия / назначение |
| --- | --- |
| Python | 3.13 |
| Django | 5.x |
| Django REST Framework | API |
| PostgreSQL | 16 |
| `djangorestframework-simplejwt` | JWT-аутентификация |
| `drf-spectacular` | OpenAPI-документация |
| `django-filter` | фильтрация, поиск, сортировка |
| Docker + Docker Compose | контейнеризация |
| Django TestCase (`unittest`) | тесты |

---

## Функционал

### Пользователи

- Регистрация с валидацией пароля
- Авторизация по JWT
- Профиль: получение и обновление имени/фамилии
- Личный баланс: пополнение с записью в `BalanceTransaction`

### Товары

- Публичное чтение - доступно всем, включая анонимов
- Создание, редактирование, удаление - только для `is_staff`
- Поиск по названию/описанию, сортировка по цене и дате

### Корзина

- Одна корзина на пользователя
- Добавление товара, изменение количества, удаление, просмотр корзины с итоговой суммой
- Проверка остатков при добавлении и изменении количества

### Заказы

- Оформление заказа из корзины
- Атомарный сценарий: проверка остатков → проверка баланса → создание заказа →
  списание склада → списание баланса → очистка корзины → уведомление.
- Уведомление через `logging`

---

## Запуск через Docker Compose

### 1. Клонировать репозиторий

```bash
git clone https://github.com/H1merka/rest-store.git
cd rest-store
```

### 2. Создать `.env`

```bash
cp .env.example .env
```

Отредактируйте `.env`:

```env
SECRET_KEY=change-me-in-production

DB_NAME=rest_store
DB_USER=postgres
DB_PASSWORD=postgres
DB_HOST=db
DB_PORT=5432

DEBUG=1
```

### 3. Запустить проект

```bash
docker compose up --build -d
docker compose ps
```

### 4. Применить миграции

```bash
docker compose run --rm web migrate
```

### 5. Создать суперпользователя

```bash
docker compose run --rm web createsuperuser
```

### 6. Доступные URLs

| Сервис | URL |
| --- | --- |
| API | [http://localhost:8000/api/v1/](http://localhost:8000/api/v1/) |
| Swagger UI | [http://localhost:8000/api/docs/](http://localhost:8000/api/docs/) |
| ReDoc | [http://localhost:8000/api/redoc/](http://localhost:8000/api/redoc/) |
| OpenAPI schema | [http://localhost:8000/api/schema/](http://localhost:8000/api/schema/) |
| Django admin | [http://localhost:8000/admin/](http://localhost:8000/admin/) |

Остановить все:

```bash
docker compose down
```

Удалить также данные БД:

```bash
docker compose down -v
```

---

## API

Все эндпоинты, кроме регистрации, логина и публичного чтения товаров, требуют
заголовок: `Authorization: Bearer <access_token>`

### Пользователи

| Метод | URL | Доступ | Описание |
| --- | --- | --- | --- |
| `POST` | `/api/v1/auth/register/` | все | регистрация |
| `POST` | `/api/v1/auth/login/` | все | получить JWT (access + refresh) |
| `POST` | `/api/v1/auth/token/refresh/` | все | обновить access |
| `GET` / `PATCH` | `/api/v1/auth/me/` | авторизованные | профиль |
| `POST` | `/api/v1/auth/balance/top-up/` | авторизованные | пополнить баланс |

### Товары

| Метод | URL | Доступ | Описание |
| --- | --- | --- | --- |
| `GET` | `/api/v1/products/` | все | список + поиск + сортировка |
| `GET` | `/api/v1/products/{id}/` | все | карточка товара |
| `POST` | `/api/v1/products/` | `is_staff` | создать товар |
| `PUT` / `PATCH` | `/api/v1/products/{id}/` | `is_staff` | изменить товар |
| `DELETE` | `/api/v1/products/{id}/` | `is_staff` | удалить товар |

### Корзина

| Метод | URL | Описание |
| --- | --- | --- |
| `GET` | `/api/v1/cart/` | текущая корзина + итоговая сумма |
| `GET` | `/api/v1/cart/items/` | позиции корзины |
| `POST` | `/api/v1/cart/items/` | добавить товар |
| `GET` | `/api/v1/cart/items/{id}/` | позиция корзины |
| `PATCH` | `/api/v1/cart/items/{id}/` | изменить количество |
| `DELETE` | `/api/v1/cart/items/{id}/` | удалить позицию |

### Заказы

| Метод | URL | Описание |
| --- | --- | --- |
| `POST` | `/api/v1/orders/` | оформить заказ из корзины |
| `GET` | `/api/v1/orders/` | список моих заказов |
| `GET` | `/api/v1/orders/{id}/` | детали заказа с позициями |

---

## Тесты

В проекте **140 тестов** (`unittest` + Django TestCase), покрывающих бизнес-логику
и HTTP-контракт всех app.

### Запуск всех тестов

```bash
docker compose up -d db
docker compose run --rm web test -v 2
```

### Точечные прогоны

```bash
# только один app
docker compose run --rm web test orders -v 2

# только сервисный слой
docker compose run --rm web test orders.tests.test_services

# только API
docker compose run --rm web test users.tests.test_api

# один класс
docker compose run --rm web test orders.tests.test_services.CheckoutSuccessTests
```

### Что покрыто

- **`users`** - регистрация (дубликаты, валидация пароля), JWT-логин,
  refresh, профиль, пополнение баланса, транзакции, изоляция пользователей,
  защита от накрутки баланса через `PATCH /me/`.
- **`products`** - публичное чтение анонимом, CRUD только для `is_staff`,
  валидация `price >= 0` и `stock >= 0`, поиск, сортировка.
- **`cart`** - добавление, изменение количества, удаление, просмотр с итогом,
  проверка остатков, уникальность `(cart, product)`, изоляция корзин.
- **`orders`** - успешный checkout (баланс, склад, корзина, транзакции,
  уведомление), проверка остатков, проверка баланса, атомарный rollback
  при любой ошибке, снапшоты цены/названия, изоляция заказов.
