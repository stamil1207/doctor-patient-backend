from datetime import date

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session

from app.api.deps import get_current_admin, get_current_user
from app.db.session import get_db
from app.models.doctor import Doctor
from app.models.user import User, UserRole
from app.schemas.appointment import AppointmentResponse
from app.models.billing import PaymentStatus
from app.schemas.billing import BillingListMeta, BillingListResponse, BillingResponse
from app.schemas.doctor import DoctorCreate, DoctorListMeta, DoctorListResponse, DoctorResponse, DoctorUpdate
from app.schemas.patient import PatientResponse
from app.services.appointment_service import list_appointments_for_doctor
from app.services.billing_service import list_billings_for_doctor
from app.services.doctor_service import (
    assign_patient_to_doctor,
    create_doctor,
    get_doctor_patients,
    get_doctor_or_404,
    list_doctors,
    soft_delete_doctor,
    update_doctor,
)

router = APIRouter(prefix="/doctors", tags=["Doctors"])


def _ensure_admin_or_same_doctor(db: Session, doctor_id: int, current_user: User) -> None:
    if current_user.role == UserRole.ADMIN:
        return
    if current_user.role != UserRole.DOCTOR:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail={"code": "ACCESS_DENIED", "message": "Access denied"},
        )

    requested_doctor = get_doctor_or_404(db, doctor_id)
    current_doctor = db.query(Doctor).filter(Doctor.email == current_user.email).first()
    if not current_doctor or not current_doctor.is_active:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail={"code": "DOCTOR_INACTIVE", "message": "Inactive doctor cannot access patients"},
        )
    if requested_doctor.id != current_doctor.id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail={"code": "DOCTOR_SCOPE_VIOLATION", "message": "Doctors can only access their own patients"},
        )


@router.post("", response_model=DoctorResponse, status_code=status.HTTP_201_CREATED)
def create_doctor_endpoint(
    payload: DoctorCreate,
    db: Session = Depends(get_db),
    _: object = Depends(get_current_admin),
) -> DoctorResponse:
    doctor = create_doctor(db, payload)
    return DoctorResponse.model_validate(doctor)


@router.get("", response_model=DoctorListResponse)
def list_doctors_endpoint(
    is_active: bool | None = Query(default=None),
    specialization: str | None = Query(default=None),
    page: int = Query(default=1, ge=1),
    limit: int = Query(default=10, ge=1, le=100),
    db: Session = Depends(get_db),
    _: object = Depends(get_current_admin),
) -> DoctorListResponse:
    total, doctors = list_doctors(
        db,
        is_active=is_active,
        specialization=specialization,
        page=page,
        limit=limit,
    )
    return DoctorListResponse(
        meta=DoctorListMeta(total=total, page=page, limit=limit),
        data=[DoctorResponse.model_validate(doctor) for doctor in doctors],
    )


@router.get("/{doctor_id}", response_model=DoctorResponse)
def get_doctor_endpoint(
    doctor_id: int,
    db: Session = Depends(get_db),
    _: object = Depends(get_current_admin),
) -> DoctorResponse:
    doctor = get_doctor_or_404(db, doctor_id)
    return DoctorResponse.model_validate(doctor)


@router.put("/{doctor_id}", response_model=DoctorResponse)
def update_doctor_endpoint(
    doctor_id: int,
    payload: DoctorUpdate,
    db: Session = Depends(get_db),
    _: object = Depends(get_current_admin),
) -> DoctorResponse:
    doctor = update_doctor(db, doctor_id, payload)
    return DoctorResponse.model_validate(doctor)


@router.patch("/{doctor_id}", response_model=DoctorResponse)
def patch_doctor_endpoint(
    doctor_id: int,
    payload: DoctorUpdate,
    db: Session = Depends(get_db),
    _: object = Depends(get_current_admin),
) -> DoctorResponse:
    doctor = update_doctor(db, doctor_id, payload)
    return DoctorResponse.model_validate(doctor)


@router.delete("/{doctor_id}", response_model=DoctorResponse)
def soft_delete_doctor_endpoint(
    doctor_id: int,
    db: Session = Depends(get_db),
    _: object = Depends(get_current_admin),
) -> DoctorResponse:
    doctor = soft_delete_doctor(db, doctor_id)
    return DoctorResponse.model_validate(doctor)


@router.post("/{doctor_id}/patients/{patient_id}", status_code=status.HTTP_201_CREATED)
def assign_patient_to_doctor_endpoint(
    doctor_id: int,
    patient_id: int,
    db: Session = Depends(get_db),
    _: object = Depends(get_current_admin),
) -> dict[str, str]:
    assign_patient_to_doctor(db, doctor_id, patient_id)
    return {"message": "Patient assigned successfully"}


@router.get("/{doctor_id}/patients", response_model=list[PatientResponse])
def get_doctor_patients_endpoint(
    doctor_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> list[PatientResponse]:
    _ensure_admin_or_same_doctor(db, doctor_id, current_user)
    patients = get_doctor_patients(db, doctor_id)
    return [PatientResponse.model_validate(patient) for patient in patients]


@router.get("/{doctor_id}/appointments", response_model=list[AppointmentResponse])
def list_doctor_appointments_endpoint(
    doctor_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> list[AppointmentResponse]:
    _ensure_admin_or_same_doctor(db, doctor_id, current_user)
    rows = list_appointments_for_doctor(db, doctor_id)
    return [AppointmentResponse.model_validate(row) for row in rows]


@router.get("/{doctor_id}/billings", response_model=BillingListResponse)
def list_doctor_billings_endpoint(
    doctor_id: int,
    payment_status: PaymentStatus | None = Query(default=None),
    from_date: date | None = Query(default=None),
    to_date: date | None = Query(default=None),
    page: int = Query(default=1, ge=1),
    limit: int = Query(default=10, ge=1, le=100),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> BillingListResponse:
    _ensure_admin_or_same_doctor(db, doctor_id, current_user)
    total, rows = list_billings_for_doctor(
        db,
        doctor_id,
        page=page,
        limit=limit,
        payment_status=payment_status,
        from_date=from_date,
        to_date=to_date,
    )
    return BillingListResponse(
        meta=BillingListMeta(total=total, page=page, limit=limit),
        data=[BillingResponse.model_validate(row) for row in rows],
    )
