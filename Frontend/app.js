/**
 * DocuFlow — app.js
 * Lógica del frontend: comunicación con la API, renderizado y gestión de estado.
 * Vanilla JS puro (sin dependencias externas).
 *
 * Arquitectura:
 * - API: módulo de comunicación con el backend (fetch wrapper)
 * - State: estado global mínimo de la aplicación
 * - UI: funciones de renderizado y manipulación del DOM
 * - Handlers: manejadores de eventos
 */

'use strict';

/* ════════════════════════════════════════════════════════════════════════
   CONFIGURACIÓN
   ════════════════════════════════════════════════════════════════════════ */
const CONFIG = {
  API_BASE: 'http://localhost:8000/api',
  TOAST_DURATION: 3000,
};

/* ════════════════════════════════════════════════════════════════════════
   ESTADO GLOBAL
   ════════════════════════════════════════════════════════════════════════ */
const State = {
  allTags: [],           // Cache de etiquetas (evitar requests redundantes)
  currentDocId: null,    // ID del documento abierto en el modal
  currentTagId: null,    // ID de la etiqueta abierta en el modal de etiqueta
  searchMode: 'text',    // 'text' | 'tag' — modo activo en la vista de búsqueda
};

/* ════════════════════════════════════════════════════════════════════════
   CAPA DE API
   ════════════════════════════════════════════════════════════════════════ */
const API = {
  async get(endpoint) {
    const res = await fetch(`${CONFIG.API_BASE}${endpoint}`);
    if (!res.ok) {
      const err = await res.json().catch(() => ({ detail: res.statusText }));
      throw new Error(err.detail || `Error ${res.status}`);
    }
    return res.json();
  },

  async post(endpoint, body) {
    const res = await fetch(`${CONFIG.API_BASE}${endpoint}`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(body),
    });
    if (!res.ok) {
      const err = await res.json().catch(() => ({ detail: res.statusText }));
      throw new Error(err.detail || `Error ${res.status}`);
    }
    return res.json();
  },

  async postForm(endpoint, formData) {
    const res = await fetch(`${CONFIG.API_BASE}${endpoint}`, {
      method: 'POST',
      body: formData,
    });
    if (!res.ok) {
      const err = await res.json().catch(() => ({ detail: res.statusText }));
      throw new Error(err.detail || `Error ${res.status}`);
    }
    return res.json();
  },

  async delete(endpoint) {
    const res = await fetch(`${CONFIG.API_BASE}${endpoint}`, { method: 'DELETE' });
    if (!res.ok) {
      const err = await res.json().catch(() => ({ detail: res.statusText }));
      throw new Error(err.detail || `Error ${res.status}`);
    }
    return res.json();
  },
};

/* ════════════════════════════════════════════════════════════════════════
   UTILIDADES UI
   ════════════════════════════════════════════════════════════════════════ */

/** Muestra un toast de notificación */
function showToast(message, type = 'info') {
  const toast = document.getElementById('toast');
  toast.textContent = message;
  toast.className = `toast toast--${type} visible`;
  clearTimeout(toast._timer);
  toast._timer = setTimeout(() => { toast.className = 'toast'; }, CONFIG.TOAST_DURATION);
}

/** Navega entre vistas */
function setView(viewName) {
  document.querySelectorAll('.view').forEach(v => v.classList.remove('active'));
  document.querySelectorAll('.nav-item').forEach(n => n.classList.remove('active'));
  document.getElementById(`view-${viewName}`)?.classList.add('active');
  document.querySelector(`[data-view="${viewName}"]`)?.classList.add('active');
}

/** Formatea bytes en unidad legible */
function formatBytes(bytes) {
  if (bytes === 0) return '0 B';
  const k = 1024;
  const sizes = ['B', 'KB', 'MB', 'GB'];
  const i = Math.floor(Math.log(bytes) / Math.log(k));
  return `${(bytes / Math.pow(k, i)).toFixed(1)} ${sizes[i]}`;
}

/** Formatea fecha ISO */
function formatDate(isoStr) {
  if (!isoStr) return '—';
  return new Date(isoStr).toLocaleDateString('es-CO', {
    day: '2-digit', month: 'short', year: 'numeric',
  });
}

/** Resalta términos de búsqueda marcados con [[...]] */
function renderHighlight(text) {
  return text.replace(/\[\[(.+?)\]\]/g, '<mark>$1</mark>');
}

