"""Verification and Aggregation node execution logic."""

from __future__ import annotations

import json
from abc import ABC, abstractmethod
from dataclasses import dataclass
from datetime import datetime, timezone
from typing import Any

from regis.db.models import NodeStatus, PlanNode, TaskRun, TaskRunStatus
from regis.db.session import session_scope
from regis.runtime.adapter import AdapterRegistry, adapter_registry, ChatMessage
from regis.runtime.skills import skill_registry
from sqlalchemy import select


# ============================================================================
# Node Executors
# ============================================================================

class NodeExecutor(ABC):
    """Abstract node executor."""

    @abstractmethod
    async def execute(self, node: PlanNode, context: dict[str, Any]) -> dict[str, Any]:
        """Execute the node and return output."""
        ...


class TaskNodeExecutor(NodeExecutor):
    """Executes regular task nodes (skill or task definition)."""

    def __init__(self) -> None:
        pass

    async def execute(self, node: PlanNode, context: dict[str, Any]) -> dict[str, Any]:
        """Execute a task node."""
        # Merge node config with context
        params = {**context, **node.params}

        if node.skill_name:
            # Execute via skill registry
            executor = skill_registry.get(node.skill_name)
            if not executor:
                return {"error": f"Skill not found: {node.skill_name}"}

            # Validate params
            valid, error = await executor.validate_params(params)
            if not valid:
                return {"error": error}

            return await executor.execute(params, context)

        elif node.params.get("task_definition_name"):
            # Execute via Hermes (task definition)
            adapter = adapter_registry.get("hermes")
            if not adapter:
                return {"error": "Hermes adapter not registered"}

            # This would call Hermes to run the task
            # For now, return a placeholder
            return {"status": "executed", "node_id": node.node_id, "type": "task_definition"}

        else:
            return {"error": "Node has no skill_name or task_definition_name"}


class LLMNodeExecutor(NodeExecutor):
    """Executes LLM nodes via the adapter registry."""

    def __init__(self) -> None:
        pass

    async def execute(self, node: PlanNode, context: dict[str, Any]) -> dict[str, Any]:
        """Execute an LLM node by calling the adapter's chat_completion."""
        # Get adapter from registry (defaults to "hermes")
        adapter_name = node.params.get("adapter", "hermes")
        adapter = adapter_registry.get(adapter_name)
        if not adapter:
            return {"error": f"Adapter not found: {adapter_name}"}

        # Extract LLM parameters from node config
        model = node.params.get("model")
        messages = node.params.get("messages", [])
        temperature = node.params.get("temperature")
        top_p = node.params.get("top_p")
        max_tokens = node.params.get("max_tokens")
        tools = node.params.get("tools")
        tool_choice = node.params.get("tool_choice")
        stream = node.params.get("stream", False)

        if not model:
            return {"error": "LLM node requires 'model' parameter"}

        if not messages:
            return {"error": "LLM node requires 'messages' parameter"}

        # Convert messages from dicts to ChatMessage objects
        chat_messages = []
        for msg in messages:
            if isinstance(msg, dict):
                chat_messages.append(ChatMessage(
                    role=msg.get("role", "user"),
                    content=msg.get("content"),
                    tool_calls=msg.get("tool_calls"),
                    tool_call_id=msg.get("tool_call_id"),
                    name=msg.get("name"),
                ))
            else:
                # Assume it's already a ChatMessage
                chat_messages.append(msg)

        try:
            # Call adapter's chat_completion
            response = await adapter.chat_completion(
                model=model,
                messages=chat_messages,
                temperature=temperature,
                top_p=top_p,
                max_tokens=max_tokens,
                tools=tools,
                tool_choice=tool_choice,
                stream=stream,
            )

            # Convert response to dict
            result = {
                "content": response.content,
                "model": response.model,
                "finish_reason": response.finish_reason,
            }
            if response.usage:
                # Convert usage to dict (handles both dict and objects with model_dump)
                if hasattr(response.usage, "model_dump"):
                    result["usage"] = response.usage.model_dump()
                else:
                    result["usage"] = response.usage
            if response.tool_calls:
                result["tool_calls"] = response.tool_calls

            return result

        except Exception as e:
            return {"error": f"LLM execution failed: {e}"}


