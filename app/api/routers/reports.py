from datetime import date
from decimal import Decimal

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.api.deps import get_current_admin
from app.db.session import get_db
from app.models.billing import PaymentStatus
from app.schemas.billing import RevenueByDay, RevenueByDoctor, RevenueReportResponse
from app.services.billing_service import get_revenue_report

router = APIRouter(prefix="/reports", tags=["Reports"])


@router.get("/revenue", response_model=RevenueReportResponse)
def get_revenue_report_endpoint(
    doctor_id: int | None = Query(default=None, ge=1),
    patient_id: int | None = Query(default=None, ge=1),
    payment_status: PaymentStatus | None = Query(default=PaymentStatus.PAID),
    from_date: date | None = Query(default=None, alias="from"),
    to_date: date | None = Query(default=None, alias="to"),
    db: Session = Depends(get_db),
    _: object = Depends(get_current_admin),
) -> RevenueReportResponse:
    grand_total, doctor_totals, day_totals = get_revenue_report(
        db,
        doctor_id=doctor_id,
        patient_id=patient_id,
        payment_status=payment_status,
        from_date=from_date,
        to_date=to_date,
    )
    return RevenueReportResponse(
        grand_total=Decimal(grand_total),
        totals_by_doctor=[
            RevenueByDoctor(doctor_id=row_doctor_id, total_revenue=Decimal(total))
            for row_doctor_id, total in doctor_totals
        ],
        totals_by_day=[
            RevenueByDay(date=row_date, total_revenue=Decimal(total))
            for row_date, total in day_totals
        ],
    )

