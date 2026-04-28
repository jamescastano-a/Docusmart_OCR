"""
DocuFlow - Sistema de Gestión Documental con OCR
main.py: Punto de entrada principal de la API FastAPI
"""

from fastapi import FastAPI, UploadFile, File, HTTPException, Depends, Query
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from sqlalchemy.orm import Session
from typing import List, Optional
import os
import uuid
import shutil
import logging

from . import models, schemas, crud
from .database import engine, get_db
from .ocr import extract_text_from_file
from .search import search_documents

# ─── Logging ────────────────────────────────────────────────────────────────
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

# ─── Inicialización de BD ────────────────────────────────────────────────────
models.Base.metadata.create_all(bind=engine)

# ─── App FastAPI ─────────────────────────────────────────────────────────────
app = FastAPI(
    title="DocuFlow API",
    description="Sistema de Gestión Documental con OCR y Búsqueda de Texto",
    version="1.0.0",
    docs_url="/api/docs",
    redoc_url="/api/redoc",
)


@app.get("/")
def read_root():
    return {"message": "Bienvenido a Docusmart OCR API"}

# ─── CORS ────────────────────────────────────────────────────────────────────
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# ─── Directorio de almacenamiento ────────────────────────────────────────────
STORAGE_DIR = os.path.join(os.path.dirname(__file__), "..", "storage")
os.makedirs(STORAGE_DIR, exist_ok=True)

ALLOWED_EXTENSIONS = {".pdf", ".jpg", ".jpeg", ".png"}
MAX_FILE_SIZE_MB = 20


# ═══════════════════════════════════════════════════════════════════════════════
# DOCUMENTOS
# ═══════════════════════════════════════════════════════════════════════════════

@app.post("/api/documents/upload", response_model=schemas.DocumentResponse, tags=["Documentos"])
async def upload_document(
    file: UploadFile = File(...),
    db: Session = Depends(get_db),
):
    """
    Carga un documento (PDF, JPG, PNG), ejecuta OCR y lo almacena en la BD.

    - Valida extensión y tamaño del archivo
    - Guarda físicamente el archivo en /storage
    - Extrae texto mediante OCR (Tesseract)
    - Persiste metadatos y texto en SQLite
    - Sugiere etiquetas automáticamente basado en el contenido
    """
    # Validar extensión
    ext = os.path.splitext(file.filename)[1].lower()
    if ext not in ALLOWED_EXTENSIONS:
        raise HTTPException(
            status_code=400,
            detail=f"Tipo de archivo no permitido. Extensiones válidas: {', '.join(ALLOWED_EXTENSIONS)}"
        )

    # Leer contenido y validar tamaño
    content = await file.read()
    size_mb = len(content) / (1024 * 1024)
    if size_mb > MAX_FILE_SIZE_MB:
        raise HTTPException(
            status_code=400,
            detail=f"El archivo supera el límite de {MAX_FILE_SIZE_MB}MB. Tamaño actual: {size_mb:.2f}MB"
        )

    # Generar nombre único para evitar colisiones
    unique_name = f"{uuid.uuid4().hex}{ext}"
    file_path = os.path.join(STORAGE_DIR, unique_name)

    # Guardar archivo en disco
    try:
        with open(file_path, "wb") as f:
            f.write(content)
        logger.info(f"Archivo guardado: {unique_name}")
    except OSError as e:
        raise HTTPException(status_code=500, detail=f"Error al guardar el archivo: {str(e)}")

    # Ejecutar OCR
    extracted_text = ""
    ocr_status = "success"
    try:
        extracted_text = extract_text_from_file(file_path, ext)
        logger.info(f"OCR completado para {unique_name}: {len(extracted_text)} caracteres extraídos")
    except Exception as e:
        ocr_status = f"error: {str(e)}"
        logger.warning(f"OCR falló para {unique_name}: {e}")

    # Sugerir etiquetas automáticas
    auto_tags = _suggest_tags(extracted_text, file.filename)

    # Persistir en BD
    document = crud.create_document(
        db=db,
        original_name=file.filename,
        stored_name=unique_name,
        file_path=file_path,
        file_type=ext.lstrip("."),
        file_size=len(content),
        extracted_text=extracted_text,
        ocr_status=ocr_status,
        auto_tags=auto_tags,
    )

    return document


