"""
crud.py: Capa de acceso a datos (CRUD - Create, Read, Update, Delete).

Centraliza todas las operaciones de base de datos, desacoplando
la lógica de negocio (endpoints) de la capa de persistencia.
Cada función recibe una sesión de BD como parámetro (inyección de dependencias).
"""

import json
from typing import List, Optional
from sqlalchemy.orm import Session
from sqlalchemy import func

from . import models


# ═══════════════════════════════════════════════════════════════════════════════
# DOCUMENTOS
# ═══════════════════════════════════════════════════════════════════════════════

def create_document(
    db: Session,
    original_name: str,
    stored_name: str,
    file_path: str,
    file_type: str,
    file_size: int,
    extracted_text: str,
    ocr_status: str,
    auto_tags: List[str],
) -> models.Document:
    """
    Crea y persiste un nuevo documento en la BD.
    Los auto_tags se serializan como JSON string (SQLite no tiene tipo array nativo).
    """
    doc = models.Document(
        original_name=original_name,
        stored_name=stored_name,
        file_path=file_path,
        file_type=file_type,
        file_size=file_size,
        extracted_text=extracted_text,
        ocr_status=ocr_status,
        auto_tags_json=json.dumps(auto_tags, ensure_ascii=False),
    )
    db.add(doc)
    db.commit()
    db.refresh(doc)
    return doc


def get_document(db: Session, doc_id: int) -> Optional[models.Document]:
    """Busca un documento por su ID primario."""
    return db.query(models.Document).filter(models.Document.id == doc_id).first()


def get_documents(db: Session, skip: int = 0, limit: int = 20) -> List[models.Document]:
    """Retorna documentos ordenados por fecha de creación descendente."""
    return (
        db.query(models.Document)
        .order_by(models.Document.created_at.desc())
        .offset(skip)
        .limit(limit)
        .all()
    )


def delete_document(db: Session, doc_id: int) -> None:
    """Elimina un documento. Las filas de document_tags se eliminan en cascada."""
    doc = db.query(models.Document).filter(models.Document.id == doc_id).first()
    if doc:
        db.delete(doc)
        db.commit()


# ═══════════════════════════════════════════════════════════════════════════════
# ETIQUETAS
# ═══════════════════════════════════════════════════════════════════════════════

def create_tag(db: Session, name: str, color: str = "#6366f1") -> models.Tag:
    """Crea una nueva etiqueta con nombre y color."""
    tag = models.Tag(name=name, color=color)
    db.add(tag)
    db.commit()
    db.refresh(tag)
    return tag


def get_tag(db: Session, tag_id: int) -> Optional[models.Tag]:
    """Busca una etiqueta por ID."""
    return db.query(models.Tag).filter(models.Tag.id == tag_id).first()


def get_tag_by_name(db: Session, name: str) -> Optional[models.Tag]:
    """Busca una etiqueta por nombre (case-insensitive)."""
    return db.query(models.Tag).filter(func.lower(models.Tag.name) == name.lower()).first()


def get_tags(db: Session) -> List[models.Tag]:
    """Lista todas las etiquetas ordenadas alfabéticamente."""
    return db.query(models.Tag).order_by(models.Tag.name).all()


def delete_tag(db: Session, tag_id: int) -> None:
    """
    Elimina una etiqueta.
    Las filas de document_tags se eliminan en cascada automáticamente
    gracias al ondelete='CASCADE' definido en el modelo.
    """
    tag = db.query(models.Tag).filter(models.Tag.id == tag_id).first()
    if tag:
        db.delete(tag)
        db.commit()


def assign_tag_to_document(db: Session, document: models.Document, tag: models.Tag) -> None:
    """Asocia una etiqueta a un documento (relación muchos-a-muchos)."""
    document.tags.append(tag)
    db.commit()


def remove_tag_from_document(db: Session, document: models.Document, tag: models.Tag) -> None:
    """Desasocia una etiqueta de un documento."""
    if tag in document.tags:
        document.tags.remove(tag)
        db.commit()


# ═══════════════════════════════════════════════════════════════════════════════
# ESTADÍSTICAS
# ═══════════════════════════════════════════════════════════════════════════════

def get_stats(db: Session) -> dict:
    """Retorna métricas generales del sistema para el dashboard."""
    total_docs = db.query(func.count(models.Document.id)).scalar()
    total_tags = db.query(func.count(models.Tag.id)).scalar()
    total_size = db.query(func.sum(models.Document.file_size)).scalar() or 0
    ocr_success = db.query(func.count(models.Document.id)).filter(
        models.Document.ocr_status == "success"
    ).scalar()

    # Distribución por tipo de archivo
    type_dist = (
        db.query(models.Document.file_type, func.count(models.Document.id))
        .group_by(models.Document.file_type)
        .all()
    )

    return {
        "total_documents": total_docs,
        "total_tags": total_tags,
        "total_size_bytes": total_size,
        "total_size_mb": round(total_size / (1024 * 1024), 2),
        "ocr_success_count": ocr_success,
        "ocr_success_rate": round((ocr_success / total_docs * 100) if total_docs > 0 else 0, 1),
        "file_type_distribution": {ft: count for ft, count in type_dist},
    }
