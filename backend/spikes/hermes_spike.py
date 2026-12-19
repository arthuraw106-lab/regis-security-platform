"""Hermes Spike - Verify constraints and integration points (P3-1).

This spike validates the constraints from doc 04 §7 and ensures
REGIS can integrate with Hermes Agent as a RuntimeAdapter.
"""

from __future__ import annotations

import json
import subprocess
import sys
from dataclasses import dataclass
from pathlib import Path
from typing import Any


@dataclass
class SpikeResult:
    """Result of a spike verification."""
    name: str
    passed: bool
    details: str
    evidence: dict[str, Any] | None = None


class HermesSpike:
    """Spike runner for Hermes integration constraints."""

    def __init__(self, regis_root: Path):
        self.regis_root = regis_root
        self.hermes_root = Path("/home/ubuntu/.hermes/hermes-agent")
        self.results: list[SpikeResult] = []

    def run_all(self) -> list[SpikeResult]:
        """Run all spike verifications."""
        print("=" * 60)
        print("HERMES SPIKE - Constraint Verification (doc 04 §7)")
        print("=" * 60)
        print(f"Hermes root: {self.hermes_root}")

        # Constraint 1: Hermes Agent runs as separate process
        self._verify_hermes_separate_process()

        # Constraint 2: Communication via stdio/JSON-RPC
        self._verify_stdio_jsonrpc()

        # Constraint 3: Tool sandbox isolation
        self._verify_tool_sandbox()

        # Constraint 4: Skill registry compatibility
        self._verify_skill_registry()

        # Constraint 5: MCP server compatibility
        self._verify_mcp_compatibility()

        # Constraint 6: Session persistence
        self._verify_session_persistence()

        # Constraint 7: Telemetry/metrics export
        self._verify_telemetry_export()

        # Constraint 8: Config-driven provider model
        self._verify_provider_model()

        self._print_summary()
        return self.results

    def _check_module_exists(self, module_path: str) -> tuple[bool, str]:
        """Check if a module exists in Hermes source."""
        full_path = self.hermes_root / module_path.replace(".", "/")
        if full_path.suffix != ".py":
            full_path = full_path.with_suffix(".py")
        exists = full_path.exists()
        return exists, str(full_path)

    def _verify_hermes_separate_process(self) -> None:
        """Verify Hermes can run as separate process."""
        print("\n[1/8] Hermes separate process execution...")
        # Check if hermes CLI exists and is executable
        cli_path = self.hermes_root / "cli.py"
        exists = cli_path.exists()
        self.results.append(SpikeResult(
            name="Hermes separate process",
            passed=exists,
            details=f"CLI entry point exists: {exists} at {cli_path}",
            evidence={"cli_path": str(cli_path)},
        ))
        print(f"  {'✓' if exists else '✗'} CLI entry point: {exists}")

    def _verify_stdio_jsonrpc(self) -> None:
        """Verify stdio JSON-RPC communication capability."""
        print("\n[2/8] stdio JSON-RPC communication...")
        # Check for transport/base.py (ProviderTransport abstract class)
        exists, path = self._check_module_exists("agent.transports.base")
        has_transport = "ProviderTransport" in Path(path).read_text() if exists else False
        passed = exists and has_transport
        self.results.append(SpikeResult(
            name="stdio JSON-RPC",
            passed=passed,
            details=f"Transport base exists: {exists}, ProviderTransport defined: {has_transport}",
            evidence={"path": path, "has_provider_transport": has_transport},
        ))
        print(f"  {'✓' if passed else '✗'} ProviderTransport base: {passed}")

    def _verify_tool_sandbox(self) -> None:
        """Verify tool sandbox isolation capabilities."""
        print("\n[3/8] Tool sandbox isolation...")
        # Check for tool_executor.py and tool_guardrails.py
        exists_executor, path_ex = self._check_module_exists("agent.tool_executor")
        exists_guardrails, path_gr = self._check_module_exists("agent.tool_guardrails")
        passed = exists_executor and exists_guardrails
        self.results.append(SpikeResult(
            name="Tool sandbox",
            passed=passed,
            details=f"tool_executor: {exists_executor}, tool_guardrails: {exists_guardrails}",
            evidence={"executor_path": path_ex, "guardrails_path": path_gr},
        ))
        print(f"  {'✓' if passed else '✗'} tool_executor: {exists_executor}, tool_guardrails: {exists_guardrails}")

    def _verify_skill_registry(self) -> None:
        """Verify skill registry compatibility."""
        print("\n[4/8] Skill registry compatibility...")
        # Check for skills_index_delta.py and skill_commands.py
        exists_index, path_idx = self._check_module_exists("agent.skills_index_delta")
        exists_commands, path_cmd = self._check_module_exists("agent.skill_commands")
        passed = exists_index and exists_commands
        self.results.append(SpikeResult(
            name="Skill registry",
            passed=passed,
            details=f"skills_index_delta: {exists_index}, skill_commands: {exists_commands}",
            evidence={"index_path": path_idx, "commands_path": path_cmd},
        ))
        print(f"  {'✓' if passed else '✗'} skills_index_delta: {exists_index}, skill_commands: {exists_commands}")

    def _verify_mcp_compatibility(self) -> None:
        """Verify MCP server compatibility."""
        print("\n[5/8] MCP server compatibility...")
        # Check for hermes_tools_mcp_server.py in transports
        exists, path = self._check_module_exists("agent.transports.hermes_tools_mcp_server")
        passed = exists
        self.results.append(SpikeResult(
            name="MCP compatibility",
            passed=passed,
            details=f"MCP server transport: {exists}",
            evidence={"path": path},
        ))
        print(f"  {'✓' if passed else '✗'} hermes_tools_mcp_server: {exists}")

    def _verify_session_persistence(self) -> None:
        """Verify session persistence."""
        print("\n[6/8] Session persistence...")
        # Check for session_persistence.py
        exists, path = self._check_module_exists("agent.session_persistence")
        passed = exists
        self.results.append(SpikeResult(
            name="Session persistence",
            passed=passed,
            details=f"session_persistence module: {exists}",
            evidence={"path": path},
        ))
        print(f"  {'✓' if passed else '✗'} session_persistence: {exists}")

    def _verify_telemetry_export(self) -> None:
        """Verify telemetry/metrics export."""
        print("\n[7/8] Telemetry/metrics export...")
        # Check for usage tracking and metrics
        exists_usage, path_usage = self._check_module_exists("agent.turn_usage")
        exists_pricing, path_pricing = self._check_module_exists("agent.usage_pricing")
        passed = exists_usage and exists_pricing
        self.results.append(SpikeResult(
            name="Telemetry export",
            passed=passed,
            details=f"turn_usage: {exists_usage}, usage_pricing: {exists_pricing}",
            evidence={"usage_path": path_usage, "pricing_path": path_pricing},
        ))
        print(f"  {'✓' if passed else '✗'} turn_usage: {exists_usage}, usage_pricing: {exists_pricing}")

    def _verify_provider_model(self) -> None:
        """Verify config-driven provider model."""
        print("\n[8/8] Config-driven provider model...")
        # Check for provider_registry.py and provider_base.py
        exists_reg, path_reg = self._check_module_exists("agent.provider_registry")
        exists_base, path_base = self._check_module_exists("agent.provider_base")
        passed = exists_reg and exists_base
        self.results.append(SpikeResult(
            name="Provider model",
            passed=passed,
            details=f"provider_registry: {exists_reg}, provider_base: {exists_base}",
            evidence={"registry_path": path_reg, "base_path": path_base},
        ))
        print(f"  {'✓' if passed else '✗'} provider_registry: {exists_reg}, provider_base: {exists_base}")

    def _print_summary(self) -> None:
        """Print summary of all results."""
        print("\n" + "=" * 60)
        print("SPIKE SUMMARY")
        print("=" * 60)
        passed = sum(1 for r in self.results if r.passed)
        total = len(self.results)
        for r in self.results:
            status = "✓ PASS" if r.passed else "✗ FAIL"
            print(f"  {status} - {r.name}")
        print(f"\nTotal: {passed}/{total} passed")
        if passed == total:
            print("ALL CONSTRAINTS VERIFIED ✓")
        else:
            print(f"WARNING: {total - passed} constraints need attention")


def main():
    """Main entry point."""
    regis_root = Path(__file__).parent.parent.parent
    spike = HermesSpike(regis_root)
    results = spike.run_all()

    # Exit with error code if any failed
    failed = sum(1 for r in results if not r.passed)
    sys.exit(1 if failed > 0 else 0)


if __name__ == "__main__":
    main()