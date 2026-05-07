from sqlalchemy import create_engine, inspect, text
from sqlalchemy.orm import DeclarativeBase, sessionmaker

from app.core.config import settings
from app.models.audit import register_audit_listeners


class Base(DeclarativeBase):
    pass


connect_args = {"check_same_thread": False} if settings.database_url.startswith("sqlite") else {}
engine = create_engine(settings.database_url, connect_args=connect_args)
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)
register_audit_listeners(SessionLocal)


def ensure_audit_columns() -> None:
    inspector = inspect(engine)
    audit_columns = {
        "created_at": "DATETIME",
        "updated_at": "DATETIME",
        "created_by": "INTEGER",
        "updated_by": "INTEGER",
    }
    tables = ("users", "doctors", "patients", "doctor_patients", "appointments", "billings")

    with engine.begin() as connection:
        for table_name in tables:
            if not inspector.has_table(table_name):
                continue
            existing_columns = {column["name"] for column in inspector.get_columns(table_name)}
            for column_name, column_type in audit_columns.items():
                if column_name in existing_columns:
                    continue
                connection.execute(text(f"ALTER TABLE {table_name} ADD COLUMN {column_name} {column_type}"))


def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
