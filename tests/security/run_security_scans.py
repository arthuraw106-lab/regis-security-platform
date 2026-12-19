#!/usr/bin/env python3
"""
REGIS Security Test Suite
Runs SAST, SCA, and container image security scans.
"""

import argparse
import json
import subprocess
import sys
from pathlib import Path


def run_bandit(target: str = "backend/regis") -> dict:
    """Run Bandit SAST scan."""
    print("Running Bandit SAST scan...")
    try:
        result = subprocess.run(
            ["bandit", "-r", target, "-f", "json", "-o", "bandit-report.json"],
            capture_output=True,
            text=True,
            cwd="/home/ubuntu/regis"
        )
        with open("bandit-report.json") as f:
            return json.load(f)
    except Exception as e:
        return {"error": str(e), "results": []}


def run_safety() -> dict:
    """Run Safety SCA scan for vulnerable dependencies."""
    print("Running Safety SCA scan...")
    try:
        result = subprocess.run(
            ["safety", "check", "--json", "--output", "safety-report.json"],
            capture_output=True,
            text=True,
            cwd="/home/ubuntu/regis/backend"
        )
        with open("safety-report.json") as f:
            return json.load(f)
    except Exception as e:
        return {"error": str(e), "vulnerabilities": []}


def run_trivy(image: str) -> dict:
    """Run Trivy container image scan."""
    print(f"Running Trivy scan on {image}...")
    try:
        result = subprocess.run(
            ["trivy", "image", "--format", "json", "--output", "trivy-report.json", image],
            capture_output=True,
            text=True
        )
        with open("trivy-report.json") as f:
            return json.load(f)
    except Exception as e:
        return {"error": str(e), "Results": []}


def run_semgrep(target: str = "backend/regis") -> dict:
    """Run Semgrep security rules."""
    print("Running Semgrep security scan...")
    try:
        result = subprocess.run(
            ["semgrep", "--config=auto", "--json", "--output=semgrep-report.json", target],
            capture_output=True,
            text=True,
            cwd="/home/ubuntu/regis"
        )
        with open("semgrep-report.json") as f:
            return json.load(f)
    except Exception as e:
        return {"error": str(e), "results": []}


def check_bandit_results(results: dict, threshold: str = "high") -> bool:
    """Check Bandit results against threshold."""
    issues = results.get("results", [])
    high_issues = [i for i in issues if i.get("issue_severity") == "HIGH"]
    medium_issues = [i for i in issues if i.get("issue_severity") == "MEDIUM"]
    
    print(f"Bandit: {len(high_issues)} HIGH, {len(medium_issues)} MEDIUM issues")
    
    if threshold == "high" and high_issues:
        for issue in high_issues:
            print(f"  HIGH: {issue['filename']}:{issue['line_number']} - {issue['issue_text']}")
        return False
    elif threshold == "medium" and (high_issues or medium_issues):
        for issue in high_issues + medium_issues:
            print(f"  {issue['issue_severity']}: {issue['filename']}:{issue['line_number']} - {issue['issue_text']}")
        return False
    
    return True


def check_safety_results(results: dict) -> bool:
    """Check Safety results."""
    vulns = results.get("vulnerabilities", [])
    print(f"Safety: {len(vulns)} vulnerabilities found")
    
    for vuln in vulns:
        print(f"  {vuln.get('package_name', 'unknown')} {vuln.get('analyzed_version', '')}: {vuln.get('advisory', '')}")
    
    return len(vulns) == 0


def check_trivy_results(results: dict, threshold: str = "high") -> bool:
    """Check Trivy results."""
    all_vulns = []
    for target_result in results.get("Results", []):
        for vuln in target_result.get("Vulnerabilities", []):
            all_vulns.append(vuln)
    
    high_vulns = [v for v in all_vulns if v.get("Severity") in ("HIGH", "CRITICAL")]
    medium_vulns = [v for v in all_vulns if v.get("Severity") == "MEDIUM"]
    
    print(f"Trivy: {len(high_vulns)} HIGH/CRITICAL, {len(medium_vulns)} MEDIUM vulnerabilities")
    
    for vuln in high_vulns:
        print(f"  {vuln['Severity']}: {vuln['VulnerabilityID']} in {vuln.get('PkgName', 'unknown')}")
    
    if threshold == "high" and high_vulns:
        return False
    elif threshold == "medium" and (high_vulns or medium_vulns):
        return False
    
    return True


def check_semgrep_results(results: dict) -> bool:
    """Check Semgrep results."""
    findings = results.get("results", [])
    security_findings = [f for f in findings if "security" in f.get("check_id", "").lower() or 
                         f.get("extra", {}).get("metadata", {}).get("category") == "security"]
    
    print(f"Semgrep: {len(security_findings)} security findings")
    
    for finding in security_findings:
        print(f"  {finding['check_id']}: {finding['path']}:{finding['start']['line']}")
    
    return len(security_findings) == 0


def main():
    parser = argparse.ArgumentParser(description="REGIS Security Test Suite")
    parser.add_argument("--bandit", action="store_true", help="Run Bandit SAST")
    parser.add_argument("--safety", action="store_true", help="Run Safety SCA")
    parser.add_argument("--trivy", help="Run Trivy on image (e.g., regis/api:latest)")
    parser.add_argument("--semgrep", action="store_true", help="Run Semgrep")
    parser.add_argument("--all", action="store_true", help="Run all scans")
    parser.add_argument("--threshold", choices=["high", "medium"], default="high", help="Failure threshold")
    parser.add_argument("--output", default="security-report.json", help="Combined output file")
    
    args = parser.parse_args()
    
    if not any([args.bandit, args.safety, args.trivy, args.semgrep, args.all]):
        args.all = True
    
    combined = {
        "bandit": None,
        "safety": None,
        "trivy": None,
        "semgrep": None,
        "passed": True
    }
    
    if args.bandit or args.all:
        combined["bandit"] = run_bandit()
        if not check_bandit_results(combined["bandit"], args.threshold):
            combined["passed"] = False
    
    if args.safety or args.all:
        combined["safety"] = run_safety()
        if not check_safety_results(combined["safety"]):
            combined["passed"] = False
    
    if args.trivy or args.all:
        image = args.trivy or "regis/api:latest"
        combined["trivy"] = run_trivy(image)
        if not check_trivy_results(combined["trivy"], args.threshold):
            combined["passed"] = False
    
    if args.semgrep or args.all:
        combined["semgrep"] = run_semgrep()
        if not check_semgrep_results(combined["semgrep"]):
            combined["passed"] = False
    
    # Write combined report
    with open(args.output, "w") as f:
        json.dump(combined, f, indent=2)
    
    print(f"\nSecurity scan {'PASSED' if combined['passed'] else 'FAILED'}")
    print(f"Report written to {args.output}")
    
    sys.exit(0 if combined["passed"] else 1)


if __name__ == "__main__":
    main()