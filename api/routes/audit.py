"""GET /audit-report — scan the live databases and return a risk report."""

from fastapi import APIRouter, Query

from api.scanner import run_audit
from api.schemas import AuditResponse

router = APIRouter(tags=["audit"])


@router.get("/audit-report", response_model=AuditResponse)
def audit_report(
    sample_per_source: int = Query(25, ge=1, le=200,
                                   description="records sampled per table/collection"),
):
    """Scan PostgreSQL + MongoDB, classify a sample of records, and summarize risk."""
    return run_audit(sample_per_source=sample_per_source)
