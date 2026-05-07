from datetime import datetime

from pydantic import BaseModel, ConfigDict, EmailStr, Field


class DoctorCreate(BaseModel):
    name: str = Field(min_length=2, max_length=255)
    specialization: str = Field(min_length=2, max_length=255)
    email: EmailStr


class DoctorUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    name: str | None = Field(default=None, min_length=2, max_length=255)
    specialization: str | None = Field(default=None, min_length=2, max_length=255)
    is_active: bool | None = None


class DoctorResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str
    specialization: str
    email: EmailStr
    is_active: bool
    created_at: datetime | None
    updated_at: datetime | None
    created_by: int | None
    updated_by: int | None


class DoctorListMeta(BaseModel):
    total: int
    page: int
    limit: int


class DoctorListResponse(BaseModel):
    meta: DoctorListMeta
    data: list[DoctorResponse]
