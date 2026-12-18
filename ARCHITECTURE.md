# Trading Bot Architecture

## 1. Scope and Goals

This repository contains a Django-based algorithmic trading platform with an asyncio trading loop and venue integrations. The project owner explicitly authorized Stage 0 on 2026-12-18; Stage 0 is in progress. This approval lifts only the Stage 0 implementation gate and does not waive or modify any architectural constraint. Later stages remain gated by the review, tester conclusion, CI, and repository merge requirements below.

The design prioritizes:

- Exactly typed market and financial values
- Idempotent order submission and reconciliation
- Separation of pure trading mathematics from exchange I/O
- Race-safe database transitions
- Automatic strategy shutdown for critical failures
- Local development and production settings separation

## 2. Architectural Layers

### Domain layer

Location: `apps/strategies/domain/`, `apps/risk/domain/`, and `apps/execution/domain/`.

Responsibilities:

- Pure strategy calculations and signal generation
- Risk decisions and position-limit calculations
- Order, position, and market-data DTOs
- State transition rules
- Decimal calculations and exchange rounding rules

Domain modules must not import Django ORM, ccxt, HTTP clients, Celery, or Redis.

### Application layer

Location: `apps/execution/application/`, `apps/strategies/application/`, and `apps/risk/application/`.

Responsibilities:

- Trading-loop orchestration
- Signal-to-risk-to-order workflow
- Exchange and order reconciliation
- Transaction boundaries and idempotency orchestration
- Redis lock acquisition

The application layer uses interfaces and never depends on a concrete exchange implementation.

### Infrastructure layer

#### Venue abstraction

The system must support crypto exchanges and traditional broker venues behind the same domain boundary. The canonical abstraction is a `TradingVenueConnector` with market-data, account, instrument, and order capabilities. A venue profile declares whether it is an exchange or broker, whether it supports spot/futures/options, and whether it uses ccxt, REST, gRPC, FIX, or WebSocket transport.

T-Invest is a broker adapter that uses the official `tinkoff-investments` Python SDK over gRPC/protobuf. Its REST endpoint is kept as an optional compatibility fallback or administration tool, not as the primary execution stream. The SDK is preferable for rapid deployment because it provides generated protobuf models and official stream implementations.


Location: `apps/exchanges/connectors/`, `apps/exchanges/adapters/`, and `apps/notifications/`.

Responsibilities:

- `ccxt.async_support` and broker SDK implementations
- Venue adapters for T-Invest and future stock/derivative brokers
- WebSocket subscriptions
- Exchange response normalization
- Pydantic parsing of external payloads
- Fernet encryption/decryption
- Celery task implementations
- Telegram and alert delivery

### Persistence layer

Location: Django `models.py`, `repositories.py`, and service classes inside each app.

Responsibilities:

- Django ORM models and migrations
- Atomic database updates
- Strategy configuration storage
- Orders, fills, trades, positions, and audit logs
- Repository-style reads and writes through async-safe adapters

No trading algorithm or exchange call belongs in `views.py`, `signals.py`, or model save hooks.

### Presentation layer

Location: `config/`, `apps/*/admin.py`, and optional `apps/*/api.py`.

Responsibilities:

- Django Admin for operator workflows
- Versioned Django REST Framework API (`/api/v1/`) for the future mobile client
- Health and readiness endpoints

The REST API is a client-facing application boundary, not a trading execution path. It authenticates and authorizes requests, validates DTOs, and calls application services. For a first mobile client, use short-lived JWT access tokens with rotating refresh tokens over HTTPS; keep account credentials and secret management operator-only in Django Admin/secret storage. The initial mobile API is read-only for account/strategy status, positions, orders, and history. It must not bypass the RiskGate, idempotency, and audit trail; any future order-control endpoint must use the same application workflow as the bot.
- URL routing and ASGI application configuration

## 3. Directory Layout

