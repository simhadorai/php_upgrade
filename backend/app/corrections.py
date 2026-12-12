from pathlib import Path
from .scanner import RawFinding


SAFE_RULES = {"curly_string_offset"}


def modernize_safe_syntax(text: str) -> str:
    import re
    return re.sub(r"(\$[A-Za-z_][A-Za-z0-9_]*)\s*\{([^{}]+)\}", r"\1[\2]", text)


def build_safe_corrections(source_root: Path, output_root: Path, findings: list[RawFinding] | list, overwrite: bool, human_review_findings: list[RawFinding] | list | None = None) -> dict:
    safe_root = output_root / "safe-corrections"
    review_file = output_root / "HUMAN_REVIEW.md"
    if (safe_root.exists() or review_file.exists()) and not overwrite:
        raise ValueError("Correction output already exists. Choose a new directory or enable overwrite.")
    safe_files = sorted({finding.file_path for finding in findings if finding.rule_id in SAFE_RULES})
    changed = []
    for relative in safe_files:
        source = (source_root / relative).resolve()
        if source_root not in source.parents or not source.is_file(): continue
        target = safe_root / relative
        target.parent.mkdir(parents=True, exist_ok=True)
        original = source.read_text(encoding="utf-8", errors="ignore")
        rewritten = modernize_safe_syntax(original)
        if rewritten != original:
            target.write_text(rewritten, encoding="utf-8")
            changed.append(relative)
    review = ["# Human review required", "", "Only high-confidence curly-brace string/array offset conversions were copied to `safe-corrections/`.", "Every finding below needs a developer review before changing behavior.", ""]
    human_findings = [finding for finding in (human_review_findings if human_review_findings is not None else findings) if finding.rule_id not in SAFE_RULES]
    if not human_findings:
        review.append("No remaining findings require manual review.")
    for finding in human_findings:
        review.extend([f"## [{finding.severity.upper()}] {finding.title}", f"- Location: `{finding.file_path}:{finding.line_number}`", f"- Why review is required: {finding.recommendation}", f"- Evidence: `{finding.evidence}`", ""])
    output_root.mkdir(parents=True, exist_ok=True)
    review_file.write_text("\n".join(review), encoding="utf-8")
    return {"safe_directory": str(safe_root), "human_review_file": str(review_file), "corrected_files": changed, "human_review_findings": len(human_findings)}
