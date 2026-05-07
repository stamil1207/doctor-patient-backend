from datetime import datetime, timezone

from fastapi import HTTPException, status
from sqlalchemy.orm import Session

from app.models.appointment import (
    DEFAULT_APPOINTMENT_SLOT_MINUTES,
    Appointment,
    AppointmentStatus,
    appointment_slot_end,
)
from app.models.doctor import Doctor
from app.models.patient import Patient
from app.schemas.appointment import AppointmentCreate, AppointmentUpdate
from app.services.doctor_service import get_doctor_or_404
from app.services.patient_service import get_patient_or_404


def _intervals_overlap(
    a_start: object,
    a_end: object,
    b_start: object,
    b_end: object,
) -> bool:
    return a_start < b_end and b_start < a_end


def _as_utc(dt: datetime) -> datetime:
    # SQLite often returns naive datetimes even when stored with tz.
    # Treat naive values as UTC to allow safe comparisons.
    if dt.tzinfo is None:
        return dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc)


def _assert_doctor_active(doctor: Doctor) -> None:
    if not doctor.is_active:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail={"code": "DOCTOR_INACTIVE", "message": "Doctor is inactive"},
        )


def _find_overlapping_scheduled(
    db: Session,
    *,
    doctor_id: int,
    start: object,
    exclude_appointment_id: int | None,
) -> Appointment | None:
    if not isinstance(start, datetime):
        return None
    start_utc = _as_utc(start)
    slot_end_utc = appointment_slot_end(start_utc)
    candidates = (
        db.query(Appointment)
        .filter(
            Appointment.doctor_id == doctor_id,
            Appointment.status == AppointmentStatus.SCHEDULED,
        )
        .all()
    )
    for apt in candidates:
        if exclude_appointment_id is not None and apt.id == exclude_appointment_id:
            continue
        other_start = _as_utc(apt.appointment_date)
        other_end = appointment_slot_end(other_start)
        if _intervals_overlap(start_utc, slot_end_utc, other_start, other_end):
            return apt
    return None


def create_appointment(db: Session, payload: AppointmentCreate) -> Appointment:
    doctor = get_doctor_or_404(db, payload.doctor_id)
    _assert_doctor_active(doctor)
    get_patient_or_404(db, payload.patient_id)

    if payload.status == AppointmentStatus.SCHEDULED:
        conflict = _find_overlapping_scheduled(
            db,
            doctor_id=payload.doctor_id,
            start=payload.appointment_date,
            exclude_appointment_id=None,
        )
        if conflict:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail={
                    "code": "APPOINTMENT_OVERLAP",
                    "message": (
                        f"This doctor already has a scheduled appointment overlapping this time "
                        f"(slot length {DEFAULT_APPOINTMENT_SLOT_MINUTES} minutes)."
                    ),
                },
            )

    row = Appointment(
        doctor_id=payload.doctor_id,
        patient_id=payload.patient_id,
        appointment_date=payload.appointment_date,
        status=payload.status,
    )
    db.add(row)
    db.commit()
    db.refresh(row)
    return row


def get_appointment_or_404(db: Session, appointment_id: int) -> Appointment:
    row = db.query(Appointment).filter(Appointment.id == appointment_id).first()
    if not row:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail={"code": "APPOINTMENT_NOT_FOUND", "message": "Appointment not found"},
        )
    return row


def update_appointment(db: Session, appointment_id: int, payload: AppointmentUpdate) -> Appointment:
    row = get_appointment_or_404(db, appointment_id)
    data = payload.model_dump(exclude_unset=True)

    new_doctor_id = data.get("doctor_id", row.doctor_id)
    new_patient_id = data.get("patient_id", row.patient_id)
    new_date = data.get("appointment_date", row.appointment_date)
    new_status = data.get("status", row.status)

    doctor = get_doctor_or_404(db, new_doctor_id)
    _assert_doctor_active(doctor)
    get_patient_or_404(db, new_patient_id)

    if new_status == AppointmentStatus.SCHEDULED:
        conflict = _find_overlapping_scheduled(
            db,
            doctor_id=new_doctor_id,
            start=new_date,
            exclude_appointment_id=row.id,
        )
        if conflict:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail={
                    "code": "APPOINTMENT_OVERLAP",
                    "message": (
                        f"This doctor already has a scheduled appointment overlapping this time "
                        f"(slot length {DEFAULT_APPOINTMENT_SLOT_MINUTES} minutes)."
                    ),
                },
            )

    for field, value in data.items():
        setattr(row, field, value)

    db.commit()
    db.refresh(row)
    return row


def delete_appointment(db: Session, appointment_id: int) -> None:
    row = get_appointment_or_404(db, appointment_id)
    db.delete(row)
    db.commit()


def list_appointments_for_doctor(db: Session, doctor_id: int) -> list[Appointment]:
    get_doctor_or_404(db, doctor_id)
    return (
        db.query(Appointment)
        .filter(Appointment.doctor_id == doctor_id)
        .order_by(Appointment.appointment_date.asc())
        .all()
    )


def list_appointments_for_patient(db: Session, patient_id: int) -> list[Appointment]:
    get_patient_or_404(db, patient_id)
    return (
        db.query(Appointment)
        .filter(Appointment.patient_id == patient_id)
        .order_by(Appointment.appointment_date.asc())
        .all()
    )


def list_all_appointments(
    db: Session,
    *,
    page: int = 1,
    limit: int = 10,
    doctor_id: int | None = None,
    patient_id: int | None = None,
    status: AppointmentStatus | None = None,
) -> tuple[int, list[Appointment]]:
    query = db.query(Appointment)
    if doctor_id is not None:
        query = query.filter(Appointment.doctor_id == doctor_id)
    if patient_id is not None:
        query = query.filter(Appointment.patient_id == patient_id)
    if status is not None:
        query = query.filter(Appointment.status == status)

    total = query.count()
    offset = (page - 1) * limit
    rows = query.order_by(Appointment.appointment_date.asc()).offset(offset).limit(limit).all()
    return total, rows
