from fastapi import HTTPException, status
from sqlalchemy.orm import Session

from app.models.patient import Patient
from app.schemas.patient import PatientCreate, PatientPatch, PatientPut


def _normalize_legacy_phone(phone: str) -> str:
    # Backward compatibility for old rows stored as 10 digits before +91 rule.
    if phone.isdigit() and len(phone) == 10:
        return f"+91{phone}"
    return phone


def create_patient(db: Session, payload: PatientCreate) -> Patient:
    patient = Patient(
        name=payload.name,
        age=payload.age,
        phone=_normalize_legacy_phone(payload.phone),
    )
    db.add(patient)
    db.commit()
    db.refresh(patient)
    return patient


def list_patients(
    db: Session,
    *,
    page: int = 1,
    limit: int = 10,
    age_gt: int | None = None,
) -> tuple[int, list[Patient]]:
    offset = (page - 1) * limit
    query = db.query(Patient)
    if age_gt is not None:
        query = query.filter(Patient.age > age_gt)

    total = query.count()
    patients = query.order_by(Patient.id.asc()).offset(offset).limit(limit).all()
    has_updates = False
    for patient in patients:
        normalized_phone = _normalize_legacy_phone(patient.phone)
        if normalized_phone != patient.phone:
            patient.phone = normalized_phone
            has_updates = True
    if has_updates:
        db.commit()
    return total, patients


def get_patient_or_404(db: Session, patient_id: int) -> Patient:
    patient = db.query(Patient).filter(Patient.id == patient_id).first()
    if not patient:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail={"code": "PATIENT_NOT_FOUND", "message": "Patient not found"},
        )
    normalized_phone = _normalize_legacy_phone(patient.phone)
    if normalized_phone != patient.phone:
        patient.phone = normalized_phone
        db.commit()
        db.refresh(patient)
    return patient


def update_patient(db: Session, patient_id: int, payload: PatientPut) -> Patient:
    patient = get_patient_or_404(db, patient_id)
    patient.name = payload.name
    patient.age = payload.age
    patient.phone = _normalize_legacy_phone(payload.phone)
    db.commit()
    db.refresh(patient)
    return patient


def patch_patient(db: Session, patient_id: int, payload: PatientPatch) -> Patient:
    patient = get_patient_or_404(db, patient_id)
    update_data = payload.model_dump(exclude_unset=True)

    if "name" in update_data:
        patient.name = update_data["name"]
    if "age" in update_data:
        patient.age = update_data["age"]
    if "phone" in update_data and update_data["phone"] is not None:
        patient.phone = _normalize_legacy_phone(update_data["phone"])

    db.commit()
    db.refresh(patient)
    return patient


def delete_patient(db: Session, patient_id: int) -> None:
    patient = get_patient_or_404(db, patient_id)
    db.delete(patient)
    db.commit()
