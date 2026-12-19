#!/usr/bin/env python3
"""
REGIS Soak Test Runner
Runs extended load test to validate stability under sustained load.
"""

import argparse
import subprocess
import sys
import time
from pathlib import Path


def run_soak_test(
    host: str,
    duration: str = "4h",
    users: int = 50,
    spawn_rate: int = 5,
    output_dir: str = "./soak_results"
):
    """Run soak test using locust."""
    
    Path(output_dir).mkdir(parents=True, exist_ok=True)
    
    timestamp = time.strftime("%Y%m%d_%H%M%S")
    html_report = f"{output_dir}/soak_report_{timestamp}.html"
    csv_prefix = f"{output_dir}/soak_{timestamp}"
    
    cmd = [
        "locust",
        "-f", str(Path(__file__).parent / "locustfile.py"),
        "--host", host,
        "--users", str(users),
        "--spawn-rate", str(spawn_rate),
        "--run-time", duration,
        "--headless",
        "--html", html_report,
        "--csv", csv_prefix,
        "--loglevel", "INFO"
    ]
    
    print(f"Starting soak test: {' '.join(cmd)}")
    
    try:
        result = subprocess.run(cmd, check=True, capture_output=True, text=True)
        print(result.stdout)
        print(f"Soak test completed. Report: {html_report}")
        return True
    except subprocess.CalledProcessError as e:
        print(f"Soak test failed: {e.stderr}")
        return False


def validate_soak_results(csv_prefix: str, thresholds: dict) -> bool:
    """Validate soak test results against thresholds."""
    import pandas as pd
    
    stats_file = f"{csv_prefix}_stats.csv"
    if not Path(stats_file).exists():
        print(f"Stats file not found: {stats_file}")
        return False
    
    df = pd.read_csv(stats_file)
    
    # Check p95 latency
    p95_col = [c for c in df.columns if "95%" in c or "p95" in c.lower()][0]
    max_p95 = df[p95_col].max()
    if max_p95 > thresholds.get("max_p95_ms", 500):
        print(f"FAIL: Max p95 latency {max_p95}ms exceeds threshold {thresholds['max_p95_ms']}ms")
        return False
    
    # Check error rate
    error_rate = df["Failure Count"].sum() / df["Request Count"].sum() if df["Request Count"].sum() > 0 else 0
    if error_rate > thresholds.get("max_error_rate", 0.01):
        print(f"FAIL: Error rate {error_rate:.2%} exceeds threshold {thresholds['max_error_rate']:.2%}")
        return False
    
    # Check throughput
    min_rps = df["Requests/s"].min()
    if min_rps < thresholds.get("min_rps", 10):
        print(f"FAIL: Min RPS {min_rps:.1f} below threshold {thresholds['min_rps']}")
        return False
    
    print("All soak test thresholds passed!")
    print(f"  Max p95 latency: {max_p95:.1f}ms")
    print(f"  Error rate: {error_rate:.2%}")
    print(f"  Min RPS: {min_rps:.1f}")
    return True


def main():
    parser = argparse.ArgumentParser(description="REGIS Soak Test Runner")
    parser.add_argument("--host", required=True, help="Target host URL (e.g., https://api.regis.example.com)")
    parser.add_argument("--duration", default="4h", help="Test duration (e.g., 4h, 30m)")
    parser.add_argument("--users", type=int, default=50, help="Number of concurrent users")
    parser.add_argument("--spawn-rate", type=int, default=5, help="Users per second to spawn")
    parser.add_argument("--output-dir", default="./soak_results", help="Output directory")
    parser.add_argument("--validate-only", help="Validate existing results (provide csv prefix)")
    
    args = parser.parse_args()
    
    thresholds = {
        "max_p95_ms": 500,
        "max_error_rate": 0.01,
        "min_rps": 10
    }
    
    if args.validate_only:
        success = validate_soak_results(args.validate_only, thresholds)
        sys.exit(0 if success else 1)
    
    success = run_soak_test(
        host=args.host,
        duration=args.duration,
        users=args.users,
        spawn_rate=args.spawn_rate,
        output_dir=args.output_dir
    )
    
    if success:
        # Find latest CSV and validate
        import glob
        csv_files = glob.glob(f"{args.output_dir}/soak_*_stats.csv")
        if csv_files:
            latest = max(csv_files, key=lambda x: Path(x).stat().st_mtime)
            csv_prefix = latest.replace("_stats.csv", "")
            validate_soak_results(csv_prefix, thresholds)
    
    sys.exit(0 if success else 1)


if __name__ == "__main__":
    main()