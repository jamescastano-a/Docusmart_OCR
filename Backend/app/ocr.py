"""
ocr.py: Módulo de extracción de texto mediante OCR (Tesseract).

Responsabilidades:
1. Detectar el tipo de archivo (PDF o imagen)
2. Convertir PDF a imágenes si es necesario (pdf2image / poppler)
3. Ejecutar Tesseract OCR sobre cada imagen
4. Retornar el texto consolidado
5. Manejar errores de archivos corruptos o ilegibles

Dependencias del sistema (deben estar instaladas):
- tesseract-ocr: sudo apt install tesseract-ocr tesseract-ocr-spa
- poppler-utils: sudo apt install poppler-utils  (para pdf2image)
"""

import os
import logging
from typing import List

import pytesseract
from PIL import Image

logger = logging.getLogger(__name__)

# ─── Configuración de Tesseract ───────────────────────────────────────────────
# Idiomas habilitados: español + inglés (instalar paquetes de idioma en el SO)
# sudo apt install tesseract-ocr-spa
TESSERACT_LANG = "spa+eng"

# Configuración de Tesseract para optimizar calidad
# --oem 3: Motor LSTM (más preciso)
# --psm 3: Detección automática de orientación y tipo de página
TESSERACT_CONFIG = "--oem 3 --psm 3"


# ═══════════════════════════════════════════════════════════════════════════════
# FUNCIÓN PRINCIPAL
# ═══════════════════════════════════════════════════════════════════════════════

def extract_text_from_file(file_path: str, extension: str) -> str:
    """
    Punto de entrada del módulo OCR.
    Despacha al procesador correcto según la extensión del archivo.

    Args:
        file_path: Ruta absoluta al archivo en disco
        extension: Extensión del archivo (.pdf, .jpg, .jpeg, .png)

    Returns:
        str: Texto extraído completo. String vacío si no se pudo extraer.

    Raises:
        ValueError: Si el tipo de archivo no es soportado
        RuntimeError: Si el archivo está corrupto o es ilegible
    """
    ext = extension.lower().lstrip(".")

    if ext == "pdf":
        return _extract_from_pdf(file_path)
    elif ext in ("jpg", "jpeg", "png"):
        return _extract_from_image(file_path)
    else:
        raise ValueError(f"Tipo de archivo no soportado para OCR: {extension}")


# ═══════════════════════════════════════════════════════════════════════════════
# PROCESAMIENTO DE IMÁGENES
# ═══════════════════════════════════════════════════════════════════════════════

def _extract_from_image(file_path: str) -> str:
    """
    Extrae texto de una imagen JPG o PNG usando Tesseract.

    Proceso:
    1. Abrir imagen con Pillow (PIL)
    2. Convertir a escala de grises para mejorar precisión OCR
    3. Ejecutar pytesseract con configuración optimizada
    4. Limpiar y retornar texto

    Args:
        file_path: Ruta a la imagen

    Returns:
        str: Texto extraído

    Raises:
        RuntimeError: Si la imagen no se puede abrir o procesar
    """
    try:
        with Image.open(file_path) as img:
            # Convertir a RGB si la imagen tiene canal alfa (RGBA) o es paletizada
            if img.mode not in ("RGB", "L"):
                img = img.convert("RGB")

            # Preprocesamiento: escala de grises mejora la precisión del OCR
            img_gray = img.convert("L")

            text = pytesseract.image_to_string(
                img_gray,
                lang=TESSERACT_LANG,
                config=TESSERACT_CONFIG,
            )

        return _clean_text(text)

    except Exception as e:
        logger.error(f"Error procesando imagen {file_path}: {e}")
        raise RuntimeError(f"No se pudo procesar la imagen: {str(e)}")


# ═══════════════════════════════════════════════════════════════════════════════
# PROCESAMIENTO DE PDFs
# ═══════════════════════════════════════════════════════════════════════════════

