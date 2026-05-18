# DocuFlow — Sistema de Gestión Documental con OCR

> Sistema web de nivel académico-profesional para gestión, extracción y búsqueda de documentos mediante OCR (Tesseract) y procesamiento automático de texto.

---

## Índice

1. [Visión general del sistema](#1-visión-general-del-sistema)
2. [Arquitectura técnica](#2-arquitectura-técnica)
3. [Estructura del proyecto](#3-estructura-del-proyecto)
4. [Requisitos e instalación](#4-requisitos-e-instalación)
5. [Ejecución del sistema](#5-ejecución-del-sistema)
6. [API Reference](#6-api-reference)
7. [Flujo del sistema](#7-flujo-del-sistema)
8. [Módulo OCR — Explicación técnica](#8-módulo-ocr--explicación-técnica)
9. [Motor de búsqueda — Algoritmo de relevancia](#9-motor-de-búsqueda--algoritmo-de-relevancia)
10. [Sistema de etiquetas](#10-sistema-de-etiquetas)
11. [Decisiones de diseño y limitaciones](#11-decisiones-de-diseño-y-limitaciones)
12. [Extensiones recomendadas](#12-extensiones-recomendadas)

---

## 1. Visión general del sistema

DocuFlow resuelve el problema de **gestión documental no estructurada**: archivos PDF e imágenes que contienen información valiosa pero que no es indexable ni buscable sin procesamiento previo.

### Capacidades

| Funcionalidad | Descripción |
|---|---|
| Carga de archivos | PDF, JPG, PNG — hasta 20MB |
| Extracción de texto | OCR con Tesseract (español + inglés) |
| Almacenamiento | SQLite con SQLAlchemy ORM |
| Búsqueda textual | Por contenido extraído, con scoring de relevancia |
| Etiquetado | Relación muchos-a-muchos, CRUD completo |
| Sugerencia automática | Tags sugeridos basados en el contenido del texto |
| API REST | FastAPI con documentación Swagger automática |
| Frontend | HTML/CSS/JS puro, sin frameworks |

---

## 2. Arquitectura técnica

```
┌─────────────────────────────────────────────────────┐
│                    FRONTEND                         │
│   index.html · style.css · app.js (Vanilla JS)     │
│   fetch API → http://localhost:8000/api             │
└────────────────────────┬────────────────────────────┘
                         │ HTTP / JSON
┌────────────────────────▼────────────────────────────┐
│                  FASTAPI BACKEND                    │
│  ┌──────────┐  ┌──────────┐  ┌────────────────────┐│
│  │  main.py │  │  crud.py │  │    search.py       ││
│  │ Endpoints│  │  CRUD BD │  │  Motor búsqueda    ││
│  └────┬─────┘  └────┬─────┘  └────────────────────┘│
│       │              │                               │
│  ┌────▼─────┐  ┌────▼──────────────────────────────┐│
│  │  ocr.py  │  │     SQLAlchemy ORM                ││
│  │Tesseract │  │  models.py · database.py          ││
│  └──────────┘  └────────────────────────────────────┘│
└─────────────────────────┬───────────────────────────┘
                          │
           ┌──────────────┴──────────────┐
           │                             │
    ┌──────▼──────┐               ┌──────▼──────┐
    │  SQLite DB  │               │   /storage  │
    │ docuflow.db │               │  archivos   │
    └─────────────┘               └─────────────┘
```

### Stack tecnológico

| Capa | Tecnología | Versión |
|---|---|---|
| Framework web | FastAPI | 0.111.x |
| Servidor ASGI | Uvicorn | 0.30.x |
| ORM | SQLAlchemy | 2.0.x |
| Base de datos | SQLite | integrada |
| Validación | Pydantic v2 | 2.7.x |
| OCR | Tesseract + pytesseract | 0.3.x |
| Procesamiento imágenes | Pillow (PIL) | 10.3.x |
| PDF → Imagen | pdf2image + poppler | 1.17.x |
| Extracción PDF digital | PyMuPDF (fitz) | 1.24.x |
| Frontend | Vanilla JS + CSS custom | — |

---

## 3. Estructura del proyecto

```
docuflow/
├── backend/
│   ├── app/
│   │   ├── __init__.py        # Paquete Python
│   │   ├── main.py            # FastAPI: endpoints, CORS, startup
│   │   ├── database.py        # Configuración SQLAlchemy, sesiones
│   │   ├── models.py          # Modelos ORM: Document, Tag, document_tags
│   │   ├── schemas.py         # Pydantic: validación entrada/salida API
│   │   ├── crud.py            # Capa de acceso a datos (CRUD)
│   │   ├── ocr.py             # Módulo OCR: Tesseract + pdf2image + PyMuPDF
│   │   └── search.py          # Motor de búsqueda textual con scoring
│   ├── storage/               # Archivos subidos (generado automáticamente)
│   ├── run.py                 # Script de inicio del servidor
│   ├── requirements.txt       # Dependencias Python
│   └── docuflow.db            # Base de datos SQLite (generada al iniciar)
│
├── frontend/
│   ├── index.html             # Estructura HTML de la SPA
│   ├── style.css              # Estilos: sistema de diseño completo
│   └── app.js                 # Lógica JS: API, state, handlers, render
│
└── README.md                  # Este archivo
```

---

## 4. Requisitos e instalación

### 4.1 Requisitos del sistema

- **Python**: 3.10 o superior
- **Sistema operativo**: Linux (Ubuntu/Debian recomendado), macOS o Windows (WSL)
- **Tesseract OCR**: instalado en el sistema (no es un paquete pip)
- **Poppler**: para conversión de PDF a imagen

### 4.2 Instalación de dependencias del sistema

**Ubuntu / Debian:**
```bash
sudo apt update
sudo apt install -y tesseract-ocr tesseract-ocr-spa poppler-utils

# Verificar instalación
tesseract --version
tesseract --list-langs   # Debe mostrar: spa, eng
```

**macOS (Homebrew):**
```bash
brew install tesseract tesseract-lang poppler
```

**Windows (con Chocolatey):**
```powershell
choco install tesseract
# Descargar manualmente poppler: https://github.com/oschwartz10612/poppler-windows
```

### 4.3 Instalación de dependencias Python

```bash
# Clonar o descomprimir el proyecto
cd docuflow/backend

# Crear entorno virtual (recomendado)
python -m venv venv
source venv/bin/activate      # Linux/macOS
# venv\Scripts\activate       # Windows

# Instalar dependencias
pip install -r requirements.txt
```

---

## 5. Ejecución del sistema

### 5.1 Iniciar el backend

```bash
cd docuflow/backend

# Opción 1: script de inicio
python run.py

# Opción 2: uvicorn directo
uvicorn app.main:app --reload --host 0.0.0.0 --port 8000
```

El servidor estará disponible en: `http://localhost:8000`

**Documentación interactiva Swagger:** `http://localhost:8000/api/docs`

### 5.2 Abrir el frontend

Abrir directamente el archivo en el navegador:

```bash
# Linux
xdg-open frontend/index.html

# macOS
open frontend/index.html
```

O usar un servidor estático simple:

```bash
cd docuflow/frontend
python -m http.server 3000
# Abrir: http://localhost:3000
```

### 5.3 Verificar instalación

```bash
# Comprobar que el API responde
curl http://localhost:8000/api/stats

# Subir un documento de prueba
curl -X POST http://localhost:8000/api/documents/upload \
  -F "file=@/ruta/a/tu/documento.pdf"

# Buscar en el contenido
curl "http://localhost:8000/api/search?q=palabraclave"
```

---

## 6. API Reference

### Documentos

| Método | Endpoint | Descripción |
|---|---|---|
| `POST` | `/api/documents/upload` | Carga un documento (multipart/form-data) |
| `GET` | `/api/documents` | Lista documentos (paginado: ?skip=0&limit=20) |
| `GET` | `/api/documents/{id}` | Detalle de un documento |
| `DELETE` | `/api/documents/{id}` | Elimina documento y archivo físico |

### Búsqueda

| Método | Endpoint | Descripción |
|---|---|---|
| `GET` | `/api/search?q={término}` | Busca en contenido textual |

**Parámetros de búsqueda:**
- `q` (requerido): término mínimo 2 caracteres
- `limit` (opcional): máximo resultados, default 10

### Etiquetas

| Método | Endpoint | Descripción |
|---|---|---|
| `POST` | `/api/tags` | Crea una etiqueta |
| `GET` | `/api/tags` | Lista todas las etiquetas |
| `DELETE` | `/api/tags/{id}` | Elimina etiqueta |
| `POST` | `/api/documents/{doc_id}/tags/{tag_id}` | Asigna etiqueta a documento |
| `DELETE` | `/api/documents/{doc_id}/tags/{tag_id}` | Desasocia etiqueta |
| `GET` | `/api/tags/{id}/documents` | Documentos de una etiqueta |

### Sistema

| Método | Endpoint | Descripción |
|---|---|---|
| `GET` | `/api/stats` | Estadísticas globales del sistema |

---

## 7. Flujo del sistema

```
Usuario sube archivo
       │
       ▼
FastAPI valida extensión y tamaño
       │
       ▼
Archivo guardado en /storage con nombre UUID
       │
       ▼
ocr.py detecta tipo de archivo
       │
  ┌────┴─────────────────┐
  │ PDF                  │ Imagen (JPG/PNG)
  ▼                      ▼
PyMuPDF intenta         PIL abre imagen
extracción directa      Convierte a escala de grises
  │                      │
  │ Sin texto            Tesseract OCR
  ▼                      │
pdf2image convierte      ▼
páginas a imágenes      Texto extraído
  │
  ▼
Tesseract OCR por página
  │
  ▼
_clean_text() normaliza texto
       │
       ▼
_suggest_tags() analiza palabras clave
       │
       ▼
crud.create_document() persiste en SQLite
       │
       ▼
API retorna DocumentResponse (JSON)
       │
       ▼
Frontend renderiza resultado con preview de texto
```

---

## 8. Módulo OCR — Explicación técnica

El módulo `ocr.py` implementa una estrategia de doble fallback:

### Estrategia 1: Extracción directa (PDFs digitales)
- Usa **PyMuPDF** (`import fitz`)
- Extrae texto incrustado sin rasterizar
- Velocidad: ~10x más rápido que OCR
- Aplicable a: PDFs generados digitalmente (Word, LaTeX, etc.)

### Estrategia 2: OCR por página (PDFs escaneados)
- **pdf2image** convierte cada página a imagen (200 DPI)
- **Tesseract** procesa cada imagen
- Aplicable a: PDFs escaneados, fotografías de documentos

### Preprocesamiento de imagen
Antes de enviar a Tesseract, las imágenes se convierten a **escala de grises**:
```python
img_gray = img.convert("L")  # L = Luminance (grayscale)
```
Esto mejora la precisión del OCR al reducir el ruido de color.

### Configuración de Tesseract
```python
TESSERACT_LANG = "spa+eng"   # Español primero, inglés como fallback
TESSERACT_CONFIG = "--oem 3 --psm 3"
# oem 3: Motor LSTM (red neuronal) — más preciso
# psm 3: Detección automática de orientación y segmentación de página
```

---

## 9. Motor de búsqueda — Algoritmo de relevancia

### Paso 1: Filtrado en BD
```sql
SELECT * FROM documents
WHERE LOWER(extracted_text) LIKE '%{término}%'
AND ocr_status = 'success'
```

### Paso 2: Scoring (TF-inspired)
```python
score = log(1 + match_count) / log(1 + MAX_FREQ)
```
- `match_count`: frecuencia del término en el documento
- `MAX_FREQ = 50`: límite práctico de normalización
- Resultado: valor entre 0.0 y 1.0

### Paso 3: Preview con contexto
- Localiza la primera aparición del término
- Extrae ventana de ±150 caracteres
- Ajusta a límites de palabras
- Marca el término con `[[término]]` para resaltado en el frontend

### Limitaciones conocidas
| Limitación | Descripción | Solución futura |
|---|---|---|
| Sin fuzzy search | No tolera errores ortográficos | FTS5 SQLite o Meilisearch |
| Sin stemming | 'movilidad' ≠ 'móvil' | spaCy + lematización |
| Sin sinónimos | No expande el query | Thesaurus o embeddings |
| Escalabilidad | ~10k docs máximo eficiente | Elasticsearch o Typesense |

---

## 10. Sistema de etiquetas

### Modelo de datos
```
Document ←── document_tags ──→ Tag
(N)                            (M)
```

Implementado como tabla de asociación SQLAlchemy:
```python
document_tags = Table(
    "document_tags", Base.metadata,
    Column("document_id", ForeignKey("documents.id", ondelete="CASCADE")),
    Column("tag_id", ForeignKey("tags.id", ondelete="CASCADE")),
)
```

El `ondelete="CASCADE"` garantiza integridad referencial: eliminar un documento o etiqueta limpia automáticamente las filas de `document_tags`.

### Sugerencia automática de etiquetas

El sistema analiza el texto extraído buscando palabras clave por dominio:

```python
keyword_map = {
    "factura": ["finanzas", "facturación"],
    "contrato": ["legal", "contratos"],
    "tráfico": ["movilidad", "tráfico"],
    "sensor":  ["tecnología", "infraestructura"],
    ...
}
```

Las sugerencias son orientativas y no se asignan automáticamente. El usuario decide cuáles aplicar.

---

## 11. Decisiones de diseño y limitaciones

### ¿Por qué SQLite y no PostgreSQL?
SQLite es suficiente para volúmenes académicos/medianos (< 100k documentos, < 1000 usuarios concurrentes). Elimina la necesidad de configurar un servidor de BD, facilitando la ejecución local. La migración a PostgreSQL solo requiere cambiar el `DATABASE_URL`.

### ¿Por qué no usar FTS (Full-Text Search)?
La búsqueda LIKE fue elegida por simplicidad y transparencia algorítmica. Para producción real, se recomienda SQLite FTS5 o un motor dedicado como **Meilisearch** (open-source, auto-hospedable).

### ¿Por qué almacenar archivos en disco y no en la BD?
Almacenar BLOBs en SQLite degrada el rendimiento significativamente para archivos > 1MB. El patrón estándar en producción es almacenar el archivo en disco (o S3/MinIO) y guardar solo la ruta en la BD.

### Limitación de concurrencia
SQLite tiene limitaciones con escrituras concurrentes. Para múltiples usuarios simultáneos, migrar a PostgreSQL.

---

## 12. Extensiones recomendadas

| Extensión | Tecnología | Impacto |
|---|---|---|
| Búsqueda semántica | sentence-transformers + pgvector | Alto — encuentra documentos por significado, no solo palabras |
| OCR mejorado | EasyOCR o PaddleOCR | Alto — mejor precisión en documentos complejos |
| Clasificación automática | scikit-learn (TF-IDF + SVM) | Medio — categorización automática sin palabras clave |
| Exportación | reportlab o openpyxl | Medio — exportar resultados a PDF/Excel |
| Autenticación | FastAPI-Users + JWT | Alto — multiusuario con roles |
| Almacenamiento cloud | MinIO o AWS S3 | Alto — para escalar a producción |
| Búsqueda avanzada | Meilisearch o Typesense | Alto — búsqueda fuzzy, facetas, relevancia avanzada |

---

## Autor

Sistema desarrollado como Práctica Profesional en Ingeniería de Software, con enfoque en analítica de datos y gestión documental inteligente. James Castaño Aldana - Canditado a Ingeniero de Software

**Tecnologías clave:** Python · FastAPI · SQLAlchemy · Tesseract OCR · Vanilla JS