```text
trading_bot/
├── manage.py
├── pyproject.toml
├── README.md
├── .env.example
├── ARCHITECTURE.md
├── config/
│   ├── settings/
│   │   ├── base.py
│   │   ├── local.py
│   │   └── prod.py
│   ├── urls.py
│   ├── asgi.py
│   ├── celery.py
│   └── wsgi.py
├── apps/
│   ├── exchanges/
│   │   ├── models.py
│   │   ├── venues/
│   │   │   ├── base.py
│   │   │   ├── ccxt_adapter.py
│   │   │   └── tinkoff_invest_adapter.py
│   │   ├── admin.py
│   │   ├── schemas.py
│   │   ├── interfaces.py
│   │   ├── repositories.py
│   │   ├── connectors/
│   │   └── migrations/
│   ├── strategies/
│   │   ├── domain/
│   │   │   ├── interfaces.py
│   │   │   └── dtos.py
│   │   ├── application/
│   │   ├── models.py
│   │   ├── admin.py
│   │   ├── services.py
│   │   └── migrations/
│   ├── risk/
│   │   ├── domain/
│   │   ├── application/
│   │   ├── models.py
│   │   ├── services.py
│   │   └── migrations/
│   ├── execution/
│   │   ├── domain/
│   │   ├── application/
│   │   ├── models.py
│   │   ├── repositories.py
│   │   ├── services.py
│   │   ├── management/commands/run_bot.py
│   │   └── migrations/
│   └── notifications/
│       ├── models.py
│       ├── services.py
│       ├── tasks.py
│       └── migrations/
├── tests/
│   ├── domain/
│   ├── integration/
│   ├── async/
│   └── factories/
└── deploy/
    ├── docker-compose.yml
    └── Dockerfile
```

## 4. Key Contracts

All symbols use English names. Financial values are `Decimal`, timestamps are UTC datetime values or Unix milliseconds, and no money field is a `float`.

### Market and Order DTOs

```python
from decimal import Decimal
from pydantic import BaseModel, ConfigDict, Field
from typing import Annotated


class OHLCV(BaseModel):
    model_config = ConfigDict(frozen=True)

    timestamp_ms: Annotated[int, Field(ge=0)]
    open: Decimal
    high: Decimal
    low: Decimal
    close: Decimal
    volume: Decimal


class MarketLimits(BaseModel):
    model_config = ConfigDict(frozen=True)

    tick_size: Decimal
    lot_size: Decimal
    min_volume: Decimal
    max_volume: Decimal | None = None


class OrderRequest(BaseModel):
    model_config = ConfigDict(frozen=True)

    client_order_id: UUID
    symbol: str
    side: Literal["buy", "sell"]
    order_type: Literal["limit", "market"]
    volume: Decimal
    price: Decimal | None = None


class Fill(BaseModel):
    model_config = ConfigDict(frozen=True)

    venue_trade_id: str
    volume: Decimal
    price: Decimal
    fee: Decimal
    timestamp_ms: int


class RiskDecision(BaseModel):
    model_config = ConfigDict(frozen=True)

    approved: bool
    reason: str | None = None
    adjusted_volume: Decimal | None = None
```

Pydantic strict parsers must reject NaN, infinity, booleans, and non-numeric financial values. ccxt payload numbers should be normalized by the adapter before constructing a Decimal DTO.

### TradingVenueConnector protocol

```python
class TradingVenueConnector(Protocol):
    async def connect(self) -> None: ...

    async def close(self) -> None: ...

    async def fetch_ohlcv(
        self,
        symbol: str,
        timeframe: str,
        limit: int,
    ) -> tuple[OHLCV, ...]: ...

    async def subscribe(
        self,
        symbol: str,
        timeframe: str,
        callback: Callable[[OHLCV], Awaitable[None]],
    ) -> None: ...

    async def place_order(self, request: OrderRequest) -> ExchangeOrderStatus: ...

    async def cancel_order(
        self,
        exchange_order_id: str,
        symbol: str,
    ) -> ExchangeOrderStatus: ...

    async def fetch_order(
        self,
        exchange_order_id: str,
        symbol: str,
    ) -> ExchangeOrderStatus: ...

    async def fetch_limits(self, symbol: str) -> MarketLimits: ...

    async def fetch_balance(self) -> Mapping[str, Decimal]: ...
```

The protocol is responsible for normalized venue data. A concrete connector owns credentials, venue error mapping, reconnect policy, transport limits, and REST/gRPC/WebSocket retries.

#### T-Invest adapter requirements

