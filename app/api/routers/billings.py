from datetime import date

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session

from app.api.deps import get_current_admin, get_current_user
from app.db.session import get_db
from app.models.billing import PaymentStatus
from app.models.doctor import Doctor
from app.models.user import User, UserRole
from app.schemas.billing import BillingCreate, BillingListMeta, BillingListResponse, BillingResponse, BillingUpdate
from app.services.billing_service import (
    create_billing,
    get_billing_or_404,
    list_billings,
    soft_delete_billing,
    update_billing,
)

router = APIRouter(prefix="/billings", tags=["Billings"])


def _ensure_admin_or_billing_doctor(db: Session, billing_doctor_id: int, current_user: User) -> None:
    if current_user.role == UserRole.ADMIN:
        return
    if current_user.role != UserRole.DOCTOR:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail={"code": "ACCESS_DENIED", "message": "Access denied"},
        )
    current_doctor = db.query(Doctor).filter(Doctor.email == current_user.email).first()
    if not current_doctor or not current_doctor.is_active:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail={"code": "DOCTOR_INACTIVE", "message": "Inactive doctor cannot access billings"},
        )
    if current_doctor.id != billing_doctor_id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail={"code": "BILLING_SCOPE_VIOLATION", "message": "Doctors can only view their own billings"},
        )


@router.post(
    "",
    response_model=BillingResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Create billing record",
)
def create_billing_endpoint(
    payload: BillingCreate,
    db: Session = Depends(get_db),
    _: object = Depends(get_current_admin),
) -> BillingResponse:
    row = create_billing(db, payload)
    return BillingResponse.model_validate(row)


@router.get("", response_model=BillingListResponse, summary="List billing records")
def list_billings_endpoint(
    payment_status: PaymentStatus | None = Query(default=None),
    doctor_id: int | None = Query(default=None, ge=1),
    patient_id: int | None = Query(default=None, ge=1),
    from_date: date | None = Query(default=None),
    to_date: date | None = Query(default=None),
    page: int = Query(default=1, ge=1),
    limit: int = Query(default=10, ge=1, le=100),
    db: Session = Depends(get_db),
    _: object = Depends(get_current_admin),
) -> BillingListResponse:
    total, rows = list_billings(
        db,
        page=page,
        limit=limit,
        payment_status=payment_status,
        doctor_id=doctor_id,
        patient_id=patient_id,
        from_date=from_date,
        to_date=to_date,
    )
    return BillingListResponse(
        meta=BillingListMeta(total=total, page=page, limit=limit),
        data=[BillingResponse.model_validate(row) for row in rows],
    )


@router.get("/{billing_id}", response_model=BillingResponse, summary="Get billing by id")
def get_billing_endpoint(
    billing_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> BillingResponse:
    row = get_billing_or_404(db, billing_id)
    _ensure_admin_or_billing_doctor(db, row.doctor_id, current_user)
    return BillingResponse.model_validate(row)


@router.put("/{billing_id}", response_model=BillingResponse)
def put_billing_endpoint(
    billing_id: int,
    payload: BillingUpdate,
    db: Session = Depends(get_db),
    _: object = Depends(get_current_admin),
) -> BillingResponse:
    row = update_billing(db, billing_id, payload)
    return BillingResponse.model_validate(row)


@router.patch("/{billing_id}", response_model=BillingResponse)
def patch_billing_endpoint(
    billing_id: int,
    payload: BillingUpdate,
    db: Session = Depends(get_db),
    _: object = Depends(get_current_admin),
) -> BillingResponse:
    row = update_billing(db, billing_id, payload)
    return BillingResponse.model_validate(row)


@router.delete("/{billing_id}", response_model=BillingResponse)
def delete_billing_endpoint(
    billing_id: int,
    db: Session = Depends(get_db),
    _: object = Depends(get_current_admin),
) -> BillingResponse:
    row = soft_delete_billing(db, billing_id)
    return BillingResponse.model_validate(row)

