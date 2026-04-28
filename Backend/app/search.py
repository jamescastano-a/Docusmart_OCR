"""
search.py: Motor de búsqueda textual con scoring de relevancia.

Implementa búsqueda por coincidencia de texto sobre el contenido extraído
por OCR. No requiere motor de búsqueda externo (Elasticsearch, Solr, etc.),
siendo autocontenido con SQLite y Python puro.

Algoritmo de relevancia (simplificado TF-inspired):
- match_count: frecuencia del término en el documento (cuantas más, mejor)
- score: normalizado entre 0.0 y 1.0 basado en frecuencia relativa
- preview: fragmento de 300 caracteres alrededor de la primera coincidencia

Limitaciones conocidas (documentadas para honestidad académica):
- Búsqueda exacta, no fuzzy (no tolera errores ortográficos)
- Sin stemming ni lematización (no conecta 'movilidad' con 'móvil')
- Escalabilidad limitada a volúmenes medianos (~10k documentos)

Para escalar: considerar FTS5 de SQLite, Meilisearch o Elasticsearch.
"""

import re
import logging
from typing import List

from sqlalchemy.orm import Session
from sqlalchemy import func

from . import models
from .schemas import SearchResult

logger = logging.getLogger(__name__)

# Tamaño del fragmento de preview (caracteres antes y después del match)
PREVIEW_CONTEXT_CHARS = 150
PREVIEW_MAX_LENGTH = 400


def search_documents(db: Session, query: str, limit: int = 10) -> List[SearchResult]:
    """
    Busca documentos cuyo texto extraído contenga el término de búsqueda.

    Proceso:
    1. Normalizar query (lowercase, sin caracteres especiales regex)
    2. Filtrar en BD todos los documentos que contengan el término (SQL LIKE)
    3. Para cada resultado, calcular score y extraer preview
    4. Ordenar por relevancia descendente

    Args:
        db: Sesión de SQLAlchemy
        query: Término de búsqueda (mínimo 2 caracteres)
        limit: Número máximo de resultados a retornar

    Returns:
        List[SearchResult]: Resultados ordenados por relevancia
    """
    if not query or len(query.strip()) < 2:
        return []

    query_clean = query.strip()

    # ─── Paso 1: Filtrado en BD (SQL LIKE - case-insensitive) ─────────────────
    # SQLite: LIKE es case-insensitive para ASCII. Para acentos usamos lower().
    candidates = (
        db.query(models.Document)
        .filter(
            func.lower(models.Document.extracted_text).contains(query_clean.lower())
        )
        .filter(models.Document.ocr_status == "success")
        .all()
    )

    logger.info(f"Búsqueda '{query_clean}': {len(candidates)} candidatos encontrados")

    if not candidates:
        return []

    # ─── Paso 2: Scoring y extracción de preview ──────────────────────────────
    results = []
    for doc in candidates:
        score, match_count, preview = _score_document(doc.extracted_text, query_clean)
        results.append(
            SearchResult(
                document_id=doc.id,
                original_name=doc.original_name,
                file_type=doc.file_type,
                score=score,
                preview=preview,
                match_count=match_count,
                created_at=doc.created_at,
                tags=doc.tags,
            )
        )

    # ─── Paso 3: Ordenar por score descendente y aplicar límite ───────────────
    results.sort(key=lambda r: r.score, reverse=True)
    return results[:limit]


# ═══════════════════════════════════════════════════════════════════════════════
# FUNCIONES DE SCORING
# ═══════════════════════════════════════════════════════════════════════════════

def _score_document(text: str, query: str) -> tuple:
    """
    Calcula relevancia de un documento dado un término de búsqueda.

    Retorna:
        Tuple[float, int, str]:
          - score (0.0-1.0): relevancia normalizada
          - match_count: cantidad de ocurrencias del término
          - preview: fragmento de texto con contexto alrededor del primer match
    """
    if not text:
        return 0.0, 0, ""

    text_lower = text.lower()
    query_lower = query.lower()

    # Contar ocurrencias (frecuencia bruta)
    match_count = text_lower.count(query_lower)

    if match_count == 0:
        return 0.0, 0, ""

    # Calcular score normalizado
    # Fórmula: log(1 + freq) / log(1 + max_freq) donde max_freq = 50 como límite práctico
    import math
    MAX_FREQ = 50
    score = math.log(1 + match_count) / math.log(1 + MAX_FREQ)
    score = min(score, 1.0)  # Clamp a 1.0

    # Extraer preview
    preview = _extract_preview(text, query_lower)

    return round(score, 4), match_count, preview


def _extract_preview(text: str, query_lower: str) -> str:
    """
    Extrae un fragmento de texto alrededor de la primera aparición del término.

    Estrategia:
    1. Encontrar posición de la primera coincidencia
    2. Expandir ventana de PREVIEW_CONTEXT_CHARS caracteres en cada dirección
    3. Ajustar al inicio/fin de palabra más cercano
    4. Añadir elipsis si el fragmento no empieza/termina en el extremo del texto
    5. Resaltar el término con marcadores **término**

    Args:
        text: Texto completo del documento
        query_lower: Término de búsqueda en minúsculas

    Returns:
        str: Fragmento de texto con contexto
    """
    text_lower = text.lower()
    pos = text_lower.find(query_lower)

    if pos == -1:
        # No debería ocurrir si se llegó aquí, pero por seguridad:
        return text[:PREVIEW_MAX_LENGTH] + ("..." if len(text) > PREVIEW_MAX_LENGTH else "")

    # Calcular ventana de contexto
    start = max(0, pos - PREVIEW_CONTEXT_CHARS)
    end = min(len(text), pos + len(query_lower) + PREVIEW_CONTEXT_CHARS)

    # Ajustar inicio al comienzo de la palabra más cercana
    if start > 0:
        space_pos = text.rfind(" ", 0, start + 20)
        if space_pos != -1:
            start = space_pos + 1

    # Ajustar fin al final de la palabra más cercana
    if end < len(text):
        space_pos = text.find(" ", end - 20)
        if space_pos != -1:
            end = space_pos

    fragment = text[start:end].strip()

    # Truncar si sigue siendo muy largo
    if len(fragment) > PREVIEW_MAX_LENGTH:
        fragment = fragment[:PREVIEW_MAX_LENGTH].rsplit(" ", 1)[0]

    # Añadir elipsis
    prefix = "..." if start > 0 else ""
    suffix = "..." if end < len(text) else ""

    preview = f"{prefix}{fragment}{suffix}"

    # Resaltar término (marcador para que el frontend pueda estilizarlo)
    # Usar marcador neutral que el JS puede convertir en <mark>
    highlighted = re.sub(
        re.escape(query_lower),
        lambda m: f"[[{m.group()}]]",
        preview,
        flags=re.IGNORECASE,
    )

    return highlighted