The T-Invest adapter must use the official Python SDK by default. It maps `instrument_uid`, `figi`, account ID, exchange class, and trading status into normalized domain DTOs. Money and quantity values from protobuf `MoneyValue` and `Quotation` structures are converted once at the adapter boundary into `Decimal` and never passed as float.

Primary T-Invest capabilities:

- gRPC/SDK market streams: candle, order book, last price, last trades, and trading status subscriptions
- WebSocket proxy: `wss://invest-public-api.tinkoff.ru/ws/` for clients that cannot use gRPC, with `json` or `json-proto` subprotocol and bearer-token authentication
- Order streams: trades and order state updates
- Operations streams: positions and portfolio updates
- REST/gRPC methods: instruments, accounts, portfolio, positions, historical candles, order placement, cancellation, and reconciliation
- Sandbox: separate adapter configuration and sandbox account lifecycle

T-Invest subscription messages are normalized in the same way as ccxt candles. The canonical instrument key remains a venue-qualified key such as `tinkoff:instrument_uid:<uid>`, while `figi` and ticker are retained as secondary metadata.

Streaming requirements:

- Exponential reconnect for market and order streams
- Periodic ping/heartbeat handling
- Resubscribe after reconnect
- Reject stale candle timestamps and trading-status changes outside market hours
- Record stream age in health metrics
- Use REST reconciliation for all open orders after restart or stream gap
- Subscribe to order trades and portfolio/positions streams for execution accounting

### Strategy protocol

```python
class Strategy(Protocol):
    name: str

    def generate_signal(
        self,
        candles: tuple[OHLCV, ...],
        position: PositionSnapshot | None,
        context: StrategyContext,
    ) -> Signal: ...
```

Strategy logic must be deterministic and use no I/O or wall-clock calls. Candle and order state are passed into the pure function. Signal actions are `hold`, `buy`, or `sell` and remain distinct from broker order commands.

### RiskGate protocol

```python
class RiskGate(Protocol):
    async def check(
        self,
        order: OrderRequest,
        portfolio: PortfolioSnapshot,
    ) -> RiskDecision: ...
```

RiskGate responsibility is limited to position limits, notional limits, drawdown limits, exposure, minimum-volume checks, and kill-switch state. It must be side-effect-free relative to order placement and use immutable snapshots.

### OrderExecutor protocol

```python
class OrderExecutor(Protocol):
    async def execute(self, request: OrderRequest) -> ExecutionResult: ...

    async def reconcile(self, client_order_id: UUID) -> ExecutionResult: ...

    async def cancel(self, client_order_id: UUID) -> ExecutionResult: ...
```

The executor owns submission locking, request normalization, persistence, exchange submission, and reconciliation. It must not contain strategy calculations or risk policy.

## 5. Django Data Model

### `apps.exchanges`

- `TradingAccount`
  - `id: BigAutoField`
  - `name: CharField(max_length=100)`
  - `venue_id: CharField(max_length=50)`
  - `credentials_ciphertext: TextField`
  - `venue_type: CharField(max_length=30)` — `exchange` or `broker`
  - `transport: CharField(max_length=30)` — `ccxt`, `grpc`, `rest`, or `websocket`
  - `broker_account_id: CharField(max_length=100, null=True, blank=True)` — T-Invest account ID
  - `is_testnet: BooleanField(default=False)`
  - `is_active: BooleanField(default=True)`
  - `created_at: DateTimeField(auto_now_add=True)`
  - Unique constraint: `(venue_id, name)`
- `TradingInstrument` (venue-neutral instrument model; avoids a crypto-specific `TradingPair` name)
  - `trading_account: ForeignKey(TradingAccount, on_delete=PROTECT)`
  - `symbol: CharField(max_length=40)` — venue-local ticker or canonical instrument symbol
  - `instrument_uid: CharField(max_length=100, null=True, blank=True)` — T-Invest instrument UID
  - `figi: CharField(max_length=40, null=True, blank=True)` — T-Invest FIGI/legacy identifier
  - `instrument_type: CharField(max_length=20)` — `share` for MVP; future values may include `crypto_spot`
  - `currency: CharField(max_length=20)` — settlement currency
  - `lot_size: DecimalField(max_digits=20, decimal_places=8)` — number of shares per venue lot
  - `tick_size: DecimalField(max_digits=20, decimal_places=8)` — minimum price increment
  - `min_volume: DecimalField(max_digits=20, decimal_places=8)`
  - `is_active: BooleanField(default=True)`
  - Unique constraint: `(trading_account, symbol)`
  - Index: `(trading_account, is_active)`

  Crypto-specific base/quote asset fields should be added by a later crypto adapter/model extension, not required for the shares-only MVP. MVP quantities are expressed in shares in the domain and persistence layers; the T-Invest adapter converts to/from broker lots at the boundary using the instrument's lot size.