@app.get("/api/documents", response_model=List[schemas.DocumentResponse], tags=["Documentos"])
def list_documents(
    skip: int = Query(0, ge=0, description="Offset de paginación"),
    limit: int = Query(20, ge=1, le=100, description="Máximo de resultados"),
    db: Session = Depends(get_db),
):
    """Retorna la lista paginada de documentos almacenados."""
    return crud.get_documents(db, skip=skip, limit=limit)


@app.get("/api/documents/{doc_id}", response_model=schemas.DocumentResponse, tags=["Documentos"])
def get_document(doc_id: int, db: Session = Depends(get_db)):
    """Retorna los metadatos y texto de un documento específico."""
    doc = crud.get_document(db, doc_id)
    if not doc:
        raise HTTPException(status_code=404, detail="Documento no encontrado")
    return doc


@app.delete("/api/documents/{doc_id}", tags=["Documentos"])
def delete_document(doc_id: int, db: Session = Depends(get_db)):
    """Elimina un documento de la BD y del sistema de archivos."""
    doc = crud.get_document(db, doc_id)
    if not doc:
        raise HTTPException(status_code=404, detail="Documento no encontrado")

    # Eliminar archivo físico
    if os.path.exists(doc.file_path):
        os.remove(doc.file_path)

    crud.delete_document(db, doc_id)
    return {"message": f"Documento '{doc.original_name}' eliminado correctamente"}


# ═══════════════════════════════════════════════════════════════════════════════
# BÚSQUEDA
# ═══════════════════════════════════════════════════════════════════════════════

@app.get("/api/search", response_model=schemas.SearchResponse, tags=["Búsqueda"])
def search(
    q: str = Query(..., min_length=2, description="Término de búsqueda"),
    limit: int = Query(10, ge=1, le=50, description="Máximo de resultados"),
    db: Session = Depends(get_db),
):
    """
    Busca documentos por contenido textual.

    Retorna resultados con:
    - Nombre del archivo original
    - Fragmento relevante (preview de contexto)
    - Score de relevancia (frecuencia de aparición del término)
    - Metadatos del documento
    """
    results = search_documents(db=db, query=q, limit=limit)
    return {"query": q, "total": len(results), "results": results}


# ═══════════════════════════════════════════════════════════════════════════════
# ETIQUETAS
# ═══════════════════════════════════════════════════════════════════════════════

@app.post("/api/tags", response_model=schemas.TagResponse, tags=["Etiquetas"])
def create_tag(tag: schemas.TagCreate, db: Session = Depends(get_db)):
    """Crea una nueva etiqueta. El nombre debe ser único."""
    existing = crud.get_tag_by_name(db, tag.name)
    if existing:
        raise HTTPException(status_code=400, detail=f"La etiqueta '{tag.name}' ya existe")
    return crud.create_tag(db, tag.name, tag.color)


@app.get("/api/tags", response_model=List[schemas.TagResponse], tags=["Etiquetas"])
def list_tags(db: Session = Depends(get_db)):
    """Lista todas las etiquetas disponibles."""
    return crud.get_tags(db)


@app.delete("/api/tags/{tag_id}", tags=["Etiquetas"])
def delete_tag(tag_id: int, db: Session = Depends(get_db)):
    """Elimina una etiqueta. La relación con documentos se elimina automáticamente."""
    tag = crud.get_tag(db, tag_id)
    if not tag:
        raise HTTPException(status_code=404, detail="Etiqueta no encontrada")
    crud.delete_tag(db, tag_id)
    return {"message": f"Etiqueta '{tag.name}' eliminada"}


