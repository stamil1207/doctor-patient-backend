"""
Import all SQLAlchemy model modules so `Base.metadata.create_all()` sees every table.

Keep this out of `app.models.__init__` to avoid circular imports during startup.
"""

from app.models import appointment  # noqa: F401
from app.models import billing  # noqa: F401
from app.models import doctor  # noqa: F401
from app.models import doctor_patient  # noqa: F401
from app.models import patient  # noqa: F401
from app.models import user  # noqa: F401