API keys and secrets are not stored in separate plaintext fields. A versioned Fernet ciphertext string or encrypted key-value structure is used for account credentials.

### `apps.strategies`

- `StrategyConfig`
  - `id: BigAutoField`
  - `name: CharField(max_length=100)`
  - `strategy_type: CharField(max_length=100)`
  - `trading_account: ForeignKey(TradingAccount, PROTECT)`
  - `trading_instrument: ForeignKey(TradingInstrument, PROTECT)`
  - `parameters: JSONField()`
  - `is_active: BooleanField(default=False)`
  - `kill_switch_reason: TextField(blank=True)`
  - `created_at/updated_at: DateTimeField`
  - Unique constraint: `(trading_account, trading_instrument, strategy_type, name)`
- `StrategySignal`
  - `strategy: ForeignKey(StrategyConfig, CASCADE)`
  - `trading_instrument: ForeignKey(TradingInstrument, PROTECT)`
  - `action: CharField(max_length=10)`
  - `confidence: DecimalField(max_digits=20, decimal_places=8, null=True)`
  - `candle_timestamp_ms: BigIntegerField()`
  - `created_at: DateTimeField(auto_now_add=True)`
  - Index: `(strategy, -created_at)`
  - Unique constraint: `(strategy, candle_timestamp_ms, trading_instrument)`

### `apps.risk`

- `RiskPolicy`
  - `strategy: OneToOneField(StrategyConfig, CASCADE)`
  - `max_position_volume: DecimalField(max_digits=20, decimal_places=8)`
  - `max_order_notional: DecimalField(max_digits=20, decimal_places=8)`
  - `max_drawdown_percent: DecimalField(max_digits=20, decimal_places=8)`
  - `is_active: BooleanField(default=True)`
- `RiskEvent`
  - `strategy: ForeignKey(StrategyConfig, CASCADE)`
  - `event_type: CharField(max_length=50)`
  - `reason: TextField()`
  - `created_at: DateTimeField(auto_now_add=True)`
  - Index: `(strategy, -created_at)`

### `apps.execution`

- `Order`
  - `id: BigAutoField`
  - `client_order_id: UUIDField(default=uuid.uuid4, unique=True, editable=False)`
  - `exchange_order_id: CharField(max_length=128, blank=True, null=True)`
  - `strategy: ForeignKey(StrategyConfig, PROTECT)`
  - `trading_instrument: ForeignKey(TradingInstrument, PROTECT)`
  - `side: CharField(max_length=4)`
  - `order_type: CharField(max_length=10)`
  - `status: CharField(max_length=32)`
  - `requested_volume: DecimalField(max_digits=20, decimal_places=8)`
  - `requested_price: DecimalField(..., null=True, blank=True)`
  - `filled_volume: DecimalField(max_digits=20, decimal_places=8, default=0)`
  - `average_fill_price: DecimalField(..., null=True, blank=True)`
  - `fee: DecimalField(max_digits=20, decimal_places=8, default=0)`
  - `submitted_at: DateTimeField(null=True, blank=True)`
  - `created_at/updated_at: DateTimeField`
  - Unique constraint: `(client_order_id,)`
  - Index: `(strategy, status, -created_at)`
  - Index: `(exchange_order_id,)` with exchange ids nullable
- `Trade`
  - `order: ForeignKey(Order, CASCADE, related_name="trades")`
  - `venue_trade_id: CharField(max_length=128)`
  - `volume: DecimalField(max_digits=20, decimal_places=8)`
  - `price: DecimalField(max_digits=20, decimal_places=8)`
  - `fee: DecimalField(max_digits=20, decimal_places=8)`
  - `executed_at: DateTimeField()`
  - Unique constraint: `(order, venue_trade_id)`