/** Crea el HTML de un chip de etiqueta */
function renderTagChip(tag, removable = false, docId = null) {
  const hex = tag.color || '#6366f1';
  const rgb = hexToRgb(hex);
  const bg = rgb ? `rgba(${rgb.r},${rgb.g},${rgb.b},0.15)` : 'rgba(124,108,252,0.15)';
  const border = rgb ? `rgba(${rgb.r},${rgb.g},${rgb.b},0.35)` : 'rgba(124,108,252,0.35)';

  const chip = document.createElement('span');
  chip.className = 'tag-chip';
  chip.style.cssText = `background:${bg};border-color:${border};color:${hex};`;
  chip.innerHTML = removable
    ? `${tag.name} <button class="tag-chip-remove" data-doc="${docId}" data-tag="${tag.id}" title="Quitar etiqueta" style="background:none;border:none;color:inherit;cursor:pointer;margin-left:2px;font-size:0.7rem;">✕</button>`
    : tag.name;

  return chip;
}

/** Convierte hex a rgb */
function hexToRgb(hex) {
  const r = /^#?([a-f\d]{2})([a-f\d]{2})([a-f\d]{2})$/i.exec(hex);
  return r ? { r: parseInt(r[1], 16), g: parseInt(r[2], 16), b: parseInt(r[3], 16) } : null;
}

/* ════════════════════════════════════════════════════════════════════════
   ESTADÍSTICAS (SIDEBAR)
   ════════════════════════════════════════════════════════════════════════ */
async function loadStats() {
  try {
    const stats = await API.get('/stats');
    document.getElementById('statDocs').textContent = stats.total_documents;
    document.getElementById('statTags').textContent = stats.total_tags;
    document.getElementById('statSize').textContent = stats.total_size_mb;
  } catch {
    // No interrumpir la app si las stats fallan
  }
}

/* ════════════════════════════════════════════════════════════════════════
   VISTA: UPLOAD
   ════════════════════════════════════════════════════════════════════════ */
let selectedFile = null;

function initUploadView() {
  const zone = document.getElementById('uploadZone');
  const input = document.getElementById('fileInput');
  const preview = document.getElementById('uploadPreview');
  const chip = document.getElementById('fileChip');
  const btnUpload = document.getElementById('btnUpload');
  const btnCancel = document.getElementById('btnCancelUpload');
  const progress = document.getElementById('uploadProgress');
  const progressFill = document.getElementById('progressFill');
  const progressLabel = document.getElementById('progressLabel');
  const resultBox = document.getElementById('uploadResult');

  // Click para abrir selector de archivos
  zone.addEventListener('click', () => input.click());

  // Drag & Drop
  zone.addEventListener('dragover', (e) => { e.preventDefault(); zone.classList.add('drag-over'); });
  zone.addEventListener('dragleave', () => zone.classList.remove('drag-over'));
  zone.addEventListener('drop', (e) => {
    e.preventDefault();
    zone.classList.remove('drag-over');
    const file = e.dataTransfer.files[0];
    if (file) handleFileSelected(file);
  });

  input.addEventListener('change', () => {
    if (input.files[0]) handleFileSelected(input.files[0]);
  });

  btnCancel.addEventListener('click', resetUpload);

  btnUpload.addEventListener('click', async () => {
    if (!selectedFile) return;

    // Mostrar progreso
    preview.hidden = true;
    progress.hidden = false;
    resultBox.hidden = true;

    // Simular progreso visual (el OCR es síncrono en el backend)
    let pct = 0;
    const interval = setInterval(() => {
      pct = Math.min(pct + Math.random() * 15, 88);
      progressFill.style.width = `${pct}%`;
    }, 300);

    const steps = ['Validando archivo...', 'Ejecutando OCR...', 'Almacenando en base de datos...'];
    let stepIdx = 0;
    const stepInterval = setInterval(() => {
      progressLabel.textContent = steps[Math.min(stepIdx++, steps.length - 1)];
    }, 1500);

    try {
      const formData = new FormData();
      formData.append('file', selectedFile);

      const doc = await API.postForm('/documents/upload', formData);

      clearInterval(interval);
      clearInterval(stepInterval);
      progressFill.style.width = '100%';
      progressLabel.textContent = 'Completado.';

      setTimeout(() => {
        progress.hidden = true;
        renderUploadResult(doc, resultBox);
        resultBox.hidden = false;
        resetUpload(false);
        loadStats();
      }, 500);

      showToast(`✓ "${doc.original_name}" procesado correctamente`, 'success');
    } catch (err) {
      clearInterval(interval);
      clearInterval(stepInterval);
      progress.hidden = true;
      preview.hidden = false;
      showToast(`Error: ${err.message}`, 'error');
    }
  });
}

