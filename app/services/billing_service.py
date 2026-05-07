from datetime import date, datetime, time, timezone
from decimal import Decimal

from fastapi import HTTPException, status
from sqlalchemy import func
from sqlalchemy.exc import IntegrityError, SQLAlchemyError
from sqlalchemy.orm import Session

from app.models.appointment import Appointment, AppointmentStatus
from app.models.billing import Billing, PaymentStatus
from app.models.doctor import Doctor
from app.schemas.billing import BillingCreate, BillingUpdate
from app.services.doctor_service import get_doctor_or_404
from app.services.patient_service import get_patient_or_404


def _assert_doctor_active(doctor: Doctor) -> None:
    if not doctor.is_active:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail={"code": "DOCTOR_INACTIVE", "message": "Doctor is inactive"},
        )


def _calc_total(consultation_fee: Decimal, additional_charges: Decimal) -> Decimal:
    return (consultation_fee or Decimal("0.00")) + (additional_charges or Decimal("0.00"))


def _get_appointment_or_404(db: Session, appointment_id: int) -> Appointment:
    row = db.query(Appointment).filter(Appointment.id == appointment_id).first()
    if not row:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail={"code": "APPOINTMENT_NOT_FOUND", "message": "Appointment not found"},
        )
    return row


def _assert_appointment_matches(appointment: Appointment, doctor_id: int, patient_id: int) -> None:
    if appointment.doctor_id != doctor_id or appointment.patient_id != patient_id:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail={
                "code": "APPOINTMENT_MISMATCH",
                "message": "Appointment must belong to the same doctor and patient",
            },
        )
    if appointment.status == AppointmentStatus.CANCELLED:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail={"code": "APPOINTMENT_CANCELLED", "message": "Cannot bill a cancelled appointment"},
        )


def _assert_no_duplicate_billing_for_appointment(
    db: Session,
    *,
    appointment_id: int,
    exclude_billing_id: int | None,
) -> None:
    query = db.query(Billing).filter(Billing.appointment_id == appointment_id)
    if exclude_billing_id is not None:
        query = query.filter(Billing.id != exclude_billing_id)
    existing = query.first()
    if existing:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail={
                "code": "DUPLICATE_BILLING",
                "message": "Billing already exists for this appointment",
            },
        )


def _sync_appointment_status_from_billing(appointment: Appointment, payment_status: PaymentStatus) -> None:
    # Keep appointment lifecycle aligned with billing lifecycle.
    if payment_status == PaymentStatus.CANCELLED:
        appointment.status = AppointmentStatus.CANCELLED
    else:
        appointment.status = AppointmentStatus.COMPLETED


def _commit_or_raise(db: Session) -> None:
    try:
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail={
                "code": "BILLING_CONSTRAINT_VIOLATION",
                "message": "Database constraint violation while saving billing",
            },
        ) from exc
    except SQLAlchemyError as exc:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail={
                "code": "BILLING_PERSISTENCE_ERROR",
                "message": "Unable to persist billing changes at the moment",
            },
        ) from exc


def create_billing(db: Session, payload: BillingCreate) -> Billing:
    doctor = get_doctor_or_404(db, payload.doctor_id)
    _assert_doctor_active(doctor)
    get_patient_or_404(db, payload.patient_id)

    appointment: Appointment | None = None
    if payload.appointment_id is not None:
        appointment = _get_appointment_or_404(db, payload.appointment_id)
        _assert_appointment_matches(appointment, payload.doctor_id, payload.patient_id)
        _assert_no_duplicate_billing_for_appointment(db, appointment_id=payload.appointment_id, exclude_billing_id=None)

    total_amount = _calc_total(payload.consultation_fee, payload.additional_charges)
    row = Billing(
        patient_id=payload.patient_id,
        doctor_id=payload.doctor_id,
        appointment_id=payload.appointment_id,
        consultation_fee=payload.consultation_fee,
        additional_charges=payload.additional_charges,
        total_amount=total_amount,
        payment_status=payload.payment_status,
        payment_mode=payload.payment_mode,
        is_active=True,
    )
    db.add(row)
    if appointment is not None:
        _sync_appointment_status_from_billing(appointment, payload.payment_status)
    _commit_or_raise(db)
    db.refresh(row)
    return row


def get_billing_or_404(db: Session, billing_id: int) -> Billing:
    row = db.query(Billing).filter(Billing.id == billing_id).first()
    if not row:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail={"code": "BILLING_NOT_FOUND", "message": "Billing not found"},
        )
    return row