- `Position`
  - `strategy: ForeignKey(StrategyConfig, PROTECT)`
  - `trading_instrument: ForeignKey(TradingInstrument, PROTECT)`
  - `side: CharField(max_length=10)`
  - `volume: DecimalField(max_digits=20, decimal_places=8)`
  - `average_entry_price: DecimalField(max_digits=20, decimal_places=8)`
  - `realized_pnl: DecimalField(max_digits=20, decimal_places=8, default=0)`
  - `updated_at: DateTimeField(auto_now=True)`
  - Unique constraint: `(strategy, trading_instrument)`
- `BalanceSnapshot`
  - `trading_account: ForeignKey(TradingAccount, CASCADE)`
  - `asset: CharField(max_length=20)`
  - `free: DecimalField(max_digits=20, decimal_places=8)`
  - `used: DecimalField(max_digits=20, decimal_places=8)`
  - `total: DecimalField(max_digits=20, decimal_places=8)`
  - `captured_at: DateTimeField()`
  - Unique constraint: `(trading_account, asset, captured_at)`

## 6. Order State Machine

```text
DRAFT
  -> SUBMITTING
  -> OPEN
  -> PARTIALLY_FILLED -> OPEN
                         -> FILLED
  -> CANCELED
  -> REJECTED
  -> FAILED
  -> UNKNOWN

UNKNOWN -> OPEN | PARTIALLY_FILLED | FILLED | CANCELED | REJECTED | FAILED
```

Rules:

- `DRAFT` means the order exists only locally and has not been submitted.
- `SUBMITTING` prevents concurrent executor attempts from duplicating submission.
- `OPEN`, `PARTIALLY_FILLED`, `FILLED`, `CANCELED`, `REJECTED`, and `FAILED` are exchange-visible or terminal states.
- `UNKNOWN` is used when exchange status cannot be determined and reconciliation must continue.

Submission and fill application use database transactions and lock the `Order` row. Partial fills create exactly one `Trade` per `(order, venue_trade_id)`. Each update verifies that the fill volume cannot exceed the requested volume and transitions atomically to `FILLED` only when remaining volume is zero.

Every order keeps a stable UUID `client_order_id`. The exchange adapter passes this ID whenever the exchange supports it. Retries first search or upsert locally by `client_order_id`, then reconcile by exchange order ID, and never create a second order row.

Redis lock key: `lock:order:{client_order_id}` with a short lease and fencing token. The database unique constraint remains the final source of truth.

## 7. Runtime Flows

### Async Trading Loop

The `run_bot` Django management command starts one asyncio loop per worker process.

```text
Exchange WebSocket
  -> normalized OHLCV
  -> strategy signal
  -> risk snapshot
  -> risk decision
  -> ROUND_DOWN/lot and tick normalization
  -> Redis order lock
  -> atomic order creation (DRAFT)
  -> exchange place_order
  -> local status update
  -> fill reconciliation
  -> position update and alert if needed
```

The loop must use `aget`, `acreate`, `asave`, `async for`, or `sync_to_async` for Django ORM access. No blocking HTTP clients, `time.sleep`, or synchronous database calls are allowed in the event loop. Reconnect backoff uses `asyncio.sleep`.

### Celery Workflows

Celery handles CPU-heavy and periodic work:

- `run_backtest`: execute historical backtests
- `sync_balances`: poll account balances
- `reconcile_open_orders`: compare local open orders with the exchange
- `generate_daily_report`: aggregate executions and P&L
- `send_alert`: deliver notifications with retry
- `cancel_stale_orders`: cancel orders older than the configured limit

### Scheduler

Celery Beat schedules reconciliation, balance synchronization, stale-order cleanup, report creation, and drawdown checks. WebSocket subscriptions remain in management-command processes, not Celery workers.

### Cross-process Safety

Redis locks cover submissions, reconciliation, and position updates. Lock ownership includes a process-specific fencing token stored in the database or Redis. Lock release is performed only by the owner. PostgreSQL unique constraints and row locks remain mandatory; Redis is not a substitute for database integrity.

## 8. Configuration and Secrets

### `.env.example`