function handleFileSelected(file) {
  const allowed = ['application/pdf', 'image/jpeg', 'image/png'];
  const ext = file.name.split('.').pop().toLowerCase();

  if (!allowed.includes(file.type) && !['pdf', 'jpg', 'jpeg', 'png'].includes(ext)) {
    showToast('Tipo de archivo no permitido. Use PDF, JPG o PNG.', 'error');
    return;
  }

  selectedFile = file;
  const chip = document.getElementById('fileChip');
  chip.textContent = `${file.name} (${formatBytes(file.size)})`;
  document.getElementById('uploadPreview').hidden = false;
  document.getElementById('uploadResult').hidden = true;
}

function resetUpload(clearFile = true) {
  if (clearFile) {
    selectedFile = null;
    document.getElementById('fileInput').value = '';
  }
  document.getElementById('uploadPreview').hidden = true;
  document.getElementById('uploadProgress').hidden = true;
  document.getElementById('progressFill').style.width = '0%';
}

function renderUploadResult(doc, container) {
  const autoTags = (() => {
    try { return JSON.parse(doc.auto_tags_json || '[]'); } catch { return []; }
  })();

  const ocrOk = doc.ocr_status === 'success';
  const textPreview = doc.extracted_text?.substring(0, 300) || '';

  container.className = `card upload-result ${ocrOk ? 'result-success' : ''}`;
  container.innerHTML = `
    <div style="margin-bottom:16px;">
      <span class="badge badge--${doc.file_type}">${doc.file_type.toUpperCase()}</span>
      <span style="margin-left:10px;font-family:var(--font-display);font-weight:600;">${doc.original_name}</span>
    </div>
    <div style="display:flex;gap:16px;flex-wrap:wrap;margin-bottom:16px;font-family:var(--font-mono);font-size:0.75rem;color:var(--text-secondary);">
      <span>ID: <span style="color:var(--accent-bright)">#${doc.id}</span></span>
      <span>Tamaño: <span style="color:var(--text-primary)">${formatBytes(doc.file_size)}</span></span>
      <span>OCR: <span style="color:${ocrOk ? 'var(--neon-green)' : 'var(--neon-red)'}">${ocrOk ? '✓ exitoso' : '✗ falló'}</span></span>
      <span>Caracteres: <span style="color:var(--text-primary)">${doc.extracted_text?.length || 0}</span></span>
    </div>
    ${autoTags.length > 0 ? `
    <div style="margin-bottom:12px;">
      <span style="font-family:var(--font-mono);font-size:0.7rem;color:var(--text-muted);text-transform:uppercase;letter-spacing:0.08em;">Etiquetas sugeridas</span>
      <div style="margin-top:8px;display:flex;gap:6px;flex-wrap:wrap;">
        ${autoTags.map(t => `<span class="badge" style="background:rgba(124,108,252,0.15);color:var(--accent-bright);border:1px solid rgba(124,108,252,0.3);">${t}</span>`).join('')}
      </div>
    </div>` : ''}
    ${textPreview ? `
    <div>
      <div style="font-family:var(--font-mono);font-size:0.7rem;color:var(--text-muted);text-transform:uppercase;letter-spacing:0.08em;margin-bottom:8px;">Vista previa del texto extraído</div>
      <div class="modal__text">${textPreview}${doc.extracted_text?.length > 300 ? '...' : ''}</div>
    </div>` : ''}
  `;
}

/* ════════════════════════════════════════════════════════════════════════
   VISTA: BÚSQUEDA (texto + por etiqueta)
   ════════════════════════════════════════════════════════════════════════ */
function initSearchView() {
  const input = document.getElementById('searchInput');
  const btn = document.getElementById('btnSearch');
  const modeText = document.getElementById('searchModeText');
  const modeTag = document.getElementById('searchModeTag');
  const tagFilterRow = document.getElementById('tagFilterRow');
  const tagFilterSelect = document.getElementById('tagFilterSelect');

  // Alternar modo
  modeText.addEventListener('click', () => setSearchMode('text'));
  modeTag.addEventListener('click', () => {
    setSearchMode('tag');
    // Poblar el select con las etiquetas actuales
    populateTagFilterSelect();
  });

  const doSearch = () => {
    if (State.searchMode === 'text') {
      performTextSearch(input.value.trim());
    } else {
      const tagId = tagFilterSelect.value;
      const tagName = tagFilterSelect.options[tagFilterSelect.selectedIndex]?.text || '';
      if (!tagId) { showToast('Selecciona una etiqueta para filtrar', 'error'); return; }
      performTagSearch(tagId, tagName);
    }
  };

  btn.addEventListener('click', doSearch);
  input.addEventListener('keydown', (e) => { if (e.key === 'Enter') doSearch(); });
  tagFilterSelect.addEventListener('change', doSearch);
}

