"""Pydantic request/response schemas — this is what drives Swagger validation."""

from pydantic import BaseModel, Field


# ─── /classify ────────────────────────────────────────────────────────────────
class ClassifyRequest(BaseModel):
    text: str = Field(..., min_length=1, max_length=4000,
                      json_schema_extra={"example":
                          "employee salary 85000 bank_account 9876543210 ifsc HDFC0001234"})


class Entity(BaseModel):
    type: str
    value: str
    sensitivity_type: str


class ClassifyResponse(BaseModel):
    label: int = Field(..., description="1 = sensitive, 0 = not sensitive")
    label_name: str
    confidence: float
    primary_sensitivity_type: str
    sensitivity_types: list[str]
    severity_level: str
    entities: list[Entity]
    explanation: str


# ─── /chat-doc ────────────────────────────────────────────────────────────────
class ChatRequest(BaseModel):
    question: str = Field(..., min_length=3, max_length=1000,
                          json_schema_extra={"example": "What data is considered sensitive?"})
    top_k: int = Field(3, ge=1, le=10)


class SourceChunk(BaseModel):
    document: str
    text: str
    score: float


class ChatResponse(BaseModel):
    question: str
    answer: str
    citations: list[str]
    sources: list[SourceChunk]


# ─── /audit-report ────────────────────────────────────────────────────────────
class FlaggedRecord(BaseModel):
    source: str
    database: str
    text: str
    confidence: float
    sensitivity_type: str
    severity_level: str


class AuditResponse(BaseModel):
    scanned: int
    flagged: int
    flagged_ratio: float
    by_sensitivity_type: dict[str, int]
    by_source: dict[str, int]
    by_database: dict[str, int]
    samples: list[FlaggedRecord]


# ─── /risk-graph ──────────────────────────────────────────────────────────────
class GraphNode(BaseModel):
    id: str
    label: str
    name: str


class GraphEdge(BaseModel):
    source: str
    target: str
    type: str


class RiskGraphResponse(BaseModel):
    nodes: list[GraphNode]
    edges: list[GraphEdge]
    high_access_employees: list[dict]


# ─── /health ──────────────────────────────────────────────────────────────────
class HealthResponse(BaseModel):
    status: str
    model_loaded: bool
    gpu: dict
    databases: dict
