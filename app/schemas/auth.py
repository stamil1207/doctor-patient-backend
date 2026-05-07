from datetime import datetime

from pydantic import BaseModel, ConfigDict, EmailStr, Field, model_validator

from app.models.user import UserRole


class RegisterRequest(BaseModel):
    full_name: str = Field(min_length=2, max_length=255, examples=["Dr. Priya"])
    email: EmailStr = Field(examples=["priya@example.com"])
    password: str = Field(min_length=8, max_length=128, examples=["StrongPass@123"])
    role: UserRole = UserRole.DOCTOR
    specialization: str | None = Field(default=None, min_length=2, max_length=255, examples=["Cardiology"])

    model_config = ConfigDict(
        json_schema_extra={
            "example": {
                "full_name": "Dr. Priya",
                "email": "priya@example.com",
                "password": "StrongPass@123",
                "role": "doctor",
                "specialization": "Cardiology",
            }
        }
    )

    @model_validator(mode="after")
    def validate_specialization_for_doctor(self) -> "RegisterRequest":
        if self.role == UserRole.DOCTOR:
            if not self.specialization or not self.specialization.strip():
                raise ValueError("specialization is required when role is doctor")
            self.specialization = self.specialization.strip()
        elif self.specialization is not None and not self.specialization.strip():
            self.specialization = None
        return self


class LoginRequest(BaseModel):
    email: EmailStr = Field(examples=["tamil@gmail.com"])
    password: str = Field(min_length=8, max_length=128, examples=["Test@123"])

    model_config = ConfigDict(
        json_schema_extra={"example": {"email": "tamil@gmail.com", "password": "Test@123"}}
    )


class TokenResponse(BaseModel):
    access_token: str = Field(examples=["eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9..."])
    token_type: str = "bearer"


class UserResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    full_name: str
    email: EmailStr
    role: UserRole
    doctor_id: int | None = None
    created_at: datetime | None
    updated_at: datetime | None
    created_by: int | None
    updated_by: int | None


class AuthResponse(BaseModel):
    user: UserResponse
    token: TokenResponse
