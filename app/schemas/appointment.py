from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field

from app.models.appointment import AppointmentStatus


class AppointmentCreate(BaseModel):
    doctor_id: int = Field(gt=0, examples=[1])
    patient_id: int = Field(gt=0, examples=[1])
    appointment_date: datetime = Field(examples=["2026-05-07T10:30:00Z"])
    status: AppointmentStatus = AppointmentStatus.SCHEDULED

    model_config = ConfigDict(
        json_schema_extra={
            "example": {
                "doctor_id": 1,
                "patient_id": 1,
                "appointment_date": "2026-05-07T10:30:00Z",
                "status": "scheduled",
            }
        }
    )


class AppointmentUpdate(BaseModel):
    doctor_id: int | None = Field(default=None, gt=0)
    patient_id: int | None = Field(default=None, gt=0)
    appointment_date: datetime | None = None
    status: AppointmentStatus | None = None

    model_config = ConfigDict(
        extra="forbid",
        json_schema_extra={"example": {"status": "completed"}},
    )


class AppointmentResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    appointment_id: int = Field(validation_alias="id")
    doctor_id: int
    patient_id: int
    appointment_date: datetime
    status: AppointmentStatus
    created_at: datetime | None
    updated_at: datetime | None
    created_by: int | None
    updated_by: int | None


class AppointmentListMeta(BaseModel):
    total: int
    page: int
    limit: int


class AppointmentListResponse(BaseModel):
    meta: AppointmentListMeta
    data: list[AppointmentResponse]
