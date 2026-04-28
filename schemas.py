"""
schemas.py: Esquemas Pydantic para validación de entrada/salida de la API.

Pydantic garantiza que los datos que entran y salen de los endpoints
estén correctamente tipados y validados. Separa los modelos de BD (SQLAlchemy)
de los contratos de la API (Pydantic), siguiendo el principio de separación
de responsabilidades.
"""

from pydantic import BaseModel, Field, validator
from typing import List, Optional
from datetime import datetime
import re


# ═══════════════════════════════════════════════════════════════════════════════
# ETIQUETAS
# ═══════════════════════════════════════════════════════════════════════════════

class TagCreate(BaseModel):
    """Esquema para crear una nueva etiqueta."""
    name: str = Field(..., min_length=1, max_length=100, description="Nombre único de la etiqueta")
    color: str = Field("#6366f1", description="Color hexadecimal (ej: #3b82f6)")

    @validator("name")
    def normalize_name(cls, v):
        # Normalizar: minúsculas, sin espacios extremos, sin caracteres especiales
        v = v.strip().lower()
        if not re.match(r'^[a-záéíóúüñ0-9\s\-_]+$', v):
            raise ValueError("El nombre solo puede contener letras, números, guiones y espacios")
        return v

    @validator("color")
    def validate_color(cls, v):
        if not re.match(r'^#[0-9A-Fa-f]{6}$', v):
            raise ValueError("El color debe ser un hexadecimal válido (ej: #3b82f6)")
        return v


class TagResponse(BaseModel):
    """Esquema de respuesta para etiquetas."""
    id: int
    name: str
    color: str
    created_at: Optional[datetime]

    class Config:
        from_attributes = True  # Permite conversión desde objetos ORM


# ═══════════════════════════════════════════════════════════════════════════════
# DOCUMENTOS
# ═══════════════════════════════════════════════════════════════════════════════

class DocumentResponse(BaseModel):
    """
    Esquema de respuesta completo para un documento.
    Incluye lista de etiquetas asociadas y texto extraído.
    """
    id: int
    original_name: str
    file_type: str
    file_size: int
    ocr_status: str
    extracted_text: Optional[str] = ""
    auto_tags_json: Optional[str] = "[]"
    created_at: Optional[datetime]
    tags: List[TagResponse] = []

    class Config:
        from_attributes = True


# ═══════════════════════════════════════════════════════════════════════════════
# BÚSQUEDA
# ═══════════════════════════════════════════════════════════════════════════════

class SearchResult(BaseModel):
    """Resultado individual de búsqueda con metadatos de relevancia."""
    document_id: int
    original_name: str
    file_type: str
    score: float = Field(..., description="Relevancia calculada (0.0 - 1.0)")
    preview: str = Field(..., description="Fragmento del texto con contexto alrededor del término")
    match_count: int = Field(..., description="Número de veces que aparece el término en el documento")
    created_at: Optional[datetime]
    tags: List[TagResponse] = []


class SearchResponse(BaseModel):
    """Respuesta de la búsqueda: incluye query, total y lista de resultados."""
    query: str
    total: int
    results: List[SearchResult]
