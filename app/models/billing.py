from enum import Enum

from sqlalchemy import Boolean, CheckConstraint, Enum as SqlEnum, ForeignKey, Index, Numeric, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from app.db.session import Base
from app.models.audit import AuditMixin


class PaymentStatus(str, Enum):
    PENDING = "pending"
    PAID = "paid"
    CANCELLED = "cancelled"


class PaymentMode(str, Enum):
    CASH = "cash"
    CARD = "card"
    UPI = "upi"


class Billing(AuditMixin, Base):
    __tablename__ = "billings"
    __table_args__ = (
        UniqueConstraint("appointment_id", name="uq_billing_appointment_id"),
        Index("ix_billings_doctor_patient", "doctor_id", "patient_id"),
        CheckConstraint("consultation_fee >= 0", name="ck_billing_consultation_fee_non_negative"),
        CheckConstraint("additional_charges >= 0", name="ck_billing_additional_charges_non_negative"),
        CheckConstraint("total_amount >= 0", name="ck_billing_total_amount_non_negative"),
        CheckConstraint(
            "total_amount = consultation_fee + additional_charges",
            name="ck_billing_total_matches_components",
        ),
    )

    id: Mapped[int] = mapped_column(primary_key=True, index=True)
    patient_id: Mapped[int] = mapped_column(ForeignKey("patients.id", ondelete="CASCADE"), index=True, nullable=False)
    doctor_id: Mapped[int] = mapped_column(ForeignKey("doctors.id", ondelete="CASCADE"), index=True, nullable=False)
    appointment_id: Mapped[int | None] = mapped_column(
        ForeignKey("appointments.id", ondelete="SET NULL"),
        unique=True,
        index=True,
        nullable=True,
    )

    consultation_fee: Mapped[object] = mapped_column(Numeric(10, 2), nullable=False)
    additional_charges: Mapped[object] = mapped_column(Numeric(10, 2), nullable=False, default=0)
    total_amount: Mapped[object] = mapped_column(Numeric(10, 2), nullable=False)

    payment_status: Mapped[PaymentStatus] = mapped_column(
        SqlEnum(PaymentStatus, name="payment_status"),
        nullable=False,
        default=PaymentStatus.PENDING,
    )
    payment_mode: Mapped[PaymentMode] = mapped_column(
        SqlEnum(PaymentMode, name="payment_mode"),
        nullable=False,
        default=PaymentMode.CASH,
    )

    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False, index=True)

