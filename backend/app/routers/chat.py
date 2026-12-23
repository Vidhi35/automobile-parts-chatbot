"""Chatbot endpoints: config, message, history, reset."""
import logging
from uuid import uuid4

from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from ..chatbot.engine import SUGGESTIONS, handle_message, handle_photo_message, welcome_text
from ..chatbot.llm import llm_status
from ..config import settings
from ..database import get_db
from ..models import ChatMessage, Conversation, Enquiry, utcnow
from ..rate_limit import rate_limit
from ..schemas import (
    ChatConfigOut,
    ChatHistoryMessage,
    ChatHistoryOut,
    ChatRequest,
    ChatResetRequest,
    ChatResponse,
)
from ..serializers import order_public, product_public
from ..uploads import MAX_CHAT_IMAGE_BYTES, image_mime_type_from_url, save_chat_image

logger = logging.getLogger("app.chat")

router = APIRouter(prefix="/api/chat", tags=["chat"])


@router.get("/config", response_model=ChatConfigOut)
def chat_config() -> ChatConfigOut:
    llm = llm_status()
    return ChatConfigOut(
        business_name=settings.BUSINESS_NAME,
        tagline=settings.BUSINESS_TAGLINE,
        welcome=welcome_text(),
        suggestions=SUGGESTIONS,
        llm_enabled=bool(llm["enabled"]),
        llm_provider=str(llm["provider"]),
        business_address=settings.BUSINESS_ADDRESS,
        business_phone=settings.BUSINESS_PHONE,
    )


@router.post(
    "/message",
    response_model=ChatResponse,
    dependencies=[Depends(rate_limit("chat", "RATE_LIMIT_CHAT_PER_MINUTE"))],
)
def chat_message(payload: ChatRequest, db: Session = Depends(get_db)) -> ChatResponse:
    session_id = (payload.session_id or "").strip()[:64] or uuid4().hex
    conversation = db.scalar(select(Conversation).where(Conversation.session_id == session_id))
    if conversation is None:
        conversation = Conversation(session_id=session_id, state={})
        db.add(conversation)
        db.flush()

    user_text = (
        payload.message
        if payload.action != "select_product"
        else f"[Selected product #{payload.product_id}]"
    )
    db.add(
        ChatMessage(
            conversation_id=conversation.id,
            sender="customer",
            message=(user_text or "")[:2000],
            meta={},
        )
    )
    db.flush()

    try:
        result = handle_message(
            db,
            conversation.state or {},
            message=payload.message or "",
            action=payload.action,
            product_id=payload.product_id,
            conversation_id=conversation.id,
        )
    except Exception:
        logger.exception("Chat engine failed for session %s", session_id)
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Sorry, something went wrong on our side. Please try again in a moment.",
        )

    conversation.state = result.state
    conversation.updated_at = utcnow()
    if result.state.get("customer_id"):
        conversation.customer_id = result.state["customer_id"]

    products_payload = [product_public(p).model_dump(mode="json") for p in result.products]
    order_payload = order_public(result.order).model_dump(mode="json") if result.order is not None else None

    db.add(
        ChatMessage(
            conversation_id=conversation.id,
            sender="bot",
            message=result.reply,
            intent=result.intent,
            meta={"products": products_payload, "order": order_payload, "quick_replies": result.quick_replies},
        )
    )

    # Log product enquiries for the admin "Enquiry management" screen
    if result.enquiry:
        db.add(
            Enquiry(
                conversation_id=conversation.id,
                session_id=session_id,
                query=(result.enquiry.get("query") or "")[:1000],
                intent="search",
                matched_product_id=result.enquiry.get("matched_product_id"),
                status=result.enquiry.get("status") or "open",
            )
        )

    db.commit()

    return ChatResponse(
        session_id=session_id,
        reply=result.reply,
        intent=result.intent,
        stage=result.stage,
        products=[product_public(p) for p in result.products],
        order=order_public(result.order) if result.order is not None else None,
        quick_replies=result.quick_replies,
        llm_used=result.llm_used,
    )


