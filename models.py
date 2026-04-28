"""
models.py: Modelos ORM de SQLAlchemy.

Define las tablas de la base de datos:
  - Document: metadatos y texto extraído de cada archivo
  - Tag: etiquetas del sistema
  - document_tags: tabla de asociación muchos-a-muchos (Document <-> Tag)

La relación muchos-a-muchos se implementa con una tabla intermedia secundaria
(association table pattern), que SQLAlchemy gestiona automáticamente.
"""

from sqlalchemy import (
    Column, Integer, String, Text, DateTime, BigInteger,
    Table, ForeignKey
)
from sqlalchemy.orm import relationship
from sqlalchemy.sql import func

from .database import Base


# ─── Tabla de asociación (muchos-a-muchos) ───────────────────────────────────
document_tags = Table(
    "document_tags",
    Base.metadata,
    Column("document_id", Integer, ForeignKey("documents.id", ondelete="CASCADE"), primary_key=True),
    Column("tag_id", Integer, ForeignKey("tags.id", ondelete="CASCADE"), primary_key=True),
)


# ─── Modelo: Documento ───────────────────────────────────────────────────────
class Document(Base):
    """
    Representa un documento cargado al sistema.

    Campos clave:
    - original_name: nombre original del archivo subido por el usuario
    - stored_name: nombre UUID generado para evitar colisiones en disco
    - file_path: ruta absoluta en el servidor
    - extracted_text: texto completo resultado del OCR (puede ser vacío si OCR falla)
    - ocr_status: 'success' o mensaje de error del proceso OCR
    - auto_tags: etiquetas sugeridas automáticamente (guardadas como JSON string)
    """
    __tablename__ = "documents"

    id = Column(Integer, primary_key=True, index=True)
    original_name = Column(String(255), nullable=False)
    stored_name = Column(String(255), unique=True, nullable=False)
    file_path = Column(String(512), nullable=False)
    file_type = Column(String(10), nullable=False)           # pdf, jpg, png
    file_size = Column(BigInteger, default=0)                # bytes
    extracted_text = Column(Text, default="")
    ocr_status = Column(String(50), default="pending")       # success | error:...
    auto_tags_json = Column(Text, default="[]")              # JSON array de strings
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    updated_at = Column(DateTime(timezone=True), onupdate=func.now())

    # Relación muchos-a-muchos con Tag
    tags = relationship("Tag", secondary=document_tags, back_populates="documents")

    def __repr__(self):
        return f"<Document id={self.id} name='{self.original_name}' type='{self.file_type}'>"


# ─── Modelo: Etiqueta ─────────────────────────────────────────────────────────
class Tag(Base):
    """
    Etiqueta para clasificar documentos.

    - name: identificador único de la etiqueta (ej: 'facturación', 'legal')
    - color: color hexadecimal para la UI (ej: '#3b82f6')
    """
    __tablename__ = "tags"

    id = Column(Integer, primary_key=True, index=True)
    name = Column(String(100), unique=True, nullable=False, index=True)
    color = Column(String(7), default="#6366f1")             # hex color
    created_at = Column(DateTime(timezone=True), server_default=func.now())

    # Relación inversa con Document
    documents = relationship("Document", secondary=document_tags, back_populates="tags")

    def __repr__(self):
        return f"<Tag id={self.id} name='{self.name}'>"
