"""
database.py: Configuración de la conexión a SQLite mediante SQLAlchemy.

Se usa un patrón de sesión por request (get_db como dependency injection),
lo que garantiza que cada request abra y cierre su propia sesión de BD.
"""

from sqlalchemy import create_engine
from sqlalchemy.ext.declarative import declarative_base
from sqlalchemy.orm import sessionmaker
import os

# ─── Ruta absoluta de la BD ───────────────────────────────────────────────────
# Se ubica en backend/docuflow.db para mantenerla fuera del código fuente
BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATABASE_URL = f"sqlite:///{os.path.join(BASE_DIR, 'docuflow.db')}"

# ─── Engine ───────────────────────────────────────────────────────────────────
# check_same_thread=False es necesario para SQLite con FastAPI (multi-thread)
engine = create_engine(
    DATABASE_URL,
    connect_args={"check_same_thread": False},
    echo=False,  # Cambiar a True para debug SQL
)

# ─── Session factory ─────────────────────────────────────────────────────────
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)

# ─── Base declarativa ────────────────────────────────────────────────────────
Base = declarative_base()


# ─── Dependency ──────────────────────────────────────────────────────────────
def get_db():
    """
    Generador que provee una sesión de BD por request.
    Garantiza el cierre de la sesión aunque ocurra una excepción.
    Uso: db: Session = Depends(get_db) en los endpoints FastAPI.
    """
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
