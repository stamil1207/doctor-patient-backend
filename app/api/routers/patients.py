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
from app.schemas.patient import PatientCreate, PatientListResponse, PatientPatch, PatientPut, PatientResponse
from app.services.appointment_service import list_appointments_for_patient
from app.services.billing_service import list_billings_for_patient
from app.services.patient_service import (
    create_patient,
    delete_patient,
    get_patient_or_404,
    list_patients,
    patch_patient,
    update_patient,
)

router = APIRouter(prefix="/patients", tags=["Patients"])


def _ensure_admin_or_patients_doctor(db: Session, patient_id: int, current_user: User) -> None:
    if current_user.role == UserRole.ADMIN:
        return
    if current_user.role != UserRole.DOCTOR:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail={"code": "ACCESS_DENIED", "message": "Access denied"},
        )
    patient = get_patient_or_404(db, patient_id)
    current_doctor = db.query(Doctor).filter(Doctor.email == current_user.email).first()
    if not current_doctor or not current_doctor.is_active:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail={"code": "DOCTOR_INACTIVE", "message": "Inactive doctor cannot access patient appointments"},
        )
    if patient.doctor_id != current_doctor.id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail={
                "code": "PATIENT_SCOPE_VIOLATION",
                "message": "Doctors can only view appointments for their assigned patients",
            },
        )


@router.post("", response_model=PatientResponse, status_code=status.HTTP_201_CREATED)
def create_patient_endpoint(
    payload: PatientCreate,
    db: Session = Depends(get_db),
    _: object = Depends(get_current_admin),
) -> PatientResponse:
    patient = create_patient(db, payload)
    return PatientResponse.model_validate(patient)


@router.get("", response_model=PatientListResponse)
def list_patients_endpoint(
    page: int = Query(default=1, ge=1),
    limit: int = Query(default=10, ge=1, le=100),
    age_gt: int | None = Query(default=None, ge=0),
    db: Session = Depends(get_db),
    _: object = Depends(get_current_admin),
) -> PatientListResponse:
    total, patients = list_patients(db, page=page, limit=limit, age_gt=age_gt)
    return PatientListResponse(
        total=total,
        page=page,
        limit=limit,
        data=[PatientResponse.model_validate(patient) for patient in patients],
    )


@router.get("/{patient_id}/appointments", response_model=list[AppointmentResponse])
def list_patient_appointments_endpoint(
    patient_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> list[AppointmentResponse]:
    _ensure_admin_or_patients_doctor(db, patient_id, current_user)
    rows = list_appointments_for_patient(db, patient_id)
    return [AppointmentResponse.model_validate(row) for row in rows]


@router.get("/{patient_id}/billings", response_model=BillingListResponse)
def list_patient_billings_endpoint(
    patient_id: int,
    payment_status: PaymentStatus | None = Query(default=None),
    from_date: date | None = Query(default=None),
    to_date: date | None = Query(default=None),
    page: int = Query(default=1, ge=1),
    limit: int = Query(default=10, ge=1, le=100),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> BillingListResponse:
    _ensure_admin_or_patients_doctor(db, patient_id, current_user)
    total, rows = list_billings_for_patient(
        db,
        patient_id,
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


@router.get("/{patient_id}", response_model=PatientResponse)
def get_patient_endpoint(
    patient_id: int,
    db: Session = Depends(get_db),
    _: object = Depends(get_current_admin),
) -> PatientResponse:
    patient = get_patient_or_404(db, patient_id)
    return PatientResponse.model_validate(patient)


@router.put("/{patient_id}", response_model=PatientResponse)
def update_patient_endpoint(
    patient_id: int,
    payload: PatientPut,
    db: Session = Depends(get_db),
    _: object = Depends(get_current_admin),
) -> PatientResponse:
    patient = update_patient(db, patient_id, payload)
    return PatientResponse.model_validate(patient)


@router.patch("/{patient_id}", response_model=PatientResponse)
def patch_patient_endpoint(
    patient_id: int,
    payload: PatientPatch,
    db: Session = Depends(get_db),
    _: object = Depends(get_current_admin),
) -> PatientResponse:
    patient = patch_patient(db, patient_id, payload)
    return PatientResponse.model_validate(patient)


@router.delete("/{patient_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_patient_endpoint(
    patient_id: int,
    db: Session = Depends(get_db),
    _: object = Depends(get_current_admin),
) -> None:
    delete_patient(db, patient_id)