```dotenv
DJANGO_SETTINGS_MODULE=config.settings.local
DJANGO_SECRET_KEY=change-me
DATABASE_URL=postgresql://trading:trading@postgres:5432/trading
REDIS_URL=redis://redis:6379/0
CELERY_BROKER_URL=redis://redis:6379/1
CELERY_RESULT_BACKEND=redis://redis:6379/2
FERNET_KEY=replace-with-a-generated-key
TELEGRAM_BOT_TOKEN=
TELEGRAM_CHAT_ID=
LOG_LEVEL=INFO
```

All secrets are loaded with `django-environ` or `pydantic-settings`.

T-Invest credentials are stored as encrypted account credentials, while `TINKOFF_INVEST_TOKEN` may be injected as an environment variable for local-only sandbox startup. Production credentials must come from Docker secrets or the host secret manager. `TINKOFF_INVEST_ACCOUNT_ID` is a broker account identifier and must not be treated as a credential. Sandbox mode must use the separate T-Invest sandbox endpoint and a sandbox account ID.

### Settings

- `base.py`: timezone, UTC, database-independent apps, installed middleware, templates, Celery, logging, REST configuration
- `local.py`: development database and debug settings, testnet connectors
- `prod.py`: production secret lookup, strict host configuration, TLS and hardened logging

Mandatory settings:

```python
USE_TZ = True
TIME_ZONE = "UTC"
```

Environment variables hold deployment secrets and infrastructure endpoints. Plaintext exchange API keys must not enter the database. Account credentials use Fernet and have a key identifier and ciphertext version. The Fernet key remains only in environment variables or a secret manager.

## 9. Resilience

- WebSocket disconnection: exponential reconnect, resubscribe, compare sequence/candle timestamps, and reconcile open orders.
- REST timeout or exchange ambiguity: preserve `UNKNOWN` and enqueue reconciliation.
- Critical reconciliation failure: set `StrategyConfig.is_active=False`, create a `RiskEvent`, and send a high-priority alert.
- Duplicate WebSocket events: unique constraints and idempotent state application.
- Duplicate REST retries: stable UUID client order ID and database unique constraints.
- Partial fills: persist each exchange trade once and update local `filled_volume` atomically.
- Process restart: load active strategies from the database, resubscribe, reconcile open orders, and resume only after reconciliation.
- Redis outage: pause order submission and reconciliation rather than trading with degraded state.
- Circuit breakers: stop submissions after a configurable threshold of exchange or reconciliation errors.

Health metrics should include active WebSocket connections, last market event age, last successful reconciliation age, open order count, submissions, rejects, retries, queue depth, and kill-switch count. Alerts cover disconnection, reconciliation failure, drawdown breach, abnormal exchange rejection, balance mismatch, and Redis/PostgreSQL degradation.

## 10. Testing Strategy

### Pure unit tests

- Strategy signal math and candle boundaries
- Risk policy calculations
- Decimal rounding through `ROUND_DOWN`
- Tick-size and lot-size normalization
- Minimum/maximum volume validation
- Order state transition validity
- Pydantic external payload parsing
- Kill-switch decision logic

### Integration tests

- Django models and constraints
- Async repositories with `pytest-django` and `pytest-asyncio`
- Fake venue implementation of `TradingVenueConnector`
- Partial-fill and duplicate-trade handling
- Order retry and reconciliation paths
- Redis lock behavior
- Celery task routing and retries

### Mocking ccxt

ccxt is mocked at the connector boundary, never in strategy or risk tests. Tests provide `OHLCV`, `ExchangeOrderStatus`, and `Fill` DTO fixtures. No test should depend on a real exchange or live credentials.

### Async ORM tests

Tests verify that trading-loop code uses async Django APIs or `sync_to_async`. They should run on a test database and assert row locks and unique constraint behavior under concurrent tasks.

## 11. Implementation Milestones

### Repository delivery and stage gate

