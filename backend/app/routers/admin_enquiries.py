"""Admin enquiry management: every product search made through the chatbot."""
import math
from typing import Literal, Optional

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session

from ..database import get_db
from ..deps import get_current_admin
from ..models import Enquiry, utcnow
from ..schemas import EnquiryOut, EnquiryUpdate, PaginatedEnquiries
from ..serializers import enquiry_out

router = APIRouter(prefix="/api/admin", tags=["admin-enquiries"], dependencies=[Depends(get_current_admin)])


@router.get("/enquiries", response_model=PaginatedEnquiries)
def admin_list_enquiries(
    status_filter: Literal["all", "open", "resolved"] = Query(default="all", alias="status"),
    q: Optional[str] = Query(default=None, max_length=120),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
    db: Session = Depends(get_db),
) -> PaginatedEnquiries:
    conditions = []
    if status_filter != "all":
        conditions.append(Enquiry.status == status_filter)
    if q and q.strip():
        like = f"%{q.strip()}%"
        conditions.append(or_(Enquiry.query.ilike(like), Enquiry.session_id.ilike(like)))

    total = db.scalar(select(func.count(Enquiry.id)).where(*conditions)) or 0
    rows = db.scalars(
        select(Enquiry)
        .where(*conditions)
        .order_by(Enquiry.created_at.desc(), Enquiry.id.desc())
        .offset((page - 1) * page_size)
        .limit(page_size)
    ).all()
    return PaginatedEnquiries(
        items=[enquiry_out(e) for e in rows],
        total=int(total),
        page=page,
        page_size=page_size,
        pages=max(1, math.ceil(total / page_size)) if total else 1,
    )


@router.patch("/enquiries/{enquiry_id}", response_model=EnquiryOut)
def admin_update_enquiry(enquiry_id: int, payload: EnquiryUpdate, db: Session = Depends(get_db)) -> EnquiryOut:
    enquiry = db.get(Enquiry, enquiry_id)
    if enquiry is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Enquiry not found")
    enquiry.status = payload.status
    enquiry.resolved_at = utcnow() if payload.status == "resolved" else None
    db.commit()
    db.refresh(enquiry)
    return enquiry_out(enquiry)
