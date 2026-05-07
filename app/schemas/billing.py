from datetime import date, datetime
from decimal import Decimal

from pydantic import BaseModel, ConfigDict, Field

from app.models.billing import PaymentMode, PaymentStatus


class BillingCreate(BaseModel):
    patient_id: int = Field(gt=0, examples=[1])
    doctor_id: int = Field(gt=0, examples=[1])
    appointment_id: int | None = Field(default=None, gt=0, examples=[1])

    consultation_fee: Decimal = Field(ge=0, examples=["500.00"])
    additional_charges: Decimal = Field(default=Decimal("0.00"), ge=0, examples=["100.00"])

    payment_status: PaymentStatus = PaymentStatus.PENDING
    payment_mode: PaymentMode = PaymentMode.CASH

    model_config = ConfigDict(
        json_schema_extra={
            "example": {
                "patient_id": 1,
                "doctor_id": 1,
                "appointment_id": 1,
                "consultation_fee": "500.00",
                "additional_charges": "100.00",
                "payment_status": "paid",
                "payment_mode": "upi",
            }
        }
    )


class BillingUpdate(BaseModel):
    patient_id: int | None = Field(default=None, gt=0)
    doctor_id: int | None = Field(default=None, gt=0)
    appointment_id: int | None = Field(default=None, gt=0)

    consultation_fee: Decimal | None = Field(default=None, ge=0)
    additional_charges: Decimal | None = Field(default=None, ge=0)

    payment_status: PaymentStatus | None = None
    payment_mode: PaymentMode | None = None
    is_active: bool | None = None

    model_config = ConfigDict(
        extra="forbid",
        json_schema_extra={"example": {"payment_status": "paid", "payment_mode": "card"}},
    )


class BillingResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    billing_id: int = Field(validation_alias="id")
    patient_id: int
    doctor_id: int
    appointment_id: int | None

    consultation_fee: Decimal
    additional_charges: Decimal
    total_amount: Decimal

    payment_status: PaymentStatus
    payment_mode: PaymentMode
    is_active: bool

    created_at: datetime | None
    updated_at: datetime | None
    created_by: int | None
    updated_by: int | None


class BillingListMeta(BaseModel):
    total: int
    page: int
    limit: int


class BillingListResponse(BaseModel):
    meta: BillingListMeta
    data: list[BillingResponse]


class RevenueByDoctor(BaseModel):
    doctor_id: int
    total_revenue: Decimal


class RevenueByDay(BaseModel):
    date: date
    total_revenue: Decimal


class RevenueReportResponse(BaseModel):
    grand_total: Decimal
    totals_by_doctor: list[RevenueByDoctor]
    totals_by_day: list[RevenueByDay]

