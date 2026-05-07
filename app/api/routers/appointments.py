from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.orm import Session

from app.api.deps import get_current_admin
from app.db.session import get_db
from app.models.appointment import AppointmentStatus
from app.schemas.appointment import (
    AppointmentCreate,
    AppointmentListMeta,
    AppointmentListResponse,
    AppointmentResponse,
    AppointmentUpdate,
)
from app.services.appointment_service import (
    create_appointment,
    delete_appointment,
    get_appointment_or_404,
    list_all_appointments,
    update_appointment,
)

router = APIRouter(prefix="/appointments", tags=["Appointments"])


@router.post(
    "",
    response_model=AppointmentResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Create appointment",
)
def create_appointment_endpoint(
    payload: AppointmentCreate,
    db: Session = Depends(get_db),
    _: object = Depends(get_current_admin),
) -> AppointmentResponse:
    row = create_appointment(db, payload)
    return AppointmentResponse.model_validate(row)


@router.get("", response_model=AppointmentListResponse, summary="List appointments")
def list_appointments_endpoint(
    page: int = Query(default=1, ge=1),
    limit: int = Query(default=10, ge=1, le=100),
    doctor_id: int | None = Query(default=None, ge=1),
    patient_id: int | None = Query(default=None, ge=1),
    status: AppointmentStatus | None = Query(default=None),
    db: Session = Depends(get_db),
    _: object = Depends(get_current_admin),
) -> AppointmentListResponse:
    total, rows = list_all_appointments(
        db,
        page=page,
        limit=limit,
        doctor_id=doctor_id,
        patient_id=patient_id,
        status=status,
    )
    return AppointmentListResponse(
        meta=AppointmentListMeta(total=total, page=page, limit=limit),
        data=[AppointmentResponse.model_validate(row) for row in rows],
    )


@router.get("/{appointment_id}", response_model=AppointmentResponse, summary="Get appointment by id")
def get_appointment_endpoint(
    appointment_id: int,
    db: Session = Depends(get_db),
    _: object = Depends(get_current_admin),
) -> AppointmentResponse:
    row = get_appointment_or_404(db, appointment_id)
    return AppointmentResponse.model_validate(row)


@router.put("/{appointment_id}", response_model=AppointmentResponse)
def put_appointment_endpoint(
    appointment_id: int,
    payload: AppointmentUpdate,
    db: Session = Depends(get_db),
    _: object = Depends(get_current_admin),
) -> AppointmentResponse:
    row = update_appointment(db, appointment_id, payload)
    return AppointmentResponse.model_validate(row)


@router.patch("/{appointment_id}", response_model=AppointmentResponse)
def patch_appointment_endpoint(
    appointment_id: int,
    payload: AppointmentUpdate,
    db: Session = Depends(get_db),
    _: object = Depends(get_current_admin),
) -> AppointmentResponse:
    row = update_appointment(db, appointment_id, payload)
    return AppointmentResponse.model_validate(row)


@router.delete("/{appointment_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_appointment_endpoint(
    appointment_id: int,
    db: Session = Depends(get_db),
    _: object = Depends(get_current_admin),
) -> None:
    delete_appointment(db, appointment_id)
