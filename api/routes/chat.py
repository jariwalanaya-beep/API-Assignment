"""POST /chat-doc — RAG question answering over policy documents."""

from fastapi import APIRouter, HTTPException

from nlp.rag_pipeline import answer_question
from api.schemas import ChatRequest, ChatResponse

router = APIRouter(tags=["rag"])


@router.post("/chat-doc", response_model=ChatResponse)
def chat_doc(req: ChatRequest):
    """Ask a question; retrieve relevant policy chunks and answer with citations."""
    try:
        result = answer_question(req.question, k=req.top_k)
    except Exception as e:
        raise HTTPException(status_code=503, detail=f"RAG backend unavailable: {e}")
    return ChatResponse(**result)
