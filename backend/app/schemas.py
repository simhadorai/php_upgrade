from datetime import datetime
from pydantic import BaseModel, Field


class ProjectCreate(BaseModel):
    name: str = Field(min_length=1, max_length=200)
    source_type: str = Field(pattern="^(directory|bitbucket)$")
    source_location: str = Field(min_length=1)
    target_php: str = "8.3"
    target_mysql: str = "8.4"
    bitbucket_token: str | None = Field(default=None, exclude=True, min_length=1)


class ProjectOut(BaseModel):
    id: int
    name: str
    source_type: str
    source_location: str
    target_php: str
    target_mysql: str
    created_at: datetime
    model_config = {"from_attributes": True}


class FindingOut(BaseModel):
    id: int; category: str; rule_id: str; severity: str; confidence: str; title: str; detail: str; recommendation: str
    file_path: str; line_number: int; workflow: str | None; evidence: str
    model_config = {"from_attributes": True}


class WorkflowOut(BaseModel):
    id: int; name: str; entrypoint: str; dependency_chain: list[str]; confidence: str
    model_config = {"from_attributes": True}


class ProposalOut(BaseModel):
    id: int; title: str; scope: str; risk: str; rationale: str; validation: str
    model_config = {"from_attributes": True}


class ScanOut(BaseModel):
    id: int; project_id: int; status: str; summary: dict; created_at: datetime; completed_at: datetime | None
    model_config = {"from_attributes": True}


class ScanDetail(ScanOut):
    findings: list[FindingOut] = []
    workflows: list[WorkflowOut] = []
    proposals: list[ProposalOut] = []

class RewriteRequest(BaseModel):
    files: list[str] = Field(min_length=1)
    output_directory: str = Field(min_length=1)
    overwrite: bool = False


class SafeCorrectionsRequest(BaseModel):
    output_directory: str = Field(min_length=1)
    overwrite: bool = False


class FindingReviewRequest(BaseModel):
    decision: str = Field(pattern="^(approved|rejected|needs_review)$")
    note: str = Field(default="", max_length=2000)

