"""Admin dashboard: KPI stats and sales analytics."""
from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from ..database import get_db
from ..deps import get_current_admin
from ..schemas import AnalyticsOut, DashboardStats
from ..services.analytics import analytics, dashboard_stats

router = APIRouter(prefix="/api/admin", tags=["admin-dashboard"], dependencies=[Depends(get_current_admin)])


@router.get("/dashboard/stats", response_model=DashboardStats)
def get_dashboard_stats(db: Session = Depends(get_db)) -> DashboardStats:
    return dashboard_stats(db)


@router.get("/dashboard/analytics", response_model=AnalyticsOut)
def get_dashboard_analytics(
    days: int = Query(default=14, ge=1, le=90),
    db: Session = Depends(get_db),
) -> AnalyticsOut:
    return analytics(db, days=days)
