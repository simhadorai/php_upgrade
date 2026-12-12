from datetime import datetime, timezone
from pathlib import Path
import re
import difflib
import subprocess
import tempfile
from urllib.parse import quote
from fastapi import Depends, FastAPI, HTTPException, status
from fastapi.responses import Response, StreamingResponse
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy import delete, select
from sqlalchemy.orm import Session
from .config import settings
from .database import Base, SessionLocal, engine, get_db
from .models import AuditLog, BitbucketCredential, Finding, FindingReview, Project, RefactorProposal, Scan, Workflow
from .scanner import scan_directory
from .external_analyzers import run_optional_analyzers
from .xlsx_export import build_tracking_workbook
from .schemas import FindingReviewRequest, ProjectCreate, ProjectOut, RewriteRequest, SafeCorrectionsRequest, ScanDetail, ScanOut
from .audit import record_audit
from .corrections import build_safe_corrections
from .security import decrypt_secret, encrypt_secret

app = FastAPI(title="PHP Modernization Analyzer", version="0.1.0")
app.add_middleware(CORSMiddleware, allow_origins=settings.allowed_origins, allow_credentials=True, allow_methods=["*"], allow_headers=["*"])

def source_path_for_container(source: str) -> str:
    """Map the configured Windows source root into the read-only API container mount."""
    match = re.match(r"^D:[\\/]+Code[\\/]?(.*)$", source, re.IGNORECASE)
    if not match: return source
    relative_path = match.group(1).replace("\\", "/")
    return f"/host-code/{relative_path}"

def output_path_for_container(output: str) -> Path:
    match = re.match(r"^D:[\\/]+Code[\\/]?(.*)$", output, re.IGNORECASE)
    if not match: raise ValueError("Output directory must be under D:\\Code.")
    return Path("/upgrade-output") / match.group(1).replace("\\", "/")

def safe_file(root: Path, relative: str) -> Path:
    candidate = (root / relative).resolve()
    if root not in candidate.parents or not candidate.is_file(): raise ValueError(f"Invalid selected file: {relative}")
    return candidate

def modernize_text(text: str) -> str:
    # Safe PHP 8 syntax conversion only. Other findings need human review.
    return re.sub(r"(\$[A-Za-z_][A-Za-z0-9_]*)\s*\{([^{}]+)\}", r"\1[\2]", text)

@app.on_event("startup")
def initialize_database(): Base.metadata.create_all(bind=engine)

@app.get("/health")
def health(): return {"status": "ok"}

@app.get("/api/projects", response_model=list[ProjectOut])
def list_projects(db: Session = Depends(get_db)): return db.scalars(select(Project).order_by(Project.created_at.desc())).all()

@app.post("/api/projects", response_model=ProjectOut, status_code=status.HTTP_201_CREATED)
def create_project(payload: ProjectCreate, db: Session = Depends(get_db)):
    values = payload.model_dump(exclude={"bitbucket_token"})
    project = Project(**values); db.add(project); db.flush()
    if payload.bitbucket_token:
        db.add(BitbucketCredential(project_id=project.id, encrypted_token=encrypt_secret(payload.bitbucket_token)))
    record_audit(db, "project.created", "project", project.id, project_id=project.id, details={"source_type": project.source_type, "credential_saved": bool(payload.bitbucket_token)})
    db.commit(); db.refresh(project); return project

def remove_projects(db: Session, project_ids: list[int]) -> None:
    """Remove projects and every persisted result produced for them."""
    scan_ids = list(db.scalars(select(Scan.id).where(Scan.project_id.in_(project_ids))))
    if scan_ids:
        db.execute(delete(Finding).where(Finding.scan_id.in_(scan_ids)))
        db.execute(delete(Workflow).where(Workflow.scan_id.in_(scan_ids)))
        db.execute(delete(RefactorProposal).where(RefactorProposal.scan_id.in_(scan_ids)))
        db.execute(delete(Scan).where(Scan.id.in_(scan_ids)))
    db.execute(delete(Project).where(Project.id.in_(project_ids)))
    db.commit()

