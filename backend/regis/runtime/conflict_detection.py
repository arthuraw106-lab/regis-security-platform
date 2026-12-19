"""Conflict detection between findings and plan nodes."""

from __future__ import annotations

from dataclasses import dataclass
from enum import Enum
from typing import Any


class ConflictType(str, Enum):
    """Types of conflicts that can be detected."""
    DUPLICATE_FINDING = "duplicate_finding"
    CONTRADICTORY_SEVERITY = "contradictory_severity"
    CONTRADICTORY_CLASSIFICATION = "contradictory_classification"
    OVERLAPPING_SCOPE = "overlapping_scope"
    CIRCULAR_DEPENDENCY = "circular_dependency"
    RESOURCE_CONFLICT = "resource_conflict"
    POLICY_VIOLATION = "policy_violation"


class ConflictSeverity(str, Enum):
    """Severity of a conflict."""
    INFO = "info"
    WARNING = "warning"
    ERROR = "error"
    CRITICAL = "critical"


@dataclass
class Conflict:
    """Represents a detected conflict."""
    conflict_type: ConflictType
    severity: ConflictSeverity
    message: str
    node_ids: list[str] | None = None
    finding_ids: list[str] | None = None
    details: dict[str, Any] | None = None
    suggested_resolution: str | None = None


