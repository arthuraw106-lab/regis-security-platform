#!/usr/bin/env python3
"""
REGIS Migration Test Suite
Tests upgrade/downgrade migrations and data integrity.
"""

import argparse
import subprocess
import sys
import tempfile
from pathlib import Path


def run_command(cmd: list[str], cwd: str = None, env: dict = None) -> subprocess.CompletedProcess:
    """Run command and return result."""
    print(f"Running: {' '.join(cmd)}")
    return subprocess.run(cmd, cwd=cwd, env=env, capture_output=True, text=True)


def get_current_revision() -> str:
    """Get current alembic revision."""
    result = run_command(["alembic", "current"], cwd="/home/ubuntu/regis/backend")
    if result.returncode == 0:
        for line in result.stdout.splitlines():
            if line.strip() and not line.startswith("INFO"):
                return line.split()[0]
    return ""


def get_all_revisions() -> list[str]:
    """Get all alembic revisions in order."""
    result = run_command(["alembic", "history", "--verbose"], cwd="/home/ubuntu/regis/backend")
    revisions = []
    if result.returncode == 0:
        for line in result.stdout.splitlines():
            if "->" in line:
                rev = line.split("->")[0].strip()
                if rev:
                    revisions.append(rev)
    return list(reversed(revisions))  # oldest first


def test_upgrade_downgrade(target_revision: str = None) -> bool:
    """Test upgrade to head and downgrade to base."""
    print("\n=== Testing Upgrade/Downgrade Cycle ===")
    
    # Get current revision
    current = get_current_revision()
    print(f"Current revision: {current}")
    
    # Upgrade to head
    print("Upgrading to head...")
    result = run_command(["alembic", "upgrade", "head"], cwd="/home/ubuntu/regis/backend")
    if result.returncode != 0:
        print(f"Upgrade failed: {result.stderr}")
        return False
    print("Upgrade successful")
    
    # Verify all tables exist
    if not verify_schema():
        return False
    
    # Downgrade to base (if not initial)
    if target_revision:
        print(f"Downgrading to {target_revision}...")
        result = run_command(["alembic", "downgrade", target_revision], cwd="/home/ubuntu/regis/backend")
        if result.returncode != 0:
            print(f"Downgrade failed: {result.stderr}")
            return False
        print("Downgrade successful")
        
        # Upgrade again
        print("Upgrading back to head...")
        result = run_command(["alembic", "upgrade", "head"], cwd="/home/ubuntu/regis/backend")
        if result.returncode != 0:
            print(f"Re-upgrade failed: {result.stderr}")
            return False
        print("Re-upgrade successful")
    
    return True


def verify_schema() -> bool:
    """Verify database schema matches models."""
    print("Verifying schema...")
    
    # Run alembic check
    result = run_command(["alembic", "check"], cwd="/home/ubuntu/regis/backend")
    if result.returncode != 0:
        print(f"Schema check failed: {result.stderr}")
        return False
    
    print("Schema verification passed")
    return True


def test_data_integrity() -> bool:
    """Test data integrity after migration."""
    print("\n=== Testing Data Integrity ===")
    
    # This would connect to a test database and verify:
    # - All tables have expected columns
    # - Foreign keys work
    # - Indexes exist
    # - Constraints enforced
    # - Data can be inserted/queried
    
    # For now, run the existing test suite
    result = run_command([
        "pytest", "tests/test_p7_models.py", "tests/test_p8_models.py",
        "-v", "--tb=short"
    ], cwd="/home/ubuntu/regis/backend")
    
    if result.returncode != 0:
        print(f"Data integrity tests failed: {result.stdout}")
        return False
    
    print("Data integrity tests passed")
    return True


def test_migration_performance() -> bool:
    """Test migration execution time."""
    print("\n=== Testing Migration Performance ===")
    
    import time
    
    start = time.time()
    result = run_command(["alembic", "upgrade", "head"], cwd="/home/ubuntu/regis/backend")
    elapsed = time.time() - start
    
    if result.returncode != 0:
        print(f"Migration failed: {result.stderr}")
        return False
    
    print(f"Migration completed in {elapsed:.2f}s")
    
    # Threshold: should complete in < 30 seconds for empty DB
    if elapsed > 30:
        print(f"WARNING: Migration took {elapsed:.2f}s (threshold: 30s)")
    
    return True


def generate_migration_report(output: str) -> bool:
    """Generate migration report."""
    print("\n=== Generating Migration Report ===")
    
    revisions = get_all_revisions()
    
    report = {
        "total_revisions": len(revisions),
        "revisions": revisions,
        "current": get_current_revision(),
        "timestamp": subprocess.run(["date", "-u", "+%Y-%m-%dT%H:%M:%SZ"], capture_output=True, text=True).stdout.strip()
    }
    
    import json
    with open(output, "w") as f:
        json.dump(report, f, indent=2)
    
    print(f"Migration report written to {output}")
    return True


def main():
    parser = argparse.ArgumentParser(description="REGIS Migration Test Suite")
    parser.add_argument("--upgrade-downgrade", action="store_true", help="Test upgrade/downgrade cycle")
    parser.add_argument("--data-integrity", action="store_true", help="Test data integrity")
    parser.add_argument("--performance", action="store_true", help="Test migration performance")
    parser.add_argument("--report", help="Generate migration report")
    parser.add_argument("--all", action="store_true", help="Run all tests")
    parser.add_argument("--target-revision", help="Target revision for downgrade test")
    
    args = parser.parse_args()
    
    if not any([args.upgrade_downgrade, args.data_integrity, args.performance, args.report, args.all]):
        args.all = True
    
    success = True
    
    if args.upgrade_downgrade or args.all:
        success &= test_upgrade_downgrade(args.target_revision)
    
    if args.data_integrity or args.all:
        success &= test_data_integrity()
    
    if args.performance or args.all:
        success &= test_migration_performance()
    
    if args.report or args.all:
        success &= generate_migration_report(args.report or "migration-report.json")
    
    print(f"\nMigration tests {'PASSED' if success else 'FAILED'}")
    sys.exit(0 if success else 1)


if __name__ == "__main__":
    main()