def update_billing(db: Session, billing_id: int, payload: BillingUpdate) -> Billing:
    row = get_billing_or_404(db, billing_id)
    data = payload.model_dump(exclude_unset=True)

    new_doctor_id = data.get("doctor_id", row.doctor_id)
    new_patient_id = data.get("patient_id", row.patient_id)
    new_appointment_id = data.get("appointment_id", row.appointment_id)

    doctor = get_doctor_or_404(db, new_doctor_id)
    _assert_doctor_active(doctor)
    get_patient_or_404(db, new_patient_id)

    appointment: Appointment | None = None
    if new_appointment_id is not None:
        appointment = _get_appointment_or_404(db, new_appointment_id)
        _assert_appointment_matches(appointment, new_doctor_id, new_patient_id)
        _assert_no_duplicate_billing_for_appointment(
            db,
            appointment_id=new_appointment_id,
            exclude_billing_id=row.id,
        )

    for field, value in data.items():
        setattr(row, field, value)

    # Always keep total consistent with the effective fees.
    effective_consultation_fee = data.get("consultation_fee", row.consultation_fee)
    effective_additional = data.get("additional_charges", row.additional_charges)
    row.total_amount = _calc_total(effective_consultation_fee, effective_additional)

    if appointment is not None:
        effective_payment_status = data.get("payment_status", row.payment_status)
        _sync_appointment_status_from_billing(appointment, effective_payment_status)

    _commit_or_raise(db)
    db.refresh(row)
    return row


def soft_delete_billing(db: Session, billing_id: int) -> Billing:
    row = get_billing_or_404(db, billing_id)
    row.is_active = False
    _commit_or_raise(db)
    db.refresh(row)
    return row


def _apply_billing_filters(
    query,
    *,
    payment_status: PaymentStatus | None = None,
    doctor_id: int | None = None,
    patient_id: int | None = None,
    from_date: date | None = None,
    to_date: date | None = None,
):
    if payment_status is not None:
        query = query.filter(Billing.payment_status == payment_status)
    if doctor_id is not None:
        query = query.filter(Billing.doctor_id == doctor_id)
    if patient_id is not None:
        query = query.filter(Billing.patient_id == patient_id)
    if from_date is not None:
        start_dt = datetime.combine(from_date, time.min, tzinfo=timezone.utc)
        query = query.filter(Billing.created_at >= start_dt)
    if to_date is not None:
        end_dt = datetime.combine(to_date, time.max, tzinfo=timezone.utc)
        query = query.filter(Billing.created_at <= end_dt)
    return query


def list_billings(
    db: Session,
    *,
    page: int = 1,
    limit: int = 10,
    payment_status: PaymentStatus | None = None,
    doctor_id: int | None = None,
    patient_id: int | None = None,
    from_date: date | None = None,
    to_date: date | None = None,
) -> tuple[int, list[Billing]]:
    query = db.query(Billing).filter(Billing.is_active.is_(True))
    query = _apply_billing_filters(
        query,
        payment_status=payment_status,
        doctor_id=doctor_id,
        patient_id=patient_id,
        from_date=from_date,
        to_date=to_date,
    )

    total = query.count()
    offset = (page - 1) * limit
    rows = query.order_by(Billing.id.asc()).offset(offset).limit(limit).all()
    return total, rows


def list_billings_for_patient(
    db: Session,
    patient_id: int,
    *,
    page: int = 1,
    limit: int = 10,
    payment_status: PaymentStatus | None = None,
    from_date: date | None = None,
    to_date: date | None = None,
) -> tuple[int, list[Billing]]:
    get_patient_or_404(db, patient_id)
    return list_billings(
        db,
        page=page,
        limit=limit,
        payment_status=payment_status,
        patient_id=patient_id,
        from_date=from_date,
        to_date=to_date,
    )


def list_billings_for_doctor(
    db: Session,
    doctor_id: int,
    *,
    page: int = 1,
    limit: int = 10,
    payment_status: PaymentStatus | None = None,
    from_date: date | None = None,
    to_date: date | None = None,
) -> tuple[int, list[Billing]]:
    get_doctor_or_404(db, doctor_id)
    return list_billings(
        db,
        page=page,
        limit=limit,
        payment_status=payment_status,
        doctor_id=doctor_id,
        from_date=from_date,
        to_date=to_date,
    )


def get_revenue_report(
    db: Session,
    *,
    doctor_id: int | None = None,
    patient_id: int | None = None,
    payment_status: PaymentStatus | None = PaymentStatus.PAID,
    from_date: date | None = None,
    to_date: date | None = None,
) -> tuple[Decimal, list[tuple[int, Decimal]], list[tuple[date, Decimal]]]:
    base_query = db.query(Billing).filter(Billing.is_active.is_(True))
    base_query = _apply_billing_filters(
        base_query,
        payment_status=payment_status,
        doctor_id=doctor_id,
        patient_id=patient_id,
        from_date=from_date,
        to_date=to_date,
    )

    grand_total = base_query.with_entities(func.coalesce(func.sum(Billing.total_amount), 0)).scalar() or Decimal("0")

    by_doctor = (
        base_query.with_entities(Billing.doctor_id, func.coalesce(func.sum(Billing.total_amount), 0))
        .group_by(Billing.doctor_id)
        .order_by(Billing.doctor_id.asc())
        .all()
    )

    by_day = (
        base_query.with_entities(func.date(Billing.created_at), func.coalesce(func.sum(Billing.total_amount), 0))
        .group_by(func.date(Billing.created_at))
        .order_by(func.date(Billing.created_at).asc())
        .all()
    )

    normalized_days: list[tuple[date, Decimal]] = []
    for day_value, total in by_day:
        parsed_day = date.fromisoformat(day_value) if isinstance(day_value, str) else day_value
        normalized_days.append((parsed_day, total))

    return grand_total, by_doctor, normalized_days