function setSearchMode(mode) {
  State.searchMode = mode;
  const modeText = document.getElementById('searchModeText');
  const modeTag = document.getElementById('searchModeTag');
  const searchBox = document.getElementById('searchBox');
  const tagFilterRow = document.getElementById('tagFilterRow');
  const searchMeta = document.getElementById('searchMeta');
  const searchResults = document.getElementById('searchResults');

  if (mode === 'text') {
    modeText.classList.add('mode-btn--active');
    modeTag.classList.remove('mode-btn--active');
    searchBox.hidden = false;
    tagFilterRow.hidden = true;
  } else {
    modeTag.classList.add('mode-btn--active');
    modeText.classList.remove('mode-btn--active');
    searchBox.hidden = true;
    tagFilterRow.hidden = false;
  }

  // Limpiar resultados anteriores al cambiar de modo
  searchMeta.hidden = true;
  searchResults.innerHTML = '';
}

async function populateTagFilterSelect() {
  const select = document.getElementById('tagFilterSelect');
  try {
    const tags = await API.get('/tags');
    State.allTags = tags;
    select.innerHTML = `<option value="">— Seleccionar etiqueta —</option>` +
      tags.map(t => `<option value="${t.id}">${t.name} (${t.documents?.length ?? 0} docs)</option>`).join('');
  } catch {
    showToast('No se pudieron cargar las etiquetas', 'error');
  }
}

async function performTextSearch(query) {
  if (!query || query.length < 2) {
    showToast('Ingresa al menos 2 caracteres para buscar', 'error');
    return;
  }

  const meta = document.getElementById('searchMeta');
  const grid = document.getElementById('searchResults');

  grid.innerHTML = `<div style="text-align:center;padding:40px"><div class="spinner"></div></div>`;
  meta.hidden = true;

  try {
    const data = await API.get(`/search?q=${encodeURIComponent(query)}&limit=20`);

    meta.hidden = false;
    meta.innerHTML = `Texto: <span>"${query}"</span> — <span>${data.total}</span> resultado${data.total !== 1 ? 's' : ''} encontrado${data.total !== 1 ? 's' : ''}`;

    if (data.results.length === 0) {
      grid.innerHTML = `
        <div class="empty-state">
          <span class="empty-state__icon">◎</span>
          <p class="empty-state__text">No se encontraron documentos con el término "${query}"</p>
        </div>`;
      return;
    }

    grid.innerHTML = '';
    data.results.forEach(result => grid.appendChild(renderSearchResultCard(result)));
  } catch (err) {
    grid.innerHTML = '';
    showToast(`Error en búsqueda: ${err.message}`, 'error');
  }
}

async function performTagSearch(tagId, tagName) {
  const meta = document.getElementById('searchMeta');
  const grid = document.getElementById('searchResults');

  grid.innerHTML = `<div style="text-align:center;padding:40px"><div class="spinner"></div></div>`;
  meta.hidden = true;

  try {
    const docs = await API.get(`/tags/${tagId}/documents`);

    meta.hidden = false;
    meta.innerHTML = `Etiqueta: <span>"${tagName}"</span> — <span>${docs.length}</span> documento${docs.length !== 1 ? 's' : ''} encontrado${docs.length !== 1 ? 's' : ''}`;

    if (docs.length === 0) {
      grid.innerHTML = `
        <div class="empty-state">
          <span class="empty-state__icon">◈</span>
          <p class="empty-state__text">La etiqueta "${tagName}" no tiene documentos asignados</p>
        </div>`;
      return;
    }

    grid.innerHTML = '';
    docs.forEach(doc => grid.appendChild(renderDocumentCard(doc)));
  } catch (err) {
    grid.innerHTML = '';
    showToast(`Error filtrando por etiqueta: ${err.message}`, 'error');
  }
}

function renderSearchResultCard(result) {
  const card = document.createElement('div');
  card.className = 'doc-card';
  card.dataset.docId = result.document_id;

  const scorePct = Math.round(result.score * 100);

  card.innerHTML = `
    <div class="doc-card__header">
      <div class="doc-card__name">${result.original_name}</div>
      <div class="doc-card__meta">
        <span class="badge badge--${result.file_type}">${result.file_type.toUpperCase()}</span>
        <span class="badge badge--score">Score ${scorePct}%</span>
      </div>
    </div>
    <div class="doc-card__preview">${renderHighlight(result.preview)}</div>
    <div class="doc-card__footer">
      ${result.tags.map(t => renderTagChip(t).outerHTML).join('')}
      <span class="doc-card__date">${result.match_count} coincidencia${result.match_count !== 1 ? 's' : ''} · ${formatDate(result.created_at)}</span>
    </div>
  `;

  card.addEventListener('click', () => openDocumentModal(result.document_id));
  return card;
}

/* ════════════════════════════════════════════════════════════════════════
   VISTA: DOCUMENTOS
   ════════════════════════════════════════════════════════════════════════ */