- The canonical remote is `https://github.com/sergey-pyatlin/trading_bot` (`main`); repository documents are the source of truth.
- Every documentation change must be accompanied by a repository update in the same task: commit and push the change, then merge its pull request into `main`. A local-only documentation edit must not be reported as complete. If repository access or CI blocks publication, report the blocker explicitly.
- Every successfully completed stage must be recorded in this repository before work proceeds to the next stage: commit and push the stage branch, then merge its pull request into `main`. The stage is complete only after merge; record the resulting merge commit SHA in the plan/release notes.
- Work on a short-lived feature branch and merge through a pull request after required CI checks pass. The initial repository bootstrap may push the first reviewed commit directly to `main` because the remote is empty; subsequent stages use pull requests.
- Keep commits scoped to the stage; do not commit secrets, local environment files, or live credentials. Do not start the next stage if push/merge access or required CI is unavailable.
- Current status: Stage 0 was completed and merged through PR #3. Merge commit: `014b4e0a412c88fefb6c1c5589e58fb85019b322`. The project owner approved Stage 1 on 2026-12-18; Stage 1 passed the tester gate and was merged through PR #5. Merge commit: `ca9fa5f23ea4364e6e1b7ecfb321f17e2dd4a4df`. Stage 2 is not authorized until a separate owner approval is recorded.

### Stage 0: Repository and project foundation (COMPLETED — PR #3, MERGE 014B4E0A412C88FEF6C1C5589E58FB85019B322)

### Stage 1: Domain, persistence, and contracts (COMPLETED — PR #5, MERGE CA9FA5F23EA4364E6E1B7ECFB321F17E2DD4ADF)

- Completed bootstrap: connect the local working copy to GitHub, publish the architecture/plan documents, configure Git author identity, and verify authenticated push access.
- Remaining work after explicit approval: add project metadata, CI, Django settings, PostgreSQL, Redis, and Celery configuration.
- Keep local, staging, T-Invest sandbox, and future production settings separate.
- Add the versioned DRF API skeleton, Django Admin, and health endpoints.
- Gate completion on green CI and the bootstrap commit pushed to `main`.

### Stage 1: Domain, persistence, and contracts

- Implement `TradingInstrument` for T-Invest shares, domain DTOs, repositories, and initial migrations after model review.
- Add order state transitions, idempotency constraints, audit events, and Decimal/tick/lot normalization.
- Add fake venue contract tests before connecting to T-Invest.

### Stage 2: Venue adapters

- Implement the fake venue and official T-Invest SDK adapter for shares, sandbox accounts, market/order/portfolio streams, and REST/gRPC reconciliation.
- Normalize broker quantities, statuses, errors, and protobuf money/quotation values at the adapter boundary.
- Keep crypto support as a later `ccxt.async_support` adapter; do not make it a dependency for the shares MVP.

### Stage 3: Execution and Trading Loop

- Implement the `run_bot` loop, execution service, Redis leases, safe transaction boundaries, and restart reconciliation.
- Resume strategy execution only after successful reconciliation; retries must preserve `client_order_id` and never duplicate orders.

### Stage 4: Risk, strategy, API, and notifications

- Add one deterministic strategy, RiskGate, per-strategy and global kill-switches, and paper/sandbox execution.
- Add authenticated `/api/v1/` endpoints for status/configuration and read-only account, position, order, and history views. Any future order-control endpoint must call the same application service and RiskGate as the bot.
- Add Telegram delivery through a durable outbox and Celery retries.

### Stage 5: Operations and controlled rollout

- Add monitoring, health/readiness checks, backups, immutable images, one-shot migration deployment, and restart/failure tests.
- Promote from fake venue to T-Invest sandbox soak testing. Live trading is out of scope until a separate approval and rollout plan.
- A stage is complete only after its CI/tests pass and its PR is merged to `main` (except the initial bootstrap push); record the resulting commit SHA.

## 12. Confirmed Scope and Deferred Decisions

Confirmed MVP scope:

- Python 3.11+ and Django 5.0+; PostgreSQL; Redis/Celery.
- T-Invest official Python SDK with gRPC as the primary integration; sandbox only for the MVP.
- Shares only; futures, options, margin, and live brokerage execution are out of scope.
- Versioned Django REST Framework API is required for future mobile integration; Admin remains the operator interface.
- Telegram is the first alert channel.
- Crypto is a future venue adapter (likely `ccxt.async_support`), not part of the initial release.
- One bot worker owns a strategy/account pair; horizontal execution scaling requires explicit ownership/fencing design.
- Fill and fee accounting is based on broker execution records; quantities are normalized using instrument lot size.

Deferred for product clarification before live trading: number of accounts/symbols, concrete strategy and risk thresholds, API authentication provider/mobile token lifecycle, and production broker credentials. TimescaleDB is deferred until PostgreSQL candle storage proves insufficient.