class VerificationNodeExecutor(NodeExecutor):
    """Executes verification nodes - validates findings/results against criteria."""

    def __init__(self) -> None:
        pass

    async def execute(self, node: PlanNode, context: dict[str, Any]) -> dict[str, Any]:
        """Execute verification logic."""
        config = node.params
        min_confidence = config.get("min_confidence", 0.7)
        require_evidence = config.get("require_evidence", False)
        require_citations = config.get("require_citations", False)

        # Get inputs from dependency nodes
        dependency_outputs = self._collect_dependency_outputs(node, context)

        if not dependency_outputs:
            return {
                "verified": False,
                "reason": "No dependency outputs to verify",
                "results": [],
            }

        verified_results = []
        all_verified = True

        for dep_id, output in dependency_outputs.items():
            # Extract findings/results from output
            findings = self._extract_findings(output)

            for finding in findings:
                verified = True
                reasons = []

                # Check confidence
                confidence = finding.get("confidence", 1.0)
                if confidence < min_confidence:
                    verified = False
                    reasons.append(f"Confidence {confidence} below threshold {min_confidence}")

                # Check evidence
                if require_evidence and not finding.get("evidence"):
                    verified = False
                    reasons.append("Missing required evidence")

                # Check citations
                if require_citations and not finding.get("citations"):
                    verified = False
                    reasons.append("Missing required citations")

                verified_results.append({
                    "finding_id": finding.get("id"),
                    "verified": verified,
                    "reasons": reasons,
                    "confidence": confidence,
                })

                if not verified:
                    all_verified = False

        return {
            "verified": all_verified,
            "results": verified_results,
            "summary": {
                "total": len(verified_results),
                "verified": sum(1 for r in verified_results if r["verified"]),
                "rejected": sum(1 for r in verified_results if not r["verified"]),
            },
        }

    def _collect_dependency_outputs(self, node: PlanNode, context: dict[str, Any]) -> dict[str, Any]:
        """Collect outputs from dependency nodes."""
        outputs = {}
        for dep_id in node.depends_on:
            if dep_id in context:
                outputs[dep_id] = context[dep_id]
        return outputs

    def _extract_findings(self, output: Any) -> list[dict[str, Any]]:
        """Extract findings from various output formats."""
        findings = []

        if isinstance(output, dict):
            # Direct finding object
            if "finding_id" in output or "id" in output:
                findings.append(output)
            # Results array
            elif "results" in output and isinstance(output["results"], list):
                for item in output["results"]:
                    if isinstance(item, dict):
                        findings.append(item)
            # Issues array (from static analysis)
            elif "issues" in output and isinstance(output["issues"], list):
                for issue in output["issues"]:
                    if isinstance(issue, dict):
                        findings.append({
                            "id": issue.get("code", "unknown"),
                            "message": issue.get("message", ""),
                            "severity": issue.get("severity", "medium"),
                            "file": issue.get("file", ""),
                            "line": issue.get("line", 0),
                            "confidence": 0.9,
                        })
            # Matches array (from search)
            elif "matches" in output and isinstance(output["matches"], list):
                for match in output["matches"]:
                    if isinstance(match, dict):
                        findings.append({
                            "id": f"match_{match.get('file', '')}_{match.get('line', 0)}",
                            "content": match.get("content", ""),
                            "file": match.get("file", ""),
                            "line": match.get("line", 0),
                            "confidence": 0.8,
                        })

        return findings