async function loadDocuments() {
  const grid = document.getElementById('docsList');
  grid.innerHTML = `<div style="text-align:center;padding:40px"><div class="spinner"></div></div>`;

  try {
    const docs = await API.get('/documents?limit=50');

    if (docs.length === 0) {
      grid.innerHTML = `
        <div class="empty-state">
          <span class="empty-state__icon">▤</span>
          <p class="empty-state__text">No hay documentos. Carga uno para comenzar.</p>
        </div>`;
      return;
    }

    grid.innerHTML = '';
    docs.forEach(doc => grid.appendChild(renderDocumentCard(doc)));
  } catch (err) {
    grid.innerHTML = '';
    showToast(`Error cargando documentos: ${err.message}`, 'error');
  }
}

function renderDocumentCard(doc) {
  const card = document.createElement('div');
  card.className = 'doc-card';
  card.dataset.docId = doc.id;

  const ocrOk = doc.ocr_status === 'success';
  const chars = doc.extracted_text?.length || 0;

  card.innerHTML = `
    <div class="doc-card__header">
      <div class="doc-card__name">${doc.original_name}</div>
      <div class="doc-card__meta">
        <span class="badge badge--${doc.file_type}">${doc.file_type.toUpperCase()}</span>
      </div>
    </div>
    <div style="font-family:var(--font-mono);font-size:0.72rem;color:var(--text-muted);margin-bottom:8px;">
      ${formatBytes(doc.file_size)} ·
      OCR: <span style="color:${ocrOk ? 'var(--neon-green)' : 'var(--neon-red)'}">${ocrOk ? '✓' : '✗'}</span> ·
      ${chars.toLocaleString()} caracteres
    </div>
    <div class="doc-card__footer">
      ${doc.tags.map(t => renderTagChip(t).outerHTML).join('')}
      <span class="doc-card__date">${formatDate(doc.created_at)}</span>
    </div>
  `;

  card.addEventListener('click', () => openDocumentModal(doc.id));
  return card;
}

/* ════════════════════════════════════════════════════════════════════════
   VISTA: ETIQUETAS
   ════════════════════════════════════════════════════════════════════════ */
async function loadTags() {
  const grid = document.getElementById('tagsList');
  grid.innerHTML = '';

  try {
    const tags = await API.get('/tags');
    State.allTags = tags;

    if (tags.length === 0) {
      grid.innerHTML = `
        <div class="empty-state" style="grid-column:1/-1">
          <span class="empty-state__icon">◈</span>
          <p class="empty-state__text">No hay etiquetas. Crea una para organizar tus documentos.</p>
        </div>`;
      return;
    }

    tags.forEach(tag => grid.appendChild(renderTagCard(tag)));
  } catch (err) {
    showToast(`Error cargando etiquetas: ${err.message}`, 'error');
  }
}

function renderTagCard(tag) {
  const card = document.createElement('div');
  card.className = 'tag-card';
  card.style.cursor = 'pointer';
  card.title = `Ver documentos de "${tag.name}"`;

  card.innerHTML = `
    <div class="tag-card__info">
      <div class="tag-card__swatch" style="background:${tag.color};color:${tag.color};"></div>
      <div>
        <div class="tag-card__name">${tag.name}</div>
        <div class="tag-card__count">${tag.documents?.length ?? 0} documentos</div>
      </div>
    </div>
    <div style="display:flex;gap:6px;align-items:center;">
      <span class="tag-card__view-hint">Ver docs →</span>
      <button class="btn btn--danger btn--sm" data-tag-delete="${tag.id}" title="Eliminar etiqueta">✕</button>
    </div>
  `;

  // Click en la card (no en el botón de eliminar) → abrir modal de etiqueta
  card.addEventListener('click', (e) => {
    if (e.target.closest('[data-tag-delete]')) return;
    openTagModal(tag);
  });

  card.querySelector('[data-tag-delete]').addEventListener('click', async (e) => {
    e.stopPropagation();
    if (!confirm(`¿Eliminar la etiqueta "${tag.name}"?`)) return;
    try {
      await API.delete(`/tags/${tag.id}`);
      showToast(`Etiqueta "${tag.name}" eliminada`, 'success');
      loadTags();
      loadStats();
    } catch (err) {
      showToast(`Error: ${err.message}`, 'error');
    }
  });

  return card;
}

/* ════════════════════════════════════════════════════════════════════════
   MODAL: DOCUMENTOS DE UNA ETIQUETA
   ════════════════════════════════════════════════════════════════════════ */
