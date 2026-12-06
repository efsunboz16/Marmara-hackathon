// Backend ile konuşan TÜM fonksiyonlar burada (ARCHITECTURE §12). Sahip: Frontend (Üye3).
// VITE_USE_MOCK=1 iken backend beklenmez: iş durumları taklit edilir, shared/mock dosyaları döner.
import mockGlbUrl from '../../shared/mock/mock_head.glb?url'
import mockMetaUrl from '../../shared/mock/mock_meta.json?url'
import mockReportUrl from '../../shared/mock/mock_report.json?url'

// Geliştirmede FastAPI ayrı portta; demo sürümünde arayüz FastAPI'den aynı adresten sunulur.
export const API_URL = import.meta.env.VITE_API_URL ?? (import.meta.env.DEV ? 'http://localhost:8000' : '')
export const USE_MOCK = import.meta.env.VITE_USE_MOCK === '1'
export const STAGES = ['quality', 'video', 'david', 'fit', 'profile', 'nose_refine', 'scale', 'texture', 'export']

export class ApiError extends Error {
  constructor(code, message, field = null, status = 0) {
    super(message)
    this.code = code
    this.field = field
    this.status = status
  }
}

async function request(path, opts) {
  let res
  try {
    res = await fetch(`${API_URL}${path}`, opts)
  } catch {
    throw new ApiError('NETWORK', 'Sunucuya ulaşılamadı. Backend çalışıyor mu?')
  }
  if (res.ok) return res
  let err = {}
  try {
    err = (await res.json()).error ?? {}
  } catch {
    /* gövde JSON değil */
  }
  throw new ApiError(err.code ?? `HTTP_${res.status}`, err.message ?? `Hata (${res.status})`, err.field, res.status)
}

/** Sunucudan gelen göreli adresi (/api/...) tam adrese çevirir. */
export const resolveUrl = (url) => (url && url.startsWith('/') && !USE_MOCK ? `${API_URL}${url}` : url)

export async function getHealth() {
  if (USE_MOCK) return { status: 'ok', gpu: false, models_loaded: true, version: 'mock' }
  return (await request('/health')).json()
}

/** §12.2 — tek fotoğraf ön kontrolü. slot verilmezse (§9.1 açısız yükleme) açıyı sunucu bulur:
 *  detected_slot front|right45|left45|right90|left90|top|bottom|back|null, face_found, kind face|silhouette. */
export async function checkPhoto(file, slot = null) {
  if (USE_MOCK) {
    return { slot, ok: true, mock: true, face_found: true, kind: 'face', detected_slot: slot ?? null, yaw_deg: null,
      pitch_deg: null, roll_deg: null, blur: null, brightness: null, face_ratio: null, neutral: true, warnings: [] }
  }
  const fd = new FormData()
  fd.append('file', file)
  if (slot) fd.append('slot', slot)
  return (await request('/api/check-photo', { method: 'POST', body: fd })).json()
}

/** §12.3 + §9.1 — files: {photos?: File[] (açısız, 1-24; açıyı sunucu bulur), front?, right45?, left45?,
 *  right90?, left90?, video?}. photos ve video yoksa front/right45/left45 zorunlu. options: {known_ipd_mm?, subject_label?}
 *  İş durumunda views_used: [{name, file, kind, yaw_deg, pitch_deg, side, slot, used, reason}]. */
export async function createJob(files, options = {}) {
  if (USE_MOCK) return mockCreate()
  const fd = new FormData()
  for (const [k, v] of Object.entries(files)) {
    if (Array.isArray(v)) for (const f of v) { if (f) fd.append(k, f) }
    else if (v) fd.append(k, v)
  }
  for (const [k, v] of Object.entries(options)) if (v != null && v !== '') fd.append(k, String(v))
  return (await request('/api/jobs', { method: 'POST', body: fd })).json()
}

/** §12.4 — 500 ms aralıkla yoklanır. */
export async function getJob(jobId) {
  if (USE_MOCK) return mockStatus(jobId)
  return (await request(`/api/jobs/${jobId}`)).json()
}

/** İş bitene kadar yoklar; her yanıtta onUpdate çağrılır. */
export async function pollJob(jobId, onUpdate, { intervalMs = 500, signal } = {}) {
  for (;;) {
    if (signal?.aborted) throw new ApiError('ABORTED', 'İptal edildi')
    const job = await getJob(jobId)
    onUpdate?.(job)
    if (job.status === 'done') return job
    if (job.status === 'error') throw new ApiError(job.error?.code ?? 'PIPELINE_FAILED', job.error?.message ?? 'Model üretilemedi.')
    await new Promise((r) => setTimeout(r, intervalMs))
  }
}

export async function fetchJson(url) {
  if (USE_MOCK) return (await fetch(url)).json()
  return (await request(url.replace(API_URL, ''))).json()
}

export async function fetchArrayBuffer(url) {
  const res = USE_MOCK ? await fetch(url) : await request(url.replace(API_URL, ''))
  return res.arrayBuffer()
}

/** §12.1 — teslim paketi. changes: §12.7; paftaPdfBase64: isteğe bağlı. */
export async function exportPackage(jobId, changes, paftaPdfBase64 = null) {
  if (USE_MOCK) {
    const subject = changes.subject ?? 'kisi1'
    const files = [`${subject}_original.glb`, `${subject}_changes.json`]
    if (paftaPdfBase64) files.push(`${subject}_pafta.pdf`)
    return { zip_url: null, files, mock: true }
  }
  const res = await request(`/api/jobs/${jobId}/export`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ changes, pafta_pdf_base64: paftaPdfBase64 }),
  })
  const body = await res.json()
  return { ...body, zip_url: resolveUrl(body.zip_url) }
}

export async function deleteJob(jobId) {
  if (USE_MOCK) return { deleted: true }
  return (await request(`/api/jobs/${jobId}`, { method: 'DELETE' })).json()
}

// ------------------------------------------------------------------ mock
const mockJobs = new Map()
const MOCK_STAGE_MS = 400

function mockCreate() {
  const job_id = `mock_${Date.now().toString(36)}`
  mockJobs.set(job_id, Date.now())
  return { job_id, status: 'queued', created_at: new Date().toISOString() }
}

function mockStatus(jobId) {
  const t0 = mockJobs.get(jobId) ?? Date.now()
  const elapsed = Date.now() - t0
  const i = Math.floor(elapsed / MOCK_STAGE_MS)
  const done = i >= STAGES.length
  const timings = Object.fromEntries(STAGES.map((s, k) => [`${s}_s`, k < i ? MOCK_STAGE_MS / 1000 : null]))
  return {
    job_id: jobId,
    status: done ? 'done' : 'running',
    stage: done ? null : STAGES[i],
    progress: done ? 1 : i / STAGES.length,
    level: done ? 'refined' : null,
    timings: { ...timings, total_s: elapsed / 1000 },
    warnings: [{ code: 'MOCK', severity: 'info', message: 'Örnek model gösteriliyor (mock mod).' }],
    slots_used: { front: 'front', right45: 'right45', left45: 'left45' },
    result: done ? { glb_url: mockGlbUrl, meta_url: mockMetaUrl, report_url: mockReportUrl, preview_glb_url: null } : null,
    error: null,
  }
}
