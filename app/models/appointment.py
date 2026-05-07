from datetime import datetime, timedelta
from enum import Enum

from sqlalchemy import DateTime, Enum as SqlEnum, ForeignKey, Index
from sqlalchemy.orm import Mapped, mapped_column

from app.db.session import Base
from app.models.audit import AuditMixin

# Default slot length for overlap detection when only appointment_date (start) is stored.
DEFAULT_APPOINTMENT_SLOT_MINUTES = 30


class AppointmentStatus(str, Enum):
    SCHEDULED = "scheduled"
    COMPLETED = "completed"
    CANCELLED = "cancelled"


def appointment_slot_end(start: datetime) -> datetime:
    return start + timedelta(minutes=DEFAULT_APPOINTMENT_SLOT_MINUTES)


class Appointment(AuditMixin, Base):
    __tablename__ = "appointments"
    __table_args__ = (Index("ix_appointments_doctor_appointment_date", "doctor_id", "appointment_date"),)

    id: Mapped[int] = mapped_column(primary_key=True, index=True)
    doctor_id: Mapped[int] = mapped_column(ForeignKey("doctors.id", ondelete="CASCADE"), index=True, nullable=False)
    patient_id: Mapped[int] = mapped_column(ForeignKey("patients.id", ondelete="CASCADE"), index=True, nullable=False)
    appointment_date: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, index=True)
    status: Mapped[AppointmentStatus] = mapped_column(
        SqlEnum(AppointmentStatus, name="appointment_status"),
        nullable=False,
        default=AppointmentStatus.SCHEDULED,
    )