async function openTagModal(tag) {
  State.currentTagId = tag.id;
  const overlay = document.getElementById('modalOverlay');
  const content = document.getElementById('modalContent');

  overlay.hidden = false;
  content.innerHTML = `<div style="text-align:center;padding:40px"><div class="spinner"></div></div>`;

  try {
    const docs = await API.get(`/tags/${tag.id}/documents`);
    renderTagModal(tag, docs);
  } catch (err) {
    content.innerHTML = `<p style="color:var(--neon-red)">Error cargando documentos: ${err.message}</p>`;
  }
}

function renderTagModal(tag, docs) {
  const content = document.getElementById('modalContent');
  const hex = tag.color || '#6366f1';
  const rgb = hexToRgb(hex);
  const bg = rgb ? `rgba(${rgb.r},${rgb.g},${rgb.b},0.12)` : 'rgba(124,108,252,0.12)';
  const border = rgb ? `rgba(${rgb.r},${rgb.g},${rgb.b},0.3)` : 'rgba(124,108,252,0.3)';

  content.innerHTML = '';

  // ── Encabezado de la etiqueta
  const header = document.createElement('div');
  header.style.cssText = 'display:flex;align-items:center;gap:14px;margin-bottom:20px;';
  header.innerHTML = `
    <div style="width:18px;height:18px;border-radius:50%;background:${hex};box-shadow:0 0 10px ${hex};flex-shrink:0;"></div>
    <div>
      <div class="modal__title" style="margin-bottom:4px;">${tag.name}</div>
      <div style="font-family:var(--font-mono);font-size:0.72rem;color:var(--text-muted);">
        ${docs.length} documento${docs.length !== 1 ? 's' : ''} en esta categoría
      </div>
    </div>
  `;
  content.appendChild(header);

  // ── Botón: buscar por esta etiqueta
  const actionRow = document.createElement('div');
  actionRow.style.cssText = 'display:flex;gap:8px;margin-bottom:24px;';
  actionRow.innerHTML = `
    <button class="btn btn--ghost btn--sm" id="btnGoToTagSearch" style="border-color:${border};color:${hex};">
      ◎ Buscar por esta etiqueta
    </button>
  `;
  content.appendChild(actionRow);

  actionRow.querySelector('#btnGoToTagSearch').addEventListener('click', () => {
    closeModal();
    setView('search');
    setSearchMode('tag');
    populateTagFilterSelect().then(() => {
      const select = document.getElementById('tagFilterSelect');
      select.value = tag.id;
      performTagSearch(tag.id, tag.name);
    });
  });

  // ── Lista de documentos
  const section = document.createElement('div');
  section.className = 'modal__section';
  section.innerHTML = `<div class="modal__section-title">Documentos</div>`;

  if (docs.length === 0) {
    section.innerHTML += `
      <div class="empty-state" style="padding:32px 0;">
        <span class="empty-state__icon">▤</span>
        <p class="empty-state__text">Ningún documento tiene esta etiqueta aún</p>
      </div>`;
  } else {
    const list = document.createElement('div');
    list.style.cssText = 'display:flex;flex-direction:column;gap:8px;';

    docs.forEach(doc => {
      const ocrOk = doc.ocr_status === 'success';
      const item = document.createElement('div');
      item.style.cssText = `
        background:var(--bg-elevated);border:1px solid var(--border);border-radius:var(--radius-md);
        padding:12px 16px;cursor:pointer;transition:border-color 0.15s;
        display:flex;align-items:center;justify-content:space-between;gap:12px;
      `;
      item.innerHTML = `
        <div style="display:flex;align-items:center;gap:10px;min-width:0;">
          <span class="badge badge--${doc.file_type}">${doc.file_type.toUpperCase()}</span>
          <span style="font-size:0.875rem;font-weight:500;overflow:hidden;text-overflow:ellipsis;white-space:nowrap;">${doc.original_name}</span>
        </div>
        <div style="display:flex;align-items:center;gap:10px;flex-shrink:0;">
          <span style="font-family:var(--font-mono);font-size:0.68rem;color:${ocrOk ? 'var(--neon-green)' : 'var(--neon-red)'};">OCR ${ocrOk ? '✓' : '✗'}</span>
          <span style="font-family:var(--font-mono);font-size:0.68rem;color:var(--text-muted);">${formatDate(doc.created_at)}</span>
        </div>
      `;
      item.addEventListener('mouseenter', () => item.style.borderColor = border);
      item.addEventListener('mouseleave', () => item.style.borderColor = 'var(--border)');
      item.addEventListener('click', () => openDocumentModal(doc.id));
      list.appendChild(item);
    });

    section.appendChild(list);
  }

  content.appendChild(section);

  // ── Zona de eliminación de etiqueta
  const deleteZone = document.createElement('div');
  deleteZone.className = 'modal__delete-zone';
  deleteZone.innerHTML = `<button class="btn btn--danger" id="btnDeleteTagFromModal">Eliminar etiqueta</button>`;
  content.appendChild(deleteZone);

  deleteZone.querySelector('#btnDeleteTagFromModal').addEventListener('click', async () => {
    if (!confirm(`¿Eliminar la etiqueta "${tag.name}"? Se desasociará de ${docs.length} documento(s).`)) return;
    try {
      await API.delete(`/tags/${tag.id}`);
      closeModal();
      showToast(`Etiqueta "${tag.name}" eliminada`, 'success');
      loadTags();
      loadStats();
    } catch (err) {
      showToast(`Error: ${err.message}`, 'error');
    }
  });
}

