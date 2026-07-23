"""POST /classify — run one text snippet through ML + NLP."""

from fastapi import APIRouter

from ml.classifier import get_classifier
from nlp.risk_explainer import explain
from api.schemas import ClassifyRequest, ClassifyResponse

router = APIRouter(tags=["classification"])


@router.post("/classify", response_model=ClassifyResponse)
def classify(req: ClassifyRequest):
    """Classify text as sensitive/not, extract entities, and explain the risk."""
    pred = get_classifier().predict(req.text)
    info = explain(req.text, label=pred["label"], confidence=pred["confidence"])
    return ClassifyResponse(
        label=pred["label"],
        label_name=pred["label_name"],
        confidence=pred["confidence"],
        primary_sensitivity_type=info["primary_sensitivity_type"],
        sensitivity_types=info["sensitivity_types"],
        severity_level=info["severity_level"],
        entities=info["entities"],
        explanation=info["explanation"],
    )