class AggregationNodeExecutor(NodeExecutor):
    """Executes aggregation nodes - merges results from multiple sources."""

    async def execute(self, node: PlanNode, context: dict[str, Any]) -> dict[str, Any]:
        """Execute aggregation logic."""
        config = node.params
        merge_strategy = config.get("merge_strategy", "union")  # union, intersect, combine, dedupe
        deduplicate = config.get("deduplicate", True)
        max_results = config.get("max_results", 100)

        # Collect all dependency outputs
        all_findings = []
        sources = {}

        for dep_id in node.depends_on:
            if dep_id in context:
                output = context[dep_id]
                findings = self._extract_findings(output)
                for finding in findings:
                    finding["_source"] = dep_id
                all_findings.extend(findings)
                sources[dep_id] = len(findings)

        if not all_findings:
            return {"results": [], "sources": sources, "total": 0}

        # Apply merge strategy
        if merge_strategy == "union":
            merged = self._merge_union(all_findings, deduplicate)
        elif merge_strategy == "intersect":
            merged = self._merge_intersect(all_findings)
        elif merge_strategy == "combine":
            merged = self._merge_combine(all_findings)
        elif merge_strategy == "dedupe":
            merged = self._merge_dedupe(all_findings)
        else:
            merged = all_findings

        # Limit results
        if len(merged) > max_results:
            merged = merged[:max_results]

        return {
            "results": merged,
            "sources": sources,
            "total": len(merged),
            "strategy": merge_strategy,
        }

    def _extract_findings(self, output: Any) -> list[dict[str, Any]]:
        """Extract findings from output (same as verification)."""
        findings = []

        if isinstance(output, dict):
            if "results" in output and isinstance(output["results"], list):
                findings.extend(output["results"])
            elif "issues" in output and isinstance(output["issues"], list):
                for issue in output["issues"]:
                    if isinstance(issue, dict):
                        findings.append({
                            "id": issue.get("code", "unknown"),
                            "message": issue.get("message", ""),
                            "severity": issue.get("severity", "medium"),
                            "file": issue.get("file", ""),
                            "line": issue.get("line", 0),
                        })
            elif "matches" in output and isinstance(output["matches"], list):
                for match in output["matches"]:
                    if isinstance(match, dict):
                        findings.append({
                            "content": match.get("content", ""),
                            "file": match.get("file", ""),
                            "line": match.get("line", 0),
                        })
            elif "finding_id" in output or "id" in output:
                findings.append(output)

        return findings

    def _merge_union(self, findings: list[dict], deduplicate: bool) -> list[dict]:
        """Union merge - all findings, optionally deduplicated."""
        if not deduplicate:
            return findings

        seen = set()
        unique = []
        for f in findings:
            key = self._dedupe_key(f)
            if key not in seen:
                seen.add(key)
                unique.append(f)
        return unique

    def _merge_intersect(self, findings: list[dict]) -> list[dict]:
        """Intersection - only findings present in all sources."""
        if not findings:
            return []

        # Group by source
        by_source = {}
        for f in findings:
            src = f.get("_source", "unknown")
            if src not in by_source:
                by_source[src] = []
            by_source[src].append(f)

        if len(by_source) < 2:
            return findings

        # Find common findings (by dedupe key)
        source_keys = [set(self._dedupe_key(f) for f in fs) for fs in by_source.values()]
        common_keys = set.intersection(*source_keys)

        result = []
        for f in findings:
            if self._dedupe_key(f) in common_keys:
                result.append(f)
        return result

    def _merge_combine(self, findings: list[dict]) -> list[dict]:
        """Combine - merge findings with same key, combining fields."""
        combined = {}
        for f in findings:
            key = self._dedupe_key(f)
            if key not in combined:
                combined[key] = f.copy()
                combined[key]["_sources"] = [f.get("_source")]
            else:
                # Merge fields
                existing = combined[key]
                src = f.get("_source")
                if src and src not in existing["_sources"]:
                    existing["_sources"].append(src)
                # Merge evidence, citations, etc.
                for field in ["evidence", "citations", "tags"]:
                    if field in f and f[field]:
                        if field not in existing:
                            existing[field] = []
                        if isinstance(f[field], list):
                            existing[field].extend(f[field])
                        else:
                            existing[field].append(f[field])
        return list(combined.values())

    def _merge_dedupe(self, findings: list[dict]) -> list[dict]:
        """Deduplicate only - keep first occurrence."""
        seen = set()
        unique = []
        for f in findings:
            key = self._dedupe_key(f)
            if key not in seen:
                seen.add(key)
                unique.append(f)
        return unique

    def _dedupe_key(self, finding: dict) -> str:
        """Generate deduplication key for a finding."""
        # Use file+line+message for code findings
        if "file" in finding and "line" in finding:
            return f"{finding.get('file')}:{finding.get('line')}:{finding.get('message', '')[:50]}"
        # Use id if present
        if "id" in finding:
            return str(finding["id"])
        if "finding_id" in finding:
            return str(finding["finding_id"])
        # Fallback to content hash
        import hashlib
        content = json.dumps(finding, sort_keys=True)[:200]
        return hashlib.md5(content.encode()).hexdigest()[:16]


# ============================================================================
# Node Executor Registry
# ============================================================================

_node_executors: dict[str, NodeExecutor] = {
    "skill": TaskNodeExecutor(),
    "llm": LLMNodeExecutor(),
    "verification": VerificationNodeExecutor(),
    "aggregation": AggregationNodeExecutor(),
}


def get_node_executor(node_type: str) -> NodeExecutor | None:
    """Get executor for node type."""
    return _node_executors.get(node_type)


async def execute_plan_node(
    node: PlanNode,
    context: dict[str, Any],
) -> dict[str, Any]:
    """Execute a single plan node."""
    executor = get_node_executor(node.node_type)
    if not executor:
        return {"error": f"No executor for node type: {node.node_type}"}

    try:
        return await executor.execute(node, context)
    except Exception as e:
        return {"error": f"Execution failed: {e}"}


async def execute_plan_dag(
    task_run_id: str,
    initial_context: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Execute entire plan DAG in topological order."""
    from regis.runtime.planner import get_executable_nodes, mark_node_status

    context = initial_context or {}
    results = {}

    while True:
        executable = await get_executable_nodes(task_run_id)
        if not executable:
            break

        # Execute all ready nodes (can be parallelized later)
        for node in executable:
            await mark_node_status(task_run_id, node.node_id, NodeStatus.RUNNING)
            output = await execute_plan_node(node, context)
            await mark_node_status(
                task_run_id,
                node.node_id,
                NodeStatus.COMPLETED if "error" not in output else NodeStatus.FAILED,
                output=output,
                error=output.get("error"),
            )
            results[node.node_id] = output
            context[node.node_id] = output

    return results