function initTagsView() {
  document.getElementById('btnCreateTag').addEventListener('click', async () => {
    const name = document.getElementById('tagName').value.trim();
    const color = document.getElementById('tagColor').value;

    if (!name) { showToast('Ingresa un nombre para la etiqueta', 'error'); return; }

    try {
      await API.post('/tags', { name, color });
      document.getElementById('tagName').value = '';
      showToast(`Etiqueta "${name}" creada`, 'success');
      loadTags();
      loadStats();
    } catch (err) {
      showToast(`Error: ${err.message}`, 'error');
    }
  });

  // Enter en el campo nombre
  document.getElementById('tagName').addEventListener('keydown', (e) => {
    if (e.key === 'Enter') document.getElementById('btnCreateTag').click();
  });
}

/* ════════════════════════════════════════════════════════════════════════
   MODAL: DETALLE DE DOCUMENTO
   ════════════════════════════════════════════════════════════════════════ */
async function openDocumentModal(docId) {
  State.currentDocId = docId;
  const overlay = document.getElementById('modalOverlay');
  const content = document.getElementById('modalContent');

  overlay.hidden = false;
  content.innerHTML = `<div style="text-align:center;padding:40px"><div class="spinner"></div></div>`;

  try {
    const [doc, allTags] = await Promise.all([
      API.get(`/documents/${docId}`),
      API.get('/tags'),
    ]);
    State.allTags = allTags;
    renderModal(doc, allTags);
  } catch (err) {
    content.innerHTML = `<p style="color:var(--neon-red)">Error cargando documento: ${err.message}</p>`;
  }
}

