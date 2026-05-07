from fastapi import HTTPException, status
from sqlalchemy.orm import Session

from app.core.security import create_access_token, hash_password, verify_password
from app.models.doctor import Doctor
from app.models.user import User, UserRole
from app.schemas.auth import LoginRequest, RegisterRequest


def get_user_by_email(db: Session, email: str) -> User | None:
    return db.query(User).filter(User.email == email).first()


def register_user(db: Session, payload: RegisterRequest) -> tuple[User, str]:
    existing_user = get_user_by_email(db, payload.email)
    if existing_user:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Email is already registered",
        )

    user = User(
        full_name=payload.full_name,
        email=payload.email,
        hashed_password=hash_password(payload.password),
        role=payload.role,
    )
    db.add(user)
    if payload.role.value == "doctor":
        doctor = db.query(Doctor).filter(Doctor.email == payload.email).first()
        if doctor:
            doctor.name = payload.full_name
            doctor.specialization = payload.specialization or doctor.specialization
            doctor.is_active = True
        else:
            db.add(
                Doctor(
                    name=payload.full_name,
                    specialization=payload.specialization or "",
                    email=payload.email,
                )
            )

    db.commit()
    db.refresh(user)
    token = create_access_token(subject=user.email, role=user.role.value)
    return user, token


def login_user(db: Session, payload: LoginRequest) -> tuple[User, str]:
    user = get_user_by_email(db, payload.email)
    if not user or not verify_password(payload.password, user.hashed_password):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid email or password",
        )
    token = create_access_token(subject=user.email, role=user.role.value)
    return user, token


def seed_default_admin(
    db: Session,
    *,
    email: str = "tamil@gmail.com",
    password: str = "Test@123",
    full_name: str = "Default Admin",
) -> None:
    existing_user = get_user_by_email(db, email)
    if existing_user:
        if existing_user.role != UserRole.ADMIN:
            existing_user.role = UserRole.ADMIN
            db.commit()
        return

    admin_user = User(
        full_name=full_name,
        email=email,
        hashed_password=hash_password(password),
        role=UserRole.ADMIN,
    )
    db.add(admin_user)
    db.commit()
