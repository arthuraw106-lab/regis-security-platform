"""REGIS CLI - Doctor command for health checks."""

import sys
from typing import Annotated

import typer
from rich.console import Console
from rich.panel import Panel
from rich.table import Table

app = typer.Typer(
    name="regis",
    help="REGIS CLI - Defensive cybersecurity intelligence platform",
    add_completion=False,
    no_args_is_help=True,
)

console = Console()


def check_python_version() -> tuple[bool, str]:
    """Check Python version compatibility."""
    version = sys.version_info
    if version.major == 3 and version.minor >= 12:
        return True, f"Python {version.major}.{version.minor}.{version.micro} (OK)"
    return False, f"Python {version.major}.{version.minor}.{version.micro} (requires 3.12+)"


def check_imports() -> tuple[bool, list[tuple[str, bool, str]]]:
    """Check critical imports."""
    checks = [
        ("fastapi", "FastAPI"),
        ("uvicorn", "Uvicorn"),
        ("pydantic", "Pydantic"),
        ("pydantic_settings", "Pydantic Settings"),
        ("sqlalchemy", "SQLAlchemy"),
        ("alembic", "Alembic"),
        ("asyncpg", "asyncpg"),
        ("redis", "Redis"),
        ("cryptography", "Cryptography"),
        ("argon2", "Argon2"),
        ("structlog", "Structlog"),
        ("jwt", "PyJWT"),
        ("passlib", "Passlib"),
        ("uuid_utils", "UUID Utils"),
    ]
    results = []
    all_ok = True
    for module, name in checks:
        try:
            __import__(module)
            results.append((name, True, "OK"))
        except ImportError as e:
            all_ok = False
            results.append((name, False, str(e)))
    return all_ok, results


def check_config() -> tuple[bool, list[tuple[str, bool, str]]]:
    """Check configuration loading."""
    from regis.core.config import get_settings

    results = []
    try:
        settings = get_settings()
        results.append(("Settings loaded", True, "OK"))
        results.append(("Environment", True, settings.profile))
        results.append(("Database URL", bool(settings.database.url), "Set" if settings.database.url else "Missing"))
        results.append(("Redis URL", bool(settings.redis.url), "Set" if settings.redis.url else "Missing"))
        results.append(("JWT Secret", bool(settings.security.secret_key), "Set" if settings.security.secret_key else "Missing"))
        results.append(("Master Key", True, "N/A (not in config)"))
        return True, results
    except Exception as e:
        results.append(("Settings loaded", False, str(e)))
        return False, results


def check_database() -> tuple[bool, str]:
    """Check database connectivity."""
    import asyncio

    from sqlalchemy import text
    from sqlalchemy.ext.asyncio import create_async_engine

    from regis.core.config import get_settings

    async def _check():
        settings = get_settings()
        engine = create_async_engine(str(settings.database.url))
        try:
            async with engine.connect() as conn:
                await conn.execute(text("SELECT 1"))
            await engine.dispose()
            return True, "Connected"
        except Exception as e:
            return False, str(e)

    return asyncio.run(_check())


def check_redis() -> tuple[bool, str]:
    """Check Redis connectivity."""
    import asyncio

    import redis.asyncio as redis

    from regis.core.config import get_settings

    async def _check():
        settings = get_settings()
        client = redis.from_url(str(settings.redis.url))
        try:
            await client.ping()
            await client.aclose()
            return True, "Connected"
        except Exception as e:
            return False, str(e)

    return asyncio.run(_check())


def check_migrations() -> tuple[bool, str]:
    """Check Alembic migration status."""
    import subprocess
    import sys
    from pathlib import Path

    from regis.core.config import get_settings

    try:
        settings = get_settings()
        # Find backend directory (where alembic.ini is)
        backend_dir = Path.cwd()
        while backend_dir != backend_dir.parent:
            if (backend_dir / "alembic.ini").exists():
                break
            backend_dir = backend_dir.parent
        else:
            backend_dir = Path.cwd()

        # Use alembic from the same venv as current Python
        alembic_exe = Path(sys.executable).parent / "alembic"

        result = subprocess.run(
            [str(alembic_exe), "current"],
            cwd=str(backend_dir),
            capture_output=True,
            text=True,
            env={**__import__("os").environ, "DATABASE_URL": str(settings.database.sync_url)},
        )
        if result.returncode == 0:
            return True, result.stdout.strip() or "No migrations applied"
        return False, result.stderr.strip()
    except Exception as e:
        return False, str(e)


@app.command()
def doctor(
    verbose: Annotated[bool, typer.Option("--verbose", "-v", help="Verbose output")] = False,
    json_output: Annotated[bool, typer.Option("--json", help="Output as JSON")] = False,
) -> None:
    """
    Run REGIS health checks.

    Checks:
    - Python version
    - Critical imports
    - Configuration loading
    - Database connectivity
    - Redis connectivity
    - Alembic migration status
    """
    checks = []

    # Python version
    ok, msg = check_python_version()
    checks.append(("Python Version", ok, msg))

    # Imports
    imports_ok, import_results = check_imports()
    for name, ok, msg in import_results:
        checks.append((f"Import: {name}", ok, msg))

    # Configuration
    config_ok, config_results = check_config()
    for name, ok, msg in config_results:
        checks.append((f"Config: {name}", ok, msg))

    # Database
    db_ok, db_msg = check_database()
    checks.append(("Database", db_ok, db_msg))

    # Redis
    redis_ok, redis_msg = check_redis()
    checks.append(("Redis", redis_ok, redis_msg))

    # Migrations
    mig_ok, mig_msg = check_migrations()
    checks.append(("Migrations", mig_ok, mig_msg))

    # Output
    if json_output:
        import json
        output = {"checks": [{"name": n, "ok": o, "message": m} for n, o, m in checks]}
        console.print_json(json.dumps(output))
    else:
        table = Table(title="REGIS Doctor - Health Checks", show_header=True, header_style="bold")
        table.add_column("Check", style="cyan", width=30)
        table.add_column("Status", width=10)
        table.add_column("Details", style="dim")

        all_ok = True
        for name, ok, msg in checks:
            status = "[green]PASS[/green]" if ok else "[red]FAIL[/red]"
            if not ok:
                all_ok = False
            table.add_row(name, status, msg)

        console.print(table)

        if all_ok:
            console.print(Panel("[bold green]All checks passed![/bold green]", title="Result", border_style="green"))
        else:
            console.print(Panel("[bold red]Some checks failed![/bold red]", title="Result", border_style="red"))
            sys.exit(1)


@app.command()
def version() -> None:
    """Show REGIS version."""
    from regis import __version__
    console.print(f"REGIS v{__version__}")


@app.command()
def toolrunner(
    host: Annotated[str, typer.Option("--host", help="Host to bind")] = "0.0.0.0",
    port: Annotated[int, typer.Option("--port", help="Port to bind")] = 8080,
) -> None:
    """Start the tool runner sandbox server."""
    console.print(f"Starting Tool Runner on {host}:{port}")
    # Tool runner implementation would go here
    # For now, just keep alive
    import asyncio
    asyncio.get_event_loop().run_forever()


if __name__ == "__main__":
    app()