function renderModal(doc, allTags) {
  const content = document.getElementById('modalContent');
  const ocrOk = doc.ocr_status === 'success';
  const autoTags = (() => {
    try { return JSON.parse(doc.auto_tags_json || '[]'); } catch { return []; }
  })();

  // Etiquetas disponibles para asignar (las que aún no tiene el documento)
  const assignedIds = new Set(doc.tags.map(t => t.id));
  const availableTags = allTags.filter(t => !assignedIds.has(t.id));

  content.innerHTML = '';

  // ── Título
  const title = document.createElement('div');
  title.className = 'modal__title';
  title.textContent = doc.original_name;
  content.appendChild(title);

  // ── Metadatos
  const meta = document.createElement('div');
  meta.className = 'modal__meta';
  meta.innerHTML = `
    <span class="badge badge--${doc.file_type}">${doc.file_type.toUpperCase()}</span>
    <span class="badge" style="background:rgba(139,144,167,0.12);color:var(--text-secondary);">#${doc.id}</span>
    <span class="badge" style="background:rgba(139,144,167,0.12);color:var(--text-secondary);">${formatBytes(doc.file_size)}</span>
    <span class="badge" style="background:${ocrOk ? 'rgba(57,217,138,0.12)' : 'rgba(245,54,92,0.12)'};color:${ocrOk ? 'var(--neon-green)' : 'var(--neon-red)'};">OCR ${ocrOk ? '✓' : '✗'}</span>
    <span class="badge" style="background:rgba(139,144,167,0.12);color:var(--text-secondary);">${doc.extracted_text?.length || 0} caracteres</span>
  `;
  content.appendChild(meta);

  // ── Etiquetas asignadas
  const tagSection = document.createElement('div');
  tagSection.className = 'modal__section';
  tagSection.innerHTML = `<div class="modal__section-title">Etiquetas asignadas</div>`;

  const tagsRow = document.createElement('div');
  tagsRow.className = 'modal__tags-row';
  tagsRow.id = 'modalTagsRow';

  if (doc.tags.length === 0) {
    tagsRow.innerHTML = `<span style="font-size:0.78rem;color:var(--text-muted);">Sin etiquetas</span>`;
  } else {
    doc.tags.forEach(tag => {
      const chip = renderTagChip(tag, true, doc.id);
      tagsRow.appendChild(chip);
    });
  }
  tagSection.appendChild(tagsRow);

  // ── Asignar etiqueta
  if (availableTags.length > 0) {
    const assignForm = document.createElement('div');
    assignForm.className = 'tag-assign-form';
    assignForm.innerHTML = `
      <select class="select" id="tagAssignSelect">
        <option value="">Seleccionar etiqueta...</option>
        ${availableTags.map(t => `<option value="${t.id}">${t.name}</option>`).join('')}
      </select>
      <button class="btn btn--primary btn--sm" id="btnAssignTag">Asignar</button>
    `;
    tagSection.appendChild(assignForm);
  }

  content.appendChild(tagSection);

  // ── Auto-sugerencias
  if (autoTags.length > 0) {
    const autoSection = document.createElement('div');
    autoSection.className = 'modal__section';
    autoSection.innerHTML = `
      <div class="modal__section-title">Etiquetas sugeridas automáticamente</div>
      <div style="display:flex;gap:6px;flex-wrap:wrap;">
        ${autoTags.map(t => `<span class="badge" style="background:rgba(124,108,252,0.12);color:var(--accent-bright);border:1px solid rgba(124,108,252,0.25);">${t}</span>`).join('')}
      </div>
    `;
    content.appendChild(autoSection);
  }

  // ── Texto extraído
  if (doc.extracted_text) {
    const textSection = document.createElement('div');
    textSection.className = 'modal__section';
    textSection.innerHTML = `
      <div class="modal__section-title">Texto extraído por OCR</div>
      <div class="modal__text">${doc.extracted_text}</div>
    `;
    content.appendChild(textSection);
  }

  // ── Zona de eliminación
  const deleteZone = document.createElement('div');
  deleteZone.className = 'modal__delete-zone';
  deleteZone.innerHTML = `
    <button class="btn btn--danger" id="btnDeleteDoc">Eliminar documento</button>
  `;
  content.appendChild(deleteZone);

  // ── Event listeners dentro del modal
  // Remover etiqueta
  content.querySelectorAll('.tag-chip-remove').forEach(btn => {
    btn.addEventListener('click', async (e) => {
      e.stopPropagation();
      const tagId = btn.dataset.tag;
      const docId = btn.dataset.doc;
      try {
        await API.delete(`/documents/${docId}/tags/${tagId}`);
        showToast('Etiqueta removida', 'success');
        openDocumentModal(parseInt(docId));
      } catch (err) {
        showToast(`Error: ${err.message}`, 'error');
      }
    });
  });

  // Asignar etiqueta
  const btnAssign = content.querySelector('#btnAssignTag');
  if (btnAssign) {
    btnAssign.addEventListener('click', async () => {
      const tagId = content.querySelector('#tagAssignSelect').value;
      if (!tagId) { showToast('Selecciona una etiqueta', 'error'); return; }
      try {
        await API.post(`/documents/${doc.id}/tags/${tagId}`, {});
        showToast('Etiqueta asignada', 'success');
        openDocumentModal(doc.id);
      } catch (err) {
        showToast(`Error: ${err.message}`, 'error');
      }
    });
  }

  // Eliminar documento
  content.querySelector('#btnDeleteDoc').addEventListener('click', async () => {
    if (!confirm(`¿Eliminar permanentemente "${doc.original_name}"? Esta acción no se puede deshacer.`)) return;
    try {
      await API.delete(`/documents/${doc.id}`);
      closeModal();
      showToast(`Documento eliminado`, 'success');
      loadDocuments();
      loadStats();
    } catch (err) {
      showToast(`Error: ${err.message}`, 'error');
    }
  });
}

function closeModal() {
  document.getElementById('modalOverlay').hidden = true;
  State.currentDocId = null;
  State.currentTagId = null;
}

/* ════════════════════════════════════════════════════════════════════════
   INICIALIZACIÓN
   ════════════════════════════════════════════════════════════════════════ */
function init() {
  // ── Navegación entre vistas
  document.querySelectorAll('.nav-item').forEach(btn => {
    btn.addEventListener('click', () => {
      const view = btn.dataset.view;
      setView(view);
      // Cargar datos al cambiar de vista
      if (view === 'documents') loadDocuments();
      if (view === 'tags') loadTags();
    });
  });

  // ── Modal
  document.getElementById('modalClose').addEventListener('click', closeModal);
  document.getElementById('modalOverlay').addEventListener('click', (e) => {
    if (e.target === document.getElementById('modalOverlay')) closeModal();
  });
  document.addEventListener('keydown', (e) => {
    if (e.key === 'Escape') closeModal();
  });

  // ── Inicializar vistas
  initUploadView();
  initSearchView();
  initTagsView();

  // ── Cargar stats iniciales
  loadStats();
}

document.addEventListener('DOMContentLoaded', init);
