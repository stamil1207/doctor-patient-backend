from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field, StringConstraints
from typing_extensions import Annotated

PhoneStr = Annotated[str, StringConstraints(pattern=r"^\+91\d{10}$")]


class PatientCreate(BaseModel):
    name: str = Field(min_length=2, max_length=255)
    age: int = Field(gt=0)
    phone: PhoneStr


class PatientPut(BaseModel):
    name: str = Field(min_length=2, max_length=255)
    age: int = Field(gt=0)
    phone: PhoneStr


class PatientPatch(BaseModel):
    name: str | None = Field(default=None, min_length=2, max_length=255)
    age: int | None = Field(default=None, gt=0)
    phone: PhoneStr | None = None


class PatientResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str
    age: int
    phone: PhoneStr
    doctor_id: int | None = None
    created_at: datetime | None
    updated_at: datetime | None
    created_by: int | None
    updated_by: int | None


class PatientListResponse(BaseModel):
    total: int
    page: int
    limit: int
    data: list[PatientResponse]
