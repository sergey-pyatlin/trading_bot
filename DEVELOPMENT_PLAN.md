# План разработки и развёртывания

Документ дополняет `ARCHITECTURE.md`. Стек: Python 3.11+, Django 5+, asyncio, PostgreSQL, Redis, Celery, Docker Compose. Финансовые значения — только `Decimal`/`DecimalField`; T-Invest — официальный `tinkoff-investments` SDK по gRPC, crypto-площадки — через `ccxt.async_support`.

## 1. Этапы разработки

### Правило синхронизации документов и фиксации этапов

- Основной remote: `https://github.com/sergey-pyatlin/trading_bot`, целевая ветка `main`; документы в репозитории — источник истины.
- Любое изменение документации (включая `ARCHITECTURE.md` и `DEVELOPMENT_PLAN.md`) должно в рамках той же задачи попасть в репозиторий: commit и push feature-ветки, затем Pull Request и merge в `main`. Локальное изменение без публикации нельзя считать завершённым; при блокере доступа/CI нужно явно сообщить об этом.
- Каждый этап: commit и push изменений в короткоживущую feature-ветку, затем Pull Request и merge в `main`. Этап считается завершённым только после merge; SHA итогового merge-коммита записывается в changelog/release notes или отчёт по этапу.
- Merge разрешён после прохождения CI, review и критериев готовности этапа. Только для bootstrap первого коммита допустим прямой push в пустой `main`.
- При отсутствии прав на push/merge или провале CI этап не считается завершённым; остановиться и сообщить о блокере. Секреты и `.env` не коммитить.

### Этап 0. Основание проекта (ЗАВЕРШЁН — PR #3, merge SHA 014b4e0a412c88fefb6c1c5589e58fb85019b322)

Статус: владелец проекта явно разрешил начать Этап 0 2026-12-18. Этап 0 завершён merge PR #3 в `main`; merge SHA: `014b4e0a412c88fefb6c1c5589e58fb85019b322`. GitHub Actions для ветки и merge прошёл успешно. Следующие этапы закрыты до отдельного явного одобрения владельца.

- Добавить `.gitignore` и зафиксировать Python-окружение/зависимости через lock-файл.
- Перед началом реализации повторно проверить authenticated push; не хранить токен в URL remote.
- Настроить Django-проект и settings: `base.py`, `local.py`, `prod.py`.
- Подключить PostgreSQL, Redis и pytest-конфигурацию; для Windows-разработки запускать инфраструктуру в Docker/WSL2.
- Добавить `.env.example`, Dockerfile и Docker Compose для local/staging.
- Создать каркас Django REST Framework API `/api/v1/`, Admin и health endpoints.
- Настроить CI: lint, type check, unit-тесты, сборка образа.

Критерий готовности после явного одобрения: приложение запускается локально, миграции применяются, Redis и PostgreSQL доступны; CI зелёный; изменения этапа смержены в `main`, SHA merge-коммита записан. Bootstrap-публикация документов уже выполнена; это не означает завершение основания проекта или разрешение на реализацию.

### Этап 1. Схема данных и доменные контракты (ЗАВЕРШЁН — PR #5, merge SHA ca9fa5f23ea4364e6e1b7ecfb321f17e2dd4a4df)

- Создать модели аккаунтов, акций-инструментов (`TradingInstrument`), ордеров, сделок, позиций и балансных снимков.
- Ввести `TradingVenueConnector`, DTO для котировок, ордеров, сделок, лимитов и риска.
- Определить версии и правила API-контрактов `/api/v1/`; API вызывает application services, не адаптер биржи напрямую.
- Добавить миграции по согласованной схеме данных.
- Реализовать UUID `client_order_id`, уникальные ограничения и индексы.

Критерий готовности: без live-соединений можно сохранять, пересчитывать и атомарно менять состояние ордеров; тесты этапа зелёные; PR смержен в `main`, SHA записан. Для Stage 1 выполнено на PR #5: tester PASS, merge SHA `ca9fa5f23ea4364e6e1b7ecfb321f17e2dd4a4df`.

