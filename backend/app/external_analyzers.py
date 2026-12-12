"""Optional AST/static-analysis integrations for PHP projects."""
import json
import os
import subprocess
from pathlib import Path
from .scanner import RawFinding


def _relative(root: Path, value: str) -> str:
    try:
        return str(Path(value).resolve().relative_to(root.resolve())).replace("\\", "/")
    except ValueError:
        return value.replace("\\", "/")


def _run(command: list[str], root: Path, timeout: int) -> subprocess.CompletedProcess[str] | None:
    try:
        return subprocess.run(command, cwd=root, capture_output=True, text=True, timeout=timeout)
    except (OSError, subprocess.TimeoutExpired):
        return None


def find_analyzer_binary(name: str, source_root: Path) -> Path | None:
    """Resolve a tool-bundled analyzer before looking in submitted source."""
    override = os.getenv(f"{name.upper()}_BIN")
    tool_vendor = Path(os.getenv("ANALYZER_VENDOR_DIR", "/workspace/vendor"))
    candidates = [
        Path(override) if override else None,
        tool_vendor / "bin" / name,
        source_root / "vendor" / "bin" / name,
    ]
    return next((candidate for candidate in candidates if candidate and candidate.is_file()), None)


def find_phpcompatibility_standard() -> str:
    """Use the bundled standard directly; PHPCS need not register it globally."""
    configured = os.getenv("PHPCS_STANDARD")
    if configured:
        return configured
    tool_vendor = Path(os.getenv("ANALYZER_VENDOR_DIR", "/workspace/vendor"))
    bundled = tool_vendor / "phpcompatibility" / "php-compatibility" / "PHPCompatibility"
    return str(bundled) if bundled.is_dir() else "PHPCompatibility"


def phpstan_findings(root: Path) -> list[RawFinding]:
    binary = find_analyzer_binary("phpstan", root)
    if binary is None:
        return []
    timeout = int(os.getenv("PHPSTAN_TIMEOUT_SECONDS", "90"))
    result = _run(["php", str(binary), "analyse", str(root), "--error-format=json", "--no-progress"], root, timeout)
    if result is None or not result.stdout.strip():
        return []
    try:
        report = json.loads(result.stdout)
    except json.JSONDecodeError:
        return []
    findings = []
    for file_path, payload in report.get("files", {}).items():
        for message in payload.get("messages", []):
            detail = message.get("message", "PHPStan reported an issue.")
            findings.append(RawFinding(
                "phpstan", "phpstan_" + message.get("identifier", "diagnostic").replace(".", "_"),
                "high" if "error" in detail.lower() else "medium", "high",
                "PHPStan compatibility diagnostic", detail,
                "Review the PHPStan diagnostic in this code context. Example next step: add or correct the declared type, null handling, or callable contract, then run the related regression test.",
                _relative(root, file_path), int(message.get("line", 1)), detail[:500]
            ))
    return findings


def phpcs_compatibility_findings(root: Path) -> list[RawFinding]:
    binary = find_analyzer_binary("phpcs", root)
    if binary is None:
        return []
    timeout = int(os.getenv("PHPCS_TIMEOUT_SECONDS", "90"))
    result = _run([
        "php", str(binary), f"--standard={find_phpcompatibility_standard()}",
        "--runtime-set", "testVersion", "8.4-", "--ignore=*/vendor/*,*/node_modules/*,*/.git/*",
        "--report=json", str(root),
    ], root, timeout)
    if result is None or not result.stdout.strip():
        return []
    try:
        report = json.loads(result.stdout)
    except json.JSONDecodeError:
        return []
    findings = []
    for file_path, payload in report.get("files", {}).items():
        for message in payload.get("messages", []):
            detail = message.get("message", "PHPCompatibility reported an issue.")
            findings.append(RawFinding(
                "phpcompatibility", "phpcompat_" + message.get("source", "diagnostic").replace(".", "_"),
                "high" if message.get("type") == "ERROR" else "medium", "high",
                "PHP 8 compatibility diagnostic", detail,
                "Review the version-specific PHPCompatibility diagnostic. Example next step: replace the removed API or syntax with the documented PHP 8 equivalent, then run a characterization test for the affected behavior.",
                _relative(root, file_path), int(message.get("line", 1)), detail[:500]
            ))
    return findings


def run_optional_analyzers(root_path: str) -> list[RawFinding]:
    root = Path(root_path)
    return phpstan_findings(root) + phpcs_compatibility_findings(root)
