"""SQLAlchemy async engine, session, and Unit of Work (doc 07, doc 18 §3).

- Async engine with connection pooling
- Session factory with expire_on_commit=False
- UnitOfWork pattern for transaction boundaries
- Separate roles: app (read/write), migrator (DDL), readonly (analytics)
- Redis connection pool
"""

from __future__ import annotations

import contextlib
from contextvars import ContextVar
from typing import TYPE_CHECKING, Self

import redis.asyncio as redis
from sqlalchemy.ext.asyncio import AsyncEngine, AsyncSession, async_sessionmaker, create_async_engine
from sqlalchemy.orm import DeclarativeBase

from regis.core.config import get_settings

if TYPE_CHECKING:
    from collections.abc import AsyncGenerator


class Base(DeclarativeBase):
    """Base for all ORM models. Table names = snake_case class name."""
    pass


_engine: AsyncEngine | None = None
_session_factory: async_sessionmaker[AsyncSession] | None = None
_migrator_engine: AsyncEngine | None = None
_readonly_engine: AsyncEngine | None = None

# Redis
_redis_client: redis.Redis | None = None

# Current session for UnitOfWork (contextvar)
_current_session: ContextVar[AsyncSession | None] = ContextVar("regis_current_session", default=None)


def create_engines() -> tuple[AsyncEngine, AsyncEngine, AsyncEngine]:
    """Create all three engines. Call once at startup."""
    global _engine, _migrator_engine, _readonly_engine, _session_factory

    settings = get_settings()
    db = settings.database

    # Main app engine (read/write)
    _engine = create_async_engine(
        db.url.__str__(),
        pool_size=db.pool_size,
        max_overflow=db.max_overflow,
        pool_timeout=db.pool_timeout,
        pool_recycle=db.pool_recycle,
        echo=db.echo,
        pool_pre_ping=True,
    )

    # Migrator engine (separate pool for DDL, no statement timeout)
    _migrator_engine = create_async_engine(
        db.url.__str__(),
        pool_size=2,
        max_overflow=0,
        pool_pre_ping=True,
        isolation_level="AUTOCOMMIT",
    )

    # Readonly engine (separate pool for analytics/reporting)
    _readonly_engine = create_async_engine(
        db.url.__str__(),
        pool_size=5,
        max_overflow=2,
        pool_pre_ping=True,
        execution_options={"readonly": True},
    )

    _session_factory = async_sessionmaker(
        _engine,
        class_=AsyncSession,
        expire_on_commit=False,
        autoflush=False,
    )

    return _engine, _migrator_engine, _readonly_engine


def get_engine() -> AsyncEngine:
    if _engine is None:
        create_engines()
    return _engine


def get_migrator_engine() -> AsyncEngine:
    if _migrator_engine is None:
        create_engines()
    return _migrator_engine


def get_readonly_engine() -> AsyncEngine:
    if _readonly_engine is None:
        create_engines()
    return _readonly_engine


def get_session_factory() -> async_sessionmaker[AsyncSession]:
    if _session_factory is None:
        create_engines()
    return _session_factory


@contextlib.asynccontextmanager
async def session_scope() -> AsyncGenerator[AsyncSession, None]:
    """Standalone session context manager (for scripts, tests)."""
    factory = get_session_factory()
    async with factory() as session:
        try:
            yield session
            await session.commit()
        except Exception:
            await session.rollback()
            raise


class UnitOfWork:
    """
    Unit of Work for request-scoped transactions.

    Usage:
        async with UnitOfWork() as uow:
            await uow.session.execute(...)
            await uow.commit()  # or let context manager commit on success
    """

    def __init__(self, *, session: AsyncSession | None = None):
        self._session = session
        self._token = None
        self._committed = False

    @property
    def session(self) -> AsyncSession:
        if self._session is None:
            self._session = get_session_factory()()
        return self._session

    async def __aenter__(self) -> Self:
        # Bind session to contextvar for any code that needs it
        self._token = _current_session.set(self.session)
        return self

    async def __aexit__(self, exc_type, exc_val, exc_tb) -> None:
        try:
            if exc_type is None and not self._committed:
                await self.commit()
            elif exc_type is not None:
                await self.rollback()
        finally:
            if self._token:
                _current_session.reset(self._token)
            if self._session:
                await self._session.close()

    async def commit(self) -> None:
        if not self._committed:
            await self.session.commit()
            self._committed = True

    async def rollback(self) -> None:
        await self.session.rollback()

    async def flush(self) -> None:
        await self.session.flush()


def get_current_session() -> AsyncSession | None:
    """Get the session bound to the current context (set by UnitOfWork)."""
    return _current_session.get()


async def get_db_session() -> AsyncGenerator[AsyncSession, None]:
    """FastAPI dependency for request-scoped session (without UoW commit)."""
    factory = get_session_factory()
    async with factory() as session:
        yield session


async def close_engines() -> None:
    """Shutdown all engines. Call on app shutdown."""
    global _engine, _migrator_engine, _readonly_engine, _session_factory
    for eng in (_engine, _migrator_engine, _readonly_engine):
        if eng:
            await eng.dispose()
    _engine = _migrator_engine = _readonly_engine = None
    _session_factory = None


# Redis functions

async def init_redis() -> redis.Redis:
    """Initialize Redis connection pool. Call once at startup."""
    global _redis_client
    settings = get_settings()
    r = settings.redis

    _redis_client = redis.Redis(
        host=r.host,
        port=r.port,
        password=r.password,
        db=r.db,
        max_connections=r.max_connections,
        socket_timeout=r.socket_timeout,
        socket_connect_timeout=r.socket_connect_timeout,
        decode_responses=r.decode_responses,
    )
    # Test connection
    await _redis_client.ping()
    return _redis_client


async def get_redis() -> redis.Redis:
    """Get Redis client. Initializes if not already done."""
    global _redis_client
    if _redis_client is None:
        await init_redis()
    return _redis_client


async def close_redis() -> None:
    """Close Redis connection pool. Call on app shutdown."""
    global _redis_client
    if _redis_client:
        await _redis_client.aclose()
        _redis_client = None


# Convenience functions for lifespan

async def init_db() -> None:
    """Initialize database engines."""
    create_engines()


async def close_db() -> None:
    """Close database engines."""
    await close_engines()