### Этап 2. Первые адаптеры площадок

- Реализовать fake-venue для детерминированных contract/integration-тестов.
- Реализовать T-Invest adapter для акций поверх официального Python SDK, используя sandbox и gRPC как основной транспорт:
  - инструменты по UID/FIGI и торговый статус;
  - market-, order- и portfolio-streams;
  - REST/gRPC reconciliation после рестарта и разрыва потока;
  - преобразование protobuf `MoneyValue`/`Quotation` в `Decimal`;
  - корректная нормализация количества акций и биржевых лотов.
- Не подключать crypto/ccxt в MVP; он добавляется отдельным этапом после стабилизации venue-контрактов.

Критерий готовности: одинаковый контрактный набор проходит на fake-venue и T-Invest sandbox; live account не используется; CI зелёный; PR смержен в `main`, SHA записан.

### Этап 3. Execution и Trading Loop

- Реализовать сервис создания и нормализации ордеров.
- Применить `ROUND_DOWN` для tick size и lot size.
- Реализовать state machine ордера, частичные fills и ретраи.
- Добавить Redis-локи и atomic database transitions.
- Реализовать management command `run_bot` на `asyncio`.
- Подключить gRPC/WebSocket reconnect и REST reconciliation после разрыва.

Критерий готовности: повторная отправка и restart не создают дублирующие ордера; тесты этапа зелёные; PR смержен в `main`, SHA записан.

### Этап 4. Риск и стратегии

- Реализовать чистые стратегии без сетевого I/O и блокирующих вызовов.
- Реализовать RiskGate: лимиты позиции, notional, просадки и доступных средств.
- Реализовать глобальный и per-strategy Kill-Switch.
- Реализовать Telegram-уведомления через durable outbox и Celery retries.
- Покрыть стратегии и risk-модели unit-тестами.
- Для MVP торговать только в T-Invest sandbox/paper-режиме.

Критерий готовности: отвергнутые риск-политикой заявки не достигают venue adapter; тесты этапа зелёные; PR смержен в `main`, SHA записан.

### Этап 5. Фоновые процессы и эксплуатация

- Настроить Celery worker и Celery Beat:
  - reconciliation;
  - синхронизация балансов;
  - stale-order cleanup;
  - отчёты;
  - отправку уведомлений.
- Добавить health/ready endpoints, метрики и structured logging.
- Добавить API authentication/authorization (короткоживущий JWT access + rotating refresh over HTTPS), версионирование `/api/v1/`, API schema и contract-тесты.
- Проверить, что мобильный/API-клиент не может обходить RiskGate, kill-switch, аудит и идемпотентность.
- Настроить Telegram alerting для stream gaps, Redis/PostgreSQL ошибок и Kill-Switch.

Критерий готовности: один restart или временная недоступность exchange/broker не теряет локальное состояние; smoke/failure tests зелёные; PR смержен в `main`, SHA записан.

## 2. План тестирования

- Unit-тесты: стратегия, RiskGate, Decimal-округление, state transitions, Pydantic-парсинг.
- Async-тесты: Django async ORM, concurrency, Redis locks, reconnects.
- Integration-тесты: fake venue и T-Invest sandbox.
- API-тесты: authentication/authorization, сериализация Decimal, версии контрактов, запрет обхода RiskGate.
- Сценарии отказа: разрыв gRPC/stream, таймаут REST, частичный fill, duplicate trade, restart процесса, повторная reconciliation.
- Нагрузочные проверки: количество подписок, queue depth, latency обработки tick/stream и конкурентные ордера.

MVP заканчивается на sandbox: успешные тесты и ручной deployment approval не включают live trading. Для live-контура потребуется отдельное решение и отдельный rollout-план.

## 3. Deployment topology

Для первого production-развертывания используется Docker Compose на одном хосте:

- `web` — Django ASGI, Admin, versioned REST API и health endpoints;
- `bot` — один `run_bot` worker на process-пару strategy/account;
- `celery-worker` — фоновые операции;
- `celery-beat` — расписание;
- `postgres` — основная база;
- `redis` — Celery broker, locks и cache.