@app.post("/api/documents/{doc_id}/tags/{tag_id}", tags=["Etiquetas"])
def assign_tag(doc_id: int, tag_id: int, db: Session = Depends(get_db)):
    """Asocia una etiqueta a un documento (relación muchos a muchos)."""
    doc = crud.get_document(db, doc_id)
    if not doc:
        raise HTTPException(status_code=404, detail="Documento no encontrado")
    tag = crud.get_tag(db, tag_id)
    if not tag:
        raise HTTPException(status_code=404, detail="Etiqueta no encontrada")

    if tag in doc.tags:
        raise HTTPException(status_code=400, detail="La etiqueta ya está asignada a este documento")

    crud.assign_tag_to_document(db, doc, tag)
    return {"message": f"Etiqueta '{tag.name}' asignada al documento '{doc.original_name}'"}


@app.delete("/api/documents/{doc_id}/tags/{tag_id}", tags=["Etiquetas"])
def remove_tag(doc_id: int, tag_id: int, db: Session = Depends(get_db)):
    """Desasocia una etiqueta de un documento."""
    doc = crud.get_document(db, doc_id)
    if not doc:
        raise HTTPException(status_code=404, detail="Documento no encontrado")
    tag = crud.get_tag(db, tag_id)
    if not tag:
        raise HTTPException(status_code=404, detail="Etiqueta no encontrada")

    crud.remove_tag_from_document(db, doc, tag)
    return {"message": f"Etiqueta '{tag.name}' removida del documento '{doc.original_name}'"}


@app.get("/api/tags/{tag_id}/documents", response_model=List[schemas.DocumentResponse], tags=["Etiquetas"])
def documents_by_tag(tag_id: int, db: Session = Depends(get_db)):
    """Retorna todos los documentos asociados a una etiqueta específica."""
    tag = crud.get_tag(db, tag_id)
    if not tag:
        raise HTTPException(status_code=404, detail="Etiqueta no encontrada")
    return tag.documents


# ═══════════════════════════════════════════════════════════════════════════════
# ESTADÍSTICAS
# ═══════════════════════════════════════════════════════════════════════════════

@app.get("/api/stats", tags=["Sistema"])
def get_stats(db: Session = Depends(get_db)):
    """Retorna estadísticas generales del sistema."""
    return crud.get_stats(db)


# ═══════════════════════════════════════════════════════════════════════════════
# UTILIDADES INTERNAS
# ═══════════════════════════════════════════════════════════════════════════════

def _suggest_tags(text: str, filename: str) -> List[str]:
    """
    Sugiere etiquetas automáticas basadas en el contenido del texto y el nombre del archivo.
    Implementación basada en palabras clave por dominio.
    """
    if not text:
        return []

    text_lower = text.lower()
    suggestions = []

    keyword_map = {
        "factura": ["finanzas", "facturación"],
        "contrato": ["legal", "contratos"],
        "informe": ["reportes"],
        "reporte": ["reportes"],
        "acta": ["actas", "reuniones"],
        "resolución": ["legal", "normativa"],
        "decreto": ["normativa", "legal"],
        "manual": ["manuales", "documentación"],
        "política": ["normativa"],
        "presupuesto": ["finanzas"],
        "tráfico": ["movilidad", "tráfico"],
        "vehículo": ["movilidad"],
        "semáforo": ["movilidad", "infraestructura"],
        "sensor": ["tecnología", "infraestructura"],
    }

    for keyword, tags in keyword_map.items():
        if keyword in text_lower:
            suggestions.extend(tags)

    # Detectar por extensión en nombre de archivo
    if filename.endswith(".pdf"):
        suggestions.append("pdf")

    # Deduplicar manteniendo orden
    seen = set()
    unique = []
    for tag in suggestions:
        if tag not in seen:
            seen.add(tag)
            unique.append(tag)

    return unique[:5]  # máximo 5 sugerencias