@router.post(
    "/photo",
    response_model=ChatResponse,
    dependencies=[Depends(rate_limit("chat", "RATE_LIMIT_CHAT_PER_MINUTE"))],
)
def chat_photo(
    file: UploadFile = File(...),
    session_id: str = Form(default=""),
    message: str = Form(default=""),
    db: Session = Depends(get_db),
) -> ChatResponse:
    content = file.file.read(MAX_CHAT_IMAGE_BYTES + 1)
    if len(content) > MAX_CHAT_IMAGE_BYTES:
        raise HTTPException(
            status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
            detail="Image is too large. Maximum allowed size is 5 MB.",
        )
    try:
        image_url = save_chat_image(content)
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc

    session_id = (session_id or "").strip()[:64] or uuid4().hex
    caption = (message or "").strip()[:1000]
    conversation = db.scalar(select(Conversation).where(Conversation.session_id == session_id))
    if conversation is None:
        conversation = Conversation(session_id=session_id, state={})
        db.add(conversation)
        db.flush()

    db.add(
        ChatMessage(
            conversation_id=conversation.id,
            sender="customer",
            message=caption or "Photo",
            meta={"image_url": image_url},
        )
    )
    db.flush()

    try:
        result = handle_photo_message(
            db,
            conversation.state or {},
            image_bytes=content,
            image_mime=image_mime_type_from_url(image_url),
            caption=caption,
            conversation_id=conversation.id,
        )
    except Exception:
        logger.exception("Chat photo handler failed for session %s", session_id)
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Sorry, something went wrong while reading the photo. Please try again in a moment.",
        )

    conversation.state = result.state
    conversation.updated_at = utcnow()
    if result.state.get("customer_id"):
        conversation.customer_id = result.state["customer_id"]

    products_payload = [product_public(p).model_dump(mode="json") for p in result.products]
    order_payload = order_public(result.order).model_dump(mode="json") if result.order is not None else None
    db.add(
        ChatMessage(
            conversation_id=conversation.id,
            sender="bot",
            message=result.reply,
            intent=result.intent,
            meta={"products": products_payload, "order": order_payload, "quick_replies": result.quick_replies},
        )
    )
    if result.enquiry:
        db.add(
            Enquiry(
                conversation_id=conversation.id,
                session_id=session_id,
                query=(result.enquiry.get("query") or caption or "Photo enquiry")[:1000],
                intent="search",
                matched_product_id=result.enquiry.get("matched_product_id"),
                status=result.enquiry.get("status") or "open",
            )
        )
    db.commit()

    return ChatResponse(
        session_id=session_id,
        reply=result.reply,
        intent=result.intent,
        stage=result.stage,
        products=[product_public(p) for p in result.products],
        order=order_public(result.order) if result.order is not None else None,
        quick_replies=result.quick_replies,
        llm_used=result.llm_used,
    )


@router.get("/history/{session_id}", response_model=ChatHistoryOut)
def chat_history(session_id: str, db: Session = Depends(get_db)) -> ChatHistoryOut:
    conversation = db.scalar(select(Conversation).where(Conversation.session_id == session_id))
    if conversation is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Conversation not found")
    messages = db.scalars(
        select(ChatMessage).where(ChatMessage.conversation_id == conversation.id).order_by(ChatMessage.id.asc())
    ).all()
    history = []
    for message in messages:
        meta = message.meta or {}
        history.append(
            ChatHistoryMessage(
                id=message.id,
                sender=message.sender,
                text=message.message,
                intent=message.intent,
                products=meta.get("products") or [],
                order=meta.get("order"),
                quick_replies=meta.get("quick_replies") or [],
                image_url=meta.get("image_url") or "",
                created_at=message.created_at,
            )
        )
    return ChatHistoryOut(session_id=session_id, messages=history)


@router.post("/reset", response_model=ChatResponse)
def chat_reset(payload: ChatResetRequest, db: Session = Depends(get_db)) -> ChatResponse:
    conversation = db.scalar(select(Conversation).where(Conversation.session_id == payload.session_id))
    if conversation is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Conversation not found")

    previous = conversation.state or {}
    conversation.state = {"customer_id": previous.get("customer_id")}
    conversation.updated_at = utcnow()
    reply = welcome_text()
    db.add(
        ChatMessage(
            conversation_id=conversation.id,
            sender="bot",
            message=reply,
            intent="reset",
            meta={"products": [], "order": None, "quick_replies": SUGGESTIONS},
        )
    )
    db.commit()
    return ChatResponse(
        session_id=conversation.session_id,
        reply=reply,
        intent="reset",
        stage="idle",
        quick_replies=SUGGESTIONS,
    )
