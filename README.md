# DocPatient API

FastAPI backend for doctor, patient, appointment, and billing management with JWT auth, role-based access control, auditing, and revenue reports.

## Tech Stack

- FastAPI
- SQLAlchemy
- SQLite (`stackly.db`)
- Pydantic
- JWT (`python-jose`)

## Run Locally

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
uvicorn main:app --reload
```

Swagger:
- `http://127.0.0.1:8000/docs`
- `http://127.0.0.1:8000/openapi.json`

## Startup Behavior

On startup, the app:
1. Creates all DB tables from SQLAlchemy metadata.
2. Ensures audit columns exist for supported tables.
3. Seeds default admin (if missing):
   - Email: `tamil@gmail.com`
   - Password: `Test@123`

## API Base Path

All routes are mounted under:

`/api/v1`

## High-Level Flow

1. **Auth**
   - Login using `/auth/login`.
   - Use bearer token for protected routes.
2. **Doctor & Patient Setup**
   - Admin creates doctors and patients.
   - Admin assigns patients to doctors.
3. **Appointments**
   - Admin creates appointments.
   - Prevents overlapping scheduled appointments for same doctor.
4. **Billing**
   - Admin creates billing records (optional link to appointment).
   - Validates doctor/patient/appointment consistency.
   - Prevents duplicate billing for the same appointment.
   - Auto-calculates `total_amount`.
5. **Reports**
   - Admin can query revenue reports with date and entity filters.

## Roles and Access

- **Admin**
  - Full access across auth-protected modules.
- **Doctor**
  - Scoped read access to own patients/appointments/billings.
  - Cannot perform admin-only write operations.

## Main Modules

- `app/api/routers/auth.py` - register/login/me
- `app/api/routers/doctors.py` - doctor CRUD and doctor-scoped subresources
- `app/api/routers/patients.py` - patient CRUD and patient-scoped subresources
- `app/api/routers/appointments.py` - appointment CRUD/list filters
- `app/api/routers/billings.py` - billing CRUD/list filters
- `app/api/routers/reports.py` - revenue reports

## Data Integrity and Reliability

- DB-level constraints:
  - FK constraints (doctor, patient, appointment references)
  - Unique billing per appointment
  - Billing check constraints (non-negative amounts, total consistency)
- Service-level validation:
  - Doctor must be active where required
  - Appointment must match doctor and patient
  - Cancelled appointments cannot be billed
- Transaction safety:
  - Billing persistence and linked appointment status update commit together
  - Rollback and normalized error mapping on DB failures

## Auditing

Audit fields are supported on core entities:
- `created_at`, `updated_at`
- `created_by`, `updated_by`

`created_by`/`updated_by` are populated from JWT current user when available.

## Typical Developer Sequence

1. Login as admin via `/auth/login`.
2. Create doctor(s) via `/doctors`.
3. Create patient(s) via `/patients`.
4. Assign patient to doctor via `/doctors/{doctor_id}/patients/{patient_id}`.
5. Create appointment via `/appointments`.
6. Create billing via `/billings`.
7. Run report via `/reports/revenue`.

