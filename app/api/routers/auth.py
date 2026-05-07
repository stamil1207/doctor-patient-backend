from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.api.deps import get_current_user
from app.db.session import get_db
from app.models.doctor import Doctor
from app.models.user import User
from app.schemas.auth import AuthResponse, LoginRequest, RegisterRequest, TokenResponse, UserResponse
from app.services.auth_service import login_user, register_user

router = APIRouter(prefix="/auth", tags=["Auth"])


def _build_user_response(db: Session, user: User) -> UserResponse:
    doctor_id = None
    if user.role.value == "doctor":
        doctor = db.query(Doctor).filter(Doctor.email == user.email).first()
        if doctor:
            doctor_id = doctor.id
    return UserResponse(
        id=user.id,
        full_name=user.full_name,
        email=user.email,
        role=user.role,
        doctor_id=doctor_id,
        created_at=user.created_at,
        updated_at=user.updated_at,
        created_by=user.created_by,
        updated_by=user.updated_by,
    )


@router.post(
    "/register",
    response_model=AuthResponse,
    summary="Register user",
    description="Register a new user and immediately return an access token.",
)
def register(payload: RegisterRequest, db: Session = Depends(get_db)) -> AuthResponse:
    user, token = register_user(db, payload)
    return AuthResponse(user=_build_user_response(db, user), token=TokenResponse(access_token=token))


@router.post(
    "/login",
    response_model=AuthResponse,
    summary="Login user",
    description="Authenticate a user by email/password and return bearer token.",
)
def login(payload: LoginRequest, db: Session = Depends(get_db)) -> AuthResponse:
    user, token = login_user(db, payload)
    return AuthResponse(user=_build_user_response(db, user), token=TokenResponse(access_token=token))


@router.get("/me", response_model=UserResponse, summary="Current user profile")
def get_me(db: Session = Depends(get_db), current_user: User = Depends(get_current_user)) -> UserResponse:
    return _build_user_response(db, current_user)