@app.delete("/api/projects/{project_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_project(project_id: int, db: Session = Depends(get_db)):
    if not db.get(Project, project_id): raise HTTPException(404, "Project not found")
    record_audit(db, "project.deleted", "project", project_id, project_id=project_id)
    remove_projects(db, [project_id])

@app.delete("/api/projects", status_code=status.HTTP_204_NO_CONTENT)
def delete_all_projects(db: Session = Depends(get_db)):
    project_ids = list(db.scalars(select(Project.id)))
    if project_ids:
        record_audit(db, "project.deleted_all", "project", "all", details={"count": len(project_ids)})
        db.commit()
        remove_projects(db, project_ids)

def execute_scan(scan_id: int) -> None:
    db = SessionLocal()
    temp_dir = None
    total_files = 0
    try:
        scan = db.get(Scan, scan_id)
        if not scan: return
        project = db.get(Project, scan.project_id)
        if not project: raise ValueError("Project not found")
        scan.status = "running"; scan.summary = {"total_files": 0, "processed_files": 0}; db.commit()
        source = source_path_for_container(project.source_location)
        if project.source_type == "bitbucket":
            temp_dir = tempfile.TemporaryDirectory(prefix="php-modernizer-")
            credential = db.scalar(select(BitbucketCredential).where(BitbucketCredential.project_id == project.id))
            if credential and source.startswith("https://"):
                token = decrypt_secret(credential.encrypted_token)
                source = source.replace("https://", f"https://x-token-auth:{quote(token, safe='')}@", 1)
            result = subprocess.run(["git", "clone", "--depth", "1", source, temp_dir.name], capture_output=True, text=True, timeout=120)
            if result.returncode != 0: raise ValueError("Bitbucket clone failed. Use an accessible checkout or provide runtime authentication.")
            source = temp_dir.name
        def report_progress(total_files: int, processed_files: int) -> None:
            nonlocal_total_files[0] = total_files
            scan.summary = {"total_files": total_files, "processed_files": processed_files}
            db.commit()
        nonlocal_total_files = [0]
        findings, workflows, proposals = scan_directory(source, report_progress)
        scan.summary = {
            "total_files": nonlocal_total_files[0], "processed_files": nonlocal_total_files[0],
            "phase": "Running PHPStan and PHPCompatibility checks (each is limited to 90 seconds)",
        }
        db.commit()
        findings.extend(run_optional_analyzers(source))
        for finding in findings: db.add(Finding(scan_id=scan.id, **finding.__dict__))
        for workflow in workflows: db.add(Workflow(scan_id=scan.id, **workflow))
        for proposal in proposals: db.add(RefactorProposal(scan_id=scan.id, **proposal))
        scan.status = "completed"; scan.summary = {"total_files": nonlocal_total_files[0], "processed_files": nonlocal_total_files[0], "total_findings": len(findings), "critical": sum(f.severity == "critical" for f in findings), "high": sum(f.severity == "high" for f in findings), "workflows": len(workflows), "proposals": len(proposals)}
        record_audit(db, "scan.completed", "scan", scan.id, project_id=project.id, details={"findings": len(findings), "files": nonlocal_total_files[0]}, actor="worker")
    except (ValueError, subprocess.TimeoutExpired) as exc:
        scan.status = "failed"; scan.summary = {"error": str(exc)}
        record_audit(db, "scan.failed", "scan", scan_id, details={"reason": str(exc)}, actor="worker")
    finally:
        if temp_dir: temp_dir.cleanup()
        scan = db.get(Scan, scan_id)
        if scan:
            scan.completed_at = datetime.now(timezone.utc); db.commit()
        db.close()

@app.post("/api/projects/{project_id}/scans", response_model=ScanOut, status_code=status.HTTP_201_CREATED)
def run_scan(project_id: int, db: Session = Depends(get_db)):
    project = db.get(Project, project_id)
    if not project: raise HTTPException(404, "Project not found")
    scan = Scan(project_id=project.id, status="queued", summary={}); db.add(scan); db.flush()
    record_audit(db, "scan.queued", "scan", scan.id, project_id=project.id, details={"source_type": project.source_type})
    db.commit(); db.refresh(scan)
    return scan

@app.get("/api/scans/{scan_id}", response_model=ScanDetail)
def scan_detail(scan_id: int, db: Session = Depends(get_db)):
    scan = db.get(Scan, scan_id)
    if not scan: raise HTTPException(404, "Scan not found")
    result = ScanDetail.model_validate(scan)
    # The UI polls this endpoint during a scan. Avoid repeatedly serializing a
    # large report while the worker is still collecting analyzer results.
    if scan.status != "completed":
        result.findings = []
        result.workflows = []
        result.proposals = []
        return result
    result.findings = db.scalars(select(Finding).where(Finding.scan_id == scan_id).order_by(Finding.severity, Finding.file_path, Finding.line_number)).all()
    result.workflows = db.scalars(select(Workflow).where(Workflow.scan_id == scan_id)).all()
    result.proposals = db.scalars(select(RefactorProposal).where(RefactorProposal.scan_id == scan_id)).all()
    return result

@app.get("/api/scans/{scan_id}/reviews")
def list_reviews(scan_id: int, db: Session = Depends(get_db)):
    if not db.get(Scan, scan_id): raise HTTPException(404, "Scan not found")
    return db.scalars(select(FindingReview).join(Finding).where(Finding.scan_id == scan_id)).all()

@app.post("/api/findings/{finding_id}/review")
def save_review(finding_id: int, request: FindingReviewRequest, db: Session = Depends(get_db)):
    finding = db.get(Finding, finding_id)
    if not finding: raise HTTPException(404, "Finding not found")
    review = db.scalar(select(FindingReview).where(FindingReview.finding_id == finding_id))
    if review is None:
        review = FindingReview(finding_id=finding_id, decision=request.decision, note=request.note)
        db.add(review)
    else:
        review.decision = request.decision; review.note = request.note
    record_audit(db, "finding.reviewed", "finding", finding_id, details={"decision": request.decision, "rule": finding.rule_id})
    db.commit(); db.refresh(review)
    return review

def scan_and_project(scan_id: int, db: Session) -> tuple[Scan, Project]:
    scan = db.get(Scan, scan_id)
    if not scan: raise HTTPException(404, "Scan not found")
    project = db.get(Project, scan.project_id)
    if not project: raise HTTPException(404, "Project not found")
    return scan, project

@app.get("/api/scans/{scan_id}/export.pdf")
def export_pdf(scan_id: int, db: Session = Depends(get_db)):
    from io import BytesIO
    from reportlab.lib.pagesizes import A4
    from reportlab.lib.styles import getSampleStyleSheet
    from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer
    scan, project = scan_and_project(scan_id, db)
    findings = db.scalars(select(Finding).where(Finding.scan_id == scan_id).order_by(Finding.severity, Finding.file_path, Finding.line_number)).all()
    buffer = BytesIO(); styles = getSampleStyleSheet(); story = [Paragraph("PHP Modernization Analysis", styles["Title"]), Paragraph(project.name, styles["Heading2"]), Paragraph(f"Source: {project.source_location}", styles["Normal"]), Spacer(1, 12)]
    summary = scan.summary or {}
    story.append(Paragraph(f"Files scanned: {summary.get('processed_files', 0)} / {summary.get('total_files', 0)}. Findings: {summary.get('total_findings', len(findings))}.", styles["Normal"]))
    story.append(Spacer(1, 12)); story.append(Paragraph("Findings", styles["Heading2"]))
    for finding in findings:
        story.append(Paragraph(f"[{finding.severity.upper()}] {finding.title} - {finding.file_path}:{finding.line_number}", styles["Heading3"]))
        story.append(Paragraph(finding.detail, styles["Normal"])); story.append(Paragraph(f"Recommendation: {finding.recommendation}", styles["Normal"])); story.append(Spacer(1, 6))
    SimpleDocTemplate(buffer, pagesize=A4, title="PHP Modernization Analysis").build(story)
    record_audit(db, "scan.exported_pdf", "scan", scan_id, project_id=project.id); db.commit()
    return Response(buffer.getvalue(), media_type="application/pdf", headers={"Content-Disposition": f'attachment; filename="php-modernization-scan-{scan_id}.pdf"'})

@app.get("/api/scans/{scan_id}/export.xlsx")
def export_xlsx(scan_id: int, db: Session = Depends(get_db)):
    scan, project = scan_and_project(scan_id, db)
    findings = db.scalars(select(Finding).where(Finding.scan_id == scan_id).order_by(Finding.severity, Finding.file_path, Finding.line_number)).all()
    workflows = db.scalars(select(Workflow).where(Workflow.scan_id == scan_id)).all()
    proposals = db.scalars(select(RefactorProposal).where(RefactorProposal.scan_id == scan_id)).all()
    workbook = build_tracking_workbook(project, scan, findings, workflows, proposals)
    record_audit(db, "scan.exported_xlsx", "scan", scan_id, project_id=project.id); db.commit()
    return StreamingResponse(workbook, media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet", headers={"Content-Disposition": f'attachment; filename="php-modernization-tracker-{scan_id}.xlsx"'})

def rewrite_plan(scan_id: int, request: RewriteRequest, db: Session):
    _, project = scan_and_project(scan_id, db)
    source_root = Path(source_path_for_container(project.source_location)).resolve()
    output_root = output_path_for_container(request.output_directory).resolve()
    plans = []
    for relative in request.files:
        source = safe_file(source_root, relative)
        original = source.read_text(encoding="utf-8", errors="ignore")
        rewritten = modernize_text(original)
        diff = "\n".join(difflib.unified_diff(original.splitlines(), rewritten.splitlines(), fromfile=relative, tofile=relative, lineterm=""))
        plans.append((relative, source, output_root / relative, rewritten, diff))
    return output_root, plans

@app.post("/api/scans/{scan_id}/rewrite-preview")
def rewrite_preview(scan_id: int, request: RewriteRequest, db: Session = Depends(get_db)):
    try:
        output_root, plans = rewrite_plan(scan_id, request, db)
        return {"output_directory": str(output_root), "files": [{"path": relative, "changed": bool(diff), "diff": diff or "No safe automatic rewrite is available; the file will be copied unchanged."} for relative, _, _, _, diff in plans]}
    except ValueError as exc: raise HTTPException(400, str(exc))

@app.post("/api/scans/{scan_id}/rewrite-apply")
def rewrite_apply(scan_id: int, request: RewriteRequest, db: Session = Depends(get_db)):
    try:
        output_root, plans = rewrite_plan(scan_id, request, db)
        existing = [str(target) for _, _, target, _, _ in plans if target.exists()]
        if existing and not request.overwrite: raise HTTPException(409, "Output already contains selected files. Choose a new directory or enable overwrite.")
        for _, _, target, rewritten, _ in plans:
            target.parent.mkdir(parents=True, exist_ok=True); target.write_text(rewritten, encoding="utf-8")
        record_audit(db, "rewrite.applied", "scan", scan_id, details={"files": len(plans), "output": str(output_root)})
        db.commit()
        return {"output_directory": str(output_root), "copied_files": len(plans), "rewritten_files": sum(bool(diff) for _, _, _, _, diff in plans)}
    except ValueError as exc: raise HTTPException(400, str(exc))

@app.post("/api/scans/{scan_id}/safe-corrections")
def safe_corrections(scan_id: int, request: SafeCorrectionsRequest, db: Session = Depends(get_db)):
    try:
        _, project = scan_and_project(scan_id, db)
        source_root = Path(source_path_for_container(project.source_location)).resolve()
        output_root = output_path_for_container(request.output_directory).resolve()
        findings = db.scalars(select(Finding).where(Finding.scan_id == scan_id)).all()
        result = build_safe_corrections(source_root, output_root, findings, request.overwrite)
        record_audit(db, "corrections.bundle_created", "scan", scan_id, project_id=project.id, details={"corrected_files": len(result["corrected_files"]), "human_review_findings": result["human_review_findings"]})
        db.commit()
        return result
    except ValueError as exc: raise HTTPException(400, str(exc))

@app.post("/api/scans/{scan_id}/apply-approved")
def apply_approved(scan_id: int, request: SafeCorrectionsRequest, db: Session = Depends(get_db)):
    try:
        _, project = scan_and_project(scan_id, db)
        source_root = Path(source_path_for_container(project.source_location)).resolve()
        output_root = output_path_for_container(request.output_directory).resolve()
        approved_ids = select(FindingReview.finding_id).where(FindingReview.decision == "approved")
        approved = db.scalars(select(Finding).where(Finding.scan_id == scan_id, Finding.id.in_(approved_ids))).all()
        all_findings = db.scalars(select(Finding).where(Finding.scan_id == scan_id)).all()
        result = build_safe_corrections(source_root, output_root, approved, request.overwrite, human_review_findings=all_findings)
        blocked = [finding for finding in approved if finding.rule_id not in {"curly_string_offset"}]
        result["blocked_approved_findings"] = len(blocked)
        record_audit(db, "corrections.approved_applied", "scan", scan_id, project_id=project.id, details={"applied_files": len(result["corrected_files"]), "blocked_approved_findings": len(blocked)})
        db.commit()
        return result
    except ValueError as exc: raise HTTPException(400, str(exc))

@app.get("/api/audit-logs")
def list_audit_logs(limit: int = 100, db: Session = Depends(get_db)):
    safe_limit = min(max(limit, 1), 500)
    return db.scalars(select(AuditLog).order_by(AuditLog.created_at.desc()).limit(safe_limit)).all()

