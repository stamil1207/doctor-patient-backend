from fastapi import HTTPException, status
from sqlalchemy.orm import Session

from app.core.security import hash_password
from app.models.doctor import Doctor
from app.models.patient import Patient
from app.models.user import User, UserRole
from app.schemas.doctor import DoctorCreate, DoctorUpdate

DEFAULT_DOCTOR_PASSWORD = "Doctor@123"


def create_doctor(db: Session, payload: DoctorCreate) -> Doctor:
    existing_doctor = db.query(Doctor).filter(Doctor.email == payload.email).first()
    if existing_doctor:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail={"code": "DOCTOR_EMAIL_EXISTS", "message": "Doctor email is already registered"},
        )

    doctor = Doctor(
        name=payload.name,
        specialization=payload.specialization,
        email=payload.email,
    )
    db.add(doctor)

    existing_user = db.query(User).filter(User.email == payload.email).first()
    if existing_user:
        if existing_user.role != UserRole.DOCTOR:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail={"code": "EMAIL_ROLE_CONFLICT", "message": "Email already exists as non-doctor user"},
            )
        existing_user.full_name = payload.name
    else:
        db.add(
            User(
                full_name=payload.name,
                email=payload.email,
                hashed_password=hash_password(DEFAULT_DOCTOR_PASSWORD),
                role=UserRole.DOCTOR,
            )
        )

    db.commit()
    db.refresh(doctor)
    return doctor


def list_doctors(
    db: Session,
    *,
    is_active: bool | None = True,
    specialization: str | None = None,
    page: int = 1,
    limit: int = 10,
) -> tuple[int, list[Doctor]]:
    query = db.query(Doctor)
    if is_active is not None:
        query = query.filter(Doctor.is_active.is_(is_active))
    if specialization:
        query = query.filter(Doctor.specialization.ilike(f"%{specialization}%"))

    total = query.count()
    offset = (page - 1) * limit
    doctors = query.order_by(Doctor.id.asc()).offset(offset).limit(limit).all()
    return total, doctors


def get_doctor_or_404(db: Session, doctor_id: int) -> Doctor:
    doctor = db.query(Doctor).filter(Doctor.id == doctor_id).first()
    if not doctor:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail={"code": "DOCTOR_NOT_FOUND", "message": "Doctor not found"},
        )
    return doctor


def resolve_doctor_or_404(db: Session, doctor_id: int) -> Doctor:
    doctor = db.query(Doctor).filter(Doctor.id == doctor_id).first()
    if doctor:
        return doctor

    user = db.query(User).filter(User.id == doctor_id, User.role == UserRole.DOCTOR).first()
    if user:
        doctor_by_email = db.query(Doctor).filter(Doctor.email == user.email).first()
        if doctor_by_email:
            return doctor_by_email

    raise HTTPException(
        status_code=status.HTTP_404_NOT_FOUND,
        detail={"code": "DOCTOR_NOT_FOUND", "message": "Doctor not found"},
    )


def update_doctor(db: Session, doctor_id: int, payload: DoctorUpdate) -> Doctor:
    doctor = get_doctor_or_404(db, doctor_id)
    update_data = payload.model_dump(exclude_unset=True)

    for field, value in update_data.items():
        setattr(doctor, field, value)

    db.commit()
    db.refresh(doctor)
    return doctor


def soft_delete_doctor(db: Session, doctor_id: int) -> Doctor:
    doctor = get_doctor_or_404(db, doctor_id)
    doctor.is_active = False
    db.commit()
    db.refresh(doctor)
    return doctor


def assign_patient_to_doctor(db: Session, doctor_id: int, patient_id: int) -> None:
    doctor = resolve_doctor_or_404(db, doctor_id)
    if not doctor.is_active:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail={"code": "DOCTOR_INACTIVE", "message": "Doctor is inactive"},
        )

    patient = db.query(Patient).filter(Patient.id == patient_id).first()
    if not patient:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail={"code": "PATIENT_NOT_FOUND", "message": "Patient not found"},
        )

    if patient.doctor_id == doctor.id:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail={"code": "PATIENT_ALREADY_ASSIGNED", "message": "Patient is already assigned to this doctor"},
        )

    if patient.doctor_id is not None and patient.doctor_id != doctor.id:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail={
                "code": "PATIENT_ALREADY_ASSIGNED",
                "message": "Patient is already assigned to another doctor",
            },
        )

    patient.doctor_id = doctor.id
    db.commit()


def get_doctor_patients(db: Session, doctor_id: int) -> list[Patient]:
    doctor = resolve_doctor_or_404(db, doctor_id)
    if not doctor.is_active:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail={"code": "DOCTOR_INACTIVE", "message": "Doctor is inactive"},
        )

    return (
        db.query(Patient)
        .filter(Patient.doctor_id == doctor.id)
        .order_by(Patient.id.asc())
        .all()
    )