def _extract_from_pdf(file_path: str) -> str:
    """
    Extrae texto de un PDF mediante dos estrategias:

    Estrategia 1 (preferida): Extracción directa con PyMuPDF (fitz)
      - Funciona para PDFs con texto incrustado (PDFs digitales)
      - Mucho más rápido que OCR
      - Sin pérdida de calidad

    Estrategia 2 (fallback): Conversión a imágenes + OCR
      - Funciona para PDFs escaneados (imágenes incrustadas)
      - Usa pdf2image (poppler) para rasterizar páginas
      - Aplica Tesseract a cada página rasterizada

    Args:
        file_path: Ruta al PDF

    Returns:
        str: Texto extraído de todas las páginas

    Raises:
        RuntimeError: Si el PDF está corrupto o no se puede procesar
    """
    # Intentar primero extracción directa (PDFs digitales)
    text = _try_direct_pdf_extraction(file_path)
    if text and len(text.strip()) > 50:
        logger.info(f"PDF extraído directamente (texto incrustado): {len(text)} chars")
        return text

    # Fallback: OCR sobre páginas rasterizadas (PDFs escaneados)
    logger.info(f"PDF sin texto incrustado, aplicando OCR por página: {file_path}")
    return _extract_pdf_via_ocr(file_path)


def _try_direct_pdf_extraction(file_path: str) -> str:
    """
    Intenta extraer texto directamente de un PDF usando PyMuPDF.
    No requiere conversión a imagen.
    """
    try:
        import fitz  # PyMuPDF
        text_parts = []
        with fitz.open(file_path) as doc:
            for page_num, page in enumerate(doc):
                page_text = page.get_text("text")
                if page_text.strip():
                    text_parts.append(f"[Página {page_num + 1}]\n{page_text}")

        return _clean_text("\n\n".join(text_parts))

    except ImportError:
        logger.warning("PyMuPDF no instalado. Usando pdf2image como alternativa.")
        return ""
    except Exception as e:
        logger.warning(f"Extracción directa de PDF falló: {e}")
        return ""


def _extract_pdf_via_ocr(file_path: str) -> str:
    """
    Convierte cada página del PDF a imagen y aplica OCR.
    Requiere poppler instalado en el sistema.
    """
    try:
        from pdf2image import convert_from_path
        from pdf2image.exceptions import PDFInfoNotInstalledError, PDFPageCountError

        try:
            pages: List[Image.Image] = convert_from_path(
                file_path,
                dpi=200,          # 200 DPI es suficiente para OCR de buena calidad
                fmt="RGB",
                thread_count=2,   # Paralelizar conversión
            )
        except PDFInfoNotInstalledError:
            raise RuntimeError(
                "poppler-utils no está instalado. "
                "Instalar con: sudo apt install poppler-utils"
            )
        except PDFPageCountError:
            raise RuntimeError("El PDF está corrupto o no se pueden contar sus páginas")

        text_parts = []
        for page_num, page_img in enumerate(pages):
            page_img_gray = page_img.convert("L")
            page_text = pytesseract.image_to_string(
                page_img_gray,
                lang=TESSERACT_LANG,
                config=TESSERACT_CONFIG,
            )
            if page_text.strip():
                text_parts.append(f"[Página {page_num + 1}]\n{page_text}")

        result = _clean_text("\n\n".join(text_parts))
        logger.info(f"PDF procesado por OCR: {len(pages)} páginas, {len(result)} chars")
        return result

    except ImportError:
        raise RuntimeError(
            "pdf2image no está instalado. "
            "Instalar con: pip install pdf2image"
        )
    except RuntimeError:
        raise
    except Exception as e:
        logger.error(f"Error en OCR de PDF {file_path}: {e}")
        raise RuntimeError(f"No se pudo procesar el PDF: {str(e)}")


# ═══════════════════════════════════════════════════════════════════════════════
# UTILIDADES
# ═══════════════════════════════════════════════════════════════════════════════

def _clean_text(text: str) -> str:
    """
    Limpia el texto extraído por OCR:
    - Elimina líneas vacías múltiples consecutivas
    - Elimina espacios al inicio/fin de líneas
    - Normaliza saltos de línea

    Args:
        text: Texto crudo del OCR

    Returns:
        str: Texto limpio y normalizado
    """
    if not text:
        return ""

    # Limpiar cada línea
    lines = [line.rstrip() for line in text.splitlines()]

    # Eliminar bloques de líneas vacías consecutivas (dejar máximo 1)
    cleaned_lines = []
    prev_empty = False
    for line in lines:
        is_empty = not line.strip()
        if is_empty and prev_empty:
            continue
        cleaned_lines.append(line)
        prev_empty = is_empty

    return "\n".join(cleaned_lines).strip()