Разделение процессов позволяет перезапускать bot без остановки web и фоновой reconciliation-инфраструктуры.

## 4. План развёртывания

### 4.1. Сборка образа

- Зафиксировать lock-файлы и версии базового Python/Django/PostgreSQL/Redis образов.
- Собрать immutable image с commit SHA или semver-тегом.
- Запустить lint, unit-тесты и integration-тесты перед сборкой.
- Сканировать образ на уязвимости.
- Не добавлять `.env`, токены или credentials в image.

### 4.2. Local и sandbox

- Поднять Compose stack с тестовой БД и Redis.
- Подключить T-Invest только через sandbox endpoint и sandbox account ID.
- Выполнить smoke-тесты и полный набор отказоустойчивости.
- Настроить Fernet key и секреты через local `.env` только для разработки.

### 4.3. Staging

- Развернуть тот же Compose stack с production-like конфигурацией.
- Применить миграции отдельным one-shot контейнером.
- Проверить readiness/liveness healthchecks.
- Подключить Telegram alerting и проверить доставку/retry outbox-событий.
- Выполнить повторный reconcile open orders после restart.
- Удерживать live-исполнение выключенным.

### 4.4. Production readiness (live trading не входит в MVP)

- Проверить backup PostgreSQL и процедуру восстановления.
- Загрузить секреты через Docker secrets или host secret manager.
- Применить миграции до запуска bot и Celery services.
- Запустить `web`, worker и beat; проверить healthchecks и API security.
- T-Invest подключать только к sandbox account; production credentials и live order submission должны быть отключены конфигурацией.
- Отдельный live rollout потребует финансового/операционного approval, повторного security review, минимальных лимитов и наблюдаемого canary-периода.

## 5. Миграции БД

- Миграции создаёт разработчик командой `python manage.py makemigrations` после изменения моделей.
- В staging и production миграции применяются отдельным контейнером `python manage.py migrate --noinput` до запуска приложений.
- Боевые миграции выполняются только после backup и explicit approval.
- Миграции не запускаются внутри trading event loop или Celery task с live-торговлей.

## 6. Стратегия отката

- Rollback приложения: redeploy предыдущего immutable-образа.
- Миграции не откатывать автоматически; использовать обратную миграцию только после анализа данных.
- При сбое bot: остановить submissions, оставить reconciliation включённым и активировать Kill-Switch.
- При сбое PostgreSQL/Redis: не создавать и не отправлять новые ордера.
- При сбое venue stream: перейти на periodic reconciliation и аварийно остановить strategy при превышении порога неизвестных статусов.
- До решения проблемы сохранять локальные `client_order_id`, exchange/broker order IDs и execution logs.

## 7. Конфигурация окружений

`local`: debug-режим, локальные контейнеры, fake venue и T-Invest sandbox.

`staging`: production-like конфигурация, T-Invest sandbox account, live trading выключен, health/API security и Telegram alerting.

`prod`: инфраструктура production-ready, но MVP подключается только к sandbox; live credentials и live order submission заблокированы до отдельного approval.

Обязательные переменные:

- `DJANGO_SECRET_KEY`;
- `DATABASE_URL`;
- `REDIS_URL`;
- `CELERY_BROKER_URL`;
- `FERNET_KEY`;
- `TINKOFF_INVEST_TOKEN`;
- `TINKOFF_INVEST_ACCOUNT_ID`;
- broker/venue credentials или ссылка на secret manager;
- параметры alerting и лимитов риска.

## 8. CI/CD последовательность

```text
commit -> lint/type/tests -> immutable image
       -> staging compose deploy -> migrations -> smoke tests
       -> sandbox/order/reconcile tests -> manual approval
       -> production-ready image deploy (sandbox credentials only) -> migrations -> health check
       -> bot start in sandbox with minimum limits
```

Дальнейшее масштабирование переводится на Kubernetes только после подтверждения потребности в нескольких хостах, повторяемых bot-репликах и автоматическом горизонтальном масштабировании.