class ConflictDetector:
    """Detects conflicts in findings and plan execution."""

    def __init__(self) -> None:
        self.detectors = [
            self._detect_duplicate_findings,
            self._detect_contradictory_severity,
            self._detect_contradictory_classification,
            self._detect_overlapping_scope,
            self._detect_circular_dependency,
            self._detect_resource_conflict,
            self._detect_policy_violation,
        ]

    def detect_all(
        self,
        findings: list[dict[str, Any]],
        plan_nodes: list[dict[str, Any]] | None = None,
        context: dict[str, Any] | None = None,
    ) -> list[Conflict]:
        """Run all conflict detectors."""
        conflicts = []
        for detector in self.detectors:
            try:
                conflicts.extend(detector(findings, plan_nodes, context or {}))
            except Exception as e:
                conflicts.append(Conflict(
                    conflict_type=ConflictType.POLICY_VIOLATION,
                    severity=ConflictSeverity.WARNING,
                    message=f"Detector {detector.__name__} failed: {e}",
                ))
        return conflicts

    def _detect_duplicate_findings(
        self,
        findings: list[dict[str, Any]],
        plan_nodes: list[dict[str, Any]] | None,
        context: dict[str, Any],
    ) -> list[Conflict]:
        """Detect duplicate findings (same file, line, message)."""
        conflicts = []
        seen = {}

        for finding in findings:
            key = self._finding_key(finding)
            if key in seen:
                conflicts.append(Conflict(
                    conflict_type=ConflictType.DUPLICATE_FINDING,
                    severity=ConflictSeverity.WARNING,
                    message=f"Duplicate finding detected: {key}",
                    finding_ids=[seen[key], finding.get("id", "unknown")],
                    details={"key": key, "first": seen[key], "second": finding.get("id")},
                    suggested_resolution="Deduplicate findings before reporting",
                ))
            else:
                seen[key] = finding.get("id", "unknown")

        return conflicts

    def _detect_contradictory_severity(
        self,
        findings: list[dict[str, Any]],
        plan_nodes: list[dict[str, Any]] | None,
        context: dict[str, Any],
    ) -> list[Conflict]:
        """Detect findings for same issue with different severities."""
        conflicts = []
        by_key = {}

        for finding in findings:
            key = self._finding_key(finding)
            severity = finding.get("severity", "unknown")
            if key in by_key and by_key[key]["severity"] != severity:
                conflicts.append(Conflict(
                    conflict_type=ConflictType.CONTRADICTORY_SEVERITY,
                    severity=ConflictSeverity.ERROR,
                    message=f"Contradictory severity for {key}: {by_key[key]['severity']} vs {severity}",
                    finding_ids=[by_key[key]["id"], finding.get("id", "unknown")],
                    details={
                        "key": key,
                        "first_severity": by_key[key]["severity"],
                        "second_severity": severity,
                    },
                    suggested_resolution="Review and reconcile severity assessments",
                ))
            by_key[key] = {"id": finding.get("id"), "severity": severity}

        return conflicts

    def _detect_contradictory_classification(
        self,
        findings: list[dict[str, Any]],
        plan_nodes: list[dict[str, Any]] | None,
        context: dict[str, Any],
    ) -> list[Conflict]:
        """Detect findings for same issue with different classifications/categories."""
        conflicts = []
        by_key = {}

        for finding in findings:
            key = self._finding_key(finding)
            category = finding.get("category", finding.get("type", "unknown"))
            if key in by_key and by_key[key]["category"] != category:
                conflicts.append(Conflict(
                    conflict_type=ConflictType.CONTRADICTORY_CLASSIFICATION,
                    severity=ConflictSeverity.WARNING,
                    message=f"Contradictory classification for {key}: {by_key[key]['category']} vs {category}",
                    finding_ids=[by_key[key]["id"], finding.get("id", "unknown")],
                    details={
                        "key": key,
                        "first_category": by_key[key]["category"],
                        "second_category": category,
                    },
                    suggested_resolution="Standardize classification taxonomy",
                ))
            by_key[key] = {"id": finding.get("id"), "category": category}

        return conflicts

    def _detect_overlapping_scope(
        self,
        findings: list[dict[str, Any]],
        plan_nodes: list[dict[str, Any]] | None,
        context: dict[str, Any],
    ) -> list[Conflict]:
        """Detect findings with overlapping but not identical scope."""
        conflicts = []

        for i, f1 in enumerate(findings):
            for f2 in findings[i+1:]:
                if self._scopes_overlap(f1, f2):
                    conflicts.append(Conflict(
                        conflict_type=ConflictType.OVERLAPPING_SCOPE,
                        severity=ConflictSeverity.INFO,
                        message=f"Overlapping scope between findings",
                        finding_ids=[f1.get("id"), f2.get("id")],
                        details={
                            "first_scope": self._get_scope(f1),
                            "second_scope": self._get_scope(f2),
                        },
                        suggested_resolution="Consider merging related findings",
                    ))

        return conflicts

    def _detect_circular_dependency(
        self,
        findings: list[dict[str, Any]],
        plan_nodes: list[dict[str, Any]] | None,
        context: dict[str, Any],
    ) -> list[Conflict]:
        """Detect circular dependencies in plan nodes."""
        if not plan_nodes:
            return []

        conflicts = []
        node_map = {n["node_id"]: n for n in plan_nodes}
        edges = []

        for node in plan_nodes:
            for dep in node.get("depends_on", []):
                edges.append((dep, node["node_id"]))

        # Check for cycles using DFS
        visited = set()
        rec_stack = set()
        cycle_path = []

        def dfs(node_id: str) -> bool:
            visited.add(node_id)
            rec_stack.add(node_id)
            cycle_path.append(node_id)

            for dep in node_map.get(node_id, {}).get("depends_on", []):
                if dep not in visited:
                    if dfs(dep):
                        return True
                elif dep in rec_stack:
                    # Found cycle
                    cycle_start = cycle_path.index(dep)
                    cycle = cycle_path[cycle_start:] + [dep]
                    conflicts.append(Conflict(
                        conflict_type=ConflictType.CIRCULAR_DEPENDENCY,
                        severity=ConflictSeverity.CRITICAL,
                        message=f"Circular dependency detected: {' -> '.join(cycle)}",
                        node_ids=cycle,
                        details={"cycle": cycle},
                        suggested_resolution="Remove circular dependency in plan",
                    ))
                    return True

            rec_stack.remove(node_id)
            cycle_path.pop()
            return False

        for node_id in node_map:
            if node_id not in visited:
                dfs(node_id)

        return conflicts

    def _detect_resource_conflict(
        self,
        findings: list[dict[str, Any]],
        plan_nodes: list[dict[str, Any]] | None,
        context: dict[str, Any],
    ) -> list[Conflict]:
        """Detect resource conflicts (e.g., same file being modified by multiple nodes)."""
        if not plan_nodes:
            return []

        conflicts = []
        file_usage = {}

        for node in plan_nodes:
            # Check if node writes to files
            if node.get("node_type") == "skill" and node.get("skill_name") in ("repo.write", "repo.edit"):
                config = node.get("config", {})
                file_path = config.get("path")
                if file_path:
                    if file_path in file_usage:
                        conflicts.append(Conflict(
                            conflict_type=ConflictType.RESOURCE_CONFLICT,
                            severity=ConflictSeverity.ERROR,
                            message=f"Multiple nodes write to same file: {file_path}",
                            node_ids=[file_usage[file_path], node["node_id"]],
                            details={"file": file_path},
                            suggested_resolution="Sequential execution or merge changes",
                        ))
                    else:
                        file_usage[file_path] = node["node_id"]

        return conflicts

    def _detect_policy_violation(
        self,
        findings: list[dict[str, Any]],
        plan_nodes: list[dict[str, Any]] | None,
        context: dict[str, Any],
    ) -> list[Conflict]:
        """Detect policy violations in findings or plan."""
        conflicts = []
        policies = context.get("policies", {})

        # Example: max findings per severity
        max_per_severity = policies.get("max_findings_per_severity", {})
        if max_per_severity:
            severity_counts = {}
            for finding in findings:
                sev = finding.get("severity", "unknown")
                severity_counts[sev] = severity_counts.get(sev, 0) + 1

            for sev, max_count in max_per_severity.items():
                if severity_counts.get(sev, 0) > max_count:
                    conflicts.append(Conflict(
                        conflict_type=ConflictType.POLICY_VIOLATION,
                        severity=ConflictSeverity.WARNING,
                        message=f"Policy violation: {sev} findings ({severity_counts[sev]}) exceed limit ({max_count})",
                        details={"severity": sev, "count": severity_counts[sev], "limit": max_count},
                        suggested_resolution="Review findings or adjust policy",
                    ))

        return conflicts

    def _finding_key(self, finding: dict[str, Any]) -> str:
        """Generate a key for finding deduplication."""
        if "file" in finding and "line" in finding:
            return f"{finding.get('file')}:{finding.get('line')}:{finding.get('message', '')[:50]}"
        if "id" in finding:
            return str(finding["id"])
        if "finding_id" in finding:
            return str(finding["finding_id"])
        import hashlib
        content = str(sorted(finding.items()))[:200]
        return hashlib.md5(content.encode()).hexdigest()[:16]

    def _get_scope(self, finding: dict[str, Any]) -> dict[str, Any]:
        """Extract scope information from finding."""
        return {
            "file": finding.get("file"),
            "line": finding.get("line"),
            "function": finding.get("function"),
            "module": finding.get("module"),
        }

    def _scopes_overlap(self, f1: dict[str, Any], f2: dict[str, Any]) -> bool:
        """Check if two findings have overlapping scope."""
        scope1 = self._get_scope(f1)
        scope2 = self._get_scope(f2)

        # Same file and overlapping line ranges
        if scope1.get("file") and scope1["file"] == scope2.get("file"):
            l1 = scope1.get("line")
            l2 = scope2.get("line")
            if l1 and l2 and abs(l1 - l2) <= 5:  # Within 5 lines
                return True

        return False


# Global detector instance
conflict_detector = ConflictDetector()


async def detect_conflicts(
    findings: list[dict[str, Any]],
    plan_nodes: list[dict[str, Any]] | None = None,
    policies: dict[str, Any] | None = None,
) -> list[Conflict]:
    """Convenience function to detect all conflicts."""
    context = {"policies": policies or {}}
    return conflict_detector.detect_all(findings, plan_nodes, context)