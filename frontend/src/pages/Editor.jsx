// Düzenleme ekranı: görüntüleyici + 12 araç + karşılaştırma + teslim (F5-F12).
// Sahip: Talha (GOREVLER §6.2; görüntüleyici, düzen, araç mantığı).
import { useEffect, useMemo, useRef, useState } from 'react'
import { exportPackage, fetchArrayBuffer, fetchJson, resolveUrl, USE_MOCK } from '../api'
import {
  buildChanges,
  downloadJson,
  safeSubject,
  sha256Hex,
  SUBJECTS,
  validateChanges,
} from '../features/exportPackage'
import { activeCompanions } from '../features/companions'
import { buildPafta, downloadBlob } from '../features/pafta'
import { photoRows, scorecardRows, STATUS_LABEL } from '../features/scorecard'
import { createMeasureOverlay } from '../features/measureOverlay'
import { createHistory } from '../tools/history'
import {
  bandText,
  inAestheticTarget,
  MEASUREMENT_LABELS,
  MEASUREMENT_REFS,
  measurements,
  measurementStatus,
} from '../tools/measure'
import { diffColors, diffScale, legendGradient, signedDisplacement, topoNormals } from '../features/diffmap'
import { applyTools, limitToFoldFree, maxDisplacement, toolById } from '../tools/noseTools'
import { EXTRA_VIEWS, extraViewIds, VIEW_LABELS } from '../viewer/cameras'
import { inputCamera, Overlay, photoForSlot } from '../viewer/overlay'
import { defaultView, matchPhotos, normalizePhotos, overlayViews } from '../features/inputViews'
import { Viewer } from '../viewer/Viewer'

// Görünüm sayısı bunu aşınca düğme sırası yerine açılır liste (15-24 fotoğraflı işler).
const OV_BUTTON_MAX = 6

const UNIT = { mm: 'mm', deg: '°', '%': '%' }
// Kaydırıcıyı klavyeyle değiştiren tuşlar (Tab vb. geçmişe kayıt açmasın).
// Ağır senkron iş (pafta çizimi) başlamadan durum yazısı ekrana gelsin.
const nextPaint = () => new Promise((r) => requestAnimationFrame(() => setTimeout(r, 0)))
const SLIDER_KEYS = new Set(['ArrowLeft', 'ArrowRight', 'ArrowUp', 'ArrowDown', 'Home', 'End', 'PageUp', 'PageDown'])
const fmt = (t, v) => `${v.toFixed(t.step < 1 ? 1 : 0)}${t.unit === 'deg' ? '' : ' '}${UNIT[t.unit] ?? t.unit}`

/**
 * @param {object} props
 * @param {Record<string, Blob>} [props.photos] yüklemede seçilen fotoğraflar (slot → dosya); örtüşme modu için.
 *   Verilmezse örtüşme modunda fotoğraf ekrandan seçilir. Fotoğraflar sunucuya gitmez, yalnız tarayıcıda kalır.
 */
export default function Editor({ job, elapsedS, onBack, photos: givenPhotos }) {
  const box = useRef(null)
  const viewer = useRef(null)
  const overlay = useRef(null)
  const glbBuf = useRef(null)
  const history = useMemo(() => createHistory(), [])
  const dragFrom = useRef({})
  const [meta, setMeta] = useState(null)
  const [base, setBase] = useState(null)
  const [values, setValues] = useState({})
  const [active, setActive] = useState(null)
  const [view, setView] = useState('front')
  const [mode, setMode] = useState('single')
  const [curtain, setCurtain] = useState(0.5)
  const [showMeas, setShowMeas] = useState(false)
  const [showDiff, setShowDiff] = useState(false)
  // Örtüşme modu (Efsun'un viewer/overlay.js'i): model, giriş fotoğrafının üstünde, o kameradan.
  const ovBox = useRef(null)
  const ovRef = useRef(null)
  const [showOv, setShowOv] = useState(false)
  const [ovPick, setOvPick] = useState('front')
  const [ovOpacity, setOvOpacity] = useState(0.5)
  const [ovWire, setOvWire] = useState(false)
  const [ovSource, setOvSource] = useState('after')
  const [ovMsg, setOvMsg] = useState(null)
  const [ovPickMsg, setOvPickMsg] = useState(null) // çoklu seçimde eşleşme sonucu
  const [pickedPhotos, setPickedPhotos] = useState({})
  const [faces, setFaces] = useState(null) // topo üçgenleri (viewer.topoFaces), yüklemeden sonra
  const [report, setReport] = useState(null) // report.json (benzerlik karnesi)
  const card = useMemo(() => scorecardRows(report), [report])
  const [exportInfo, setExportInfo] = useState(null)
  const [subject, setSubject] = useState(() => safeSubject(localStorage.getItem('prosicht.subject')))
  const pickSubject = (s) => {
    setSubject(s)
    localStorage.setItem('prosicht.subject', s)
  }
  const [error, setError] = useState(null)
  const [foldWarn, setFoldWarn] = useState(null)
  const [, bump] = useState(0) // geri al düğmelerinin durumu için
  // Olay işleyicileri için güncel değerler (hızlı kaydırmada render beklenmez; slide da anında yazar).
  const valuesRef = useRef(values)
  useEffect(() => {
    valuesRef.current = values
  }, [values])

  // Yükle
  useEffect(() => {
    let cancelled = false
    const v = new Viewer(box.current)
    viewer.current = v
    ;(async () => {
      try {
        const [m, buf] = await Promise.all([
          fetchJson(resolveUrl(job.result.meta_url)),
          fetchArrayBuffer(resolveUrl(job.result.glb_url)),
        ])
        if (cancelled) return
        glbBuf.current = buf
        const b = await v.load(buf.slice(0), m)
        if (cancelled) return
        overlay.current = createMeasureOverlay(v)
        setFaces(v.topoFaces)
        setMeta(m)
        setBase(b)
      } catch (e) {
        setError(`Model yüklenemedi: ${e.message}`)
      }
    })()
    // Benzerlik karnesi: rapor yoksa ya da okunamazsa model yine açılır (yalnız panel "rapor yok" der).
    const reportUrl = job.result?.report_url
    if (reportUrl) {
      fetchJson(resolveUrl(reportUrl))
        .then((r) => !cancelled && setReport(r))
        .catch(() => !cancelled && setReport(null))
    }
    return () => {
      cancelled = true
      overlay.current?.dispose()
      overlay.current = null
      v.dispose()
    }
  }, [job])

  const edited = useMemo(() => (meta && base ? applyTools(base, meta, values) : null), [meta, base, values])
  useEffect(() => {
    if (edited) viewer.current?.setPositions(edited)
  }, [edited])
  useEffect(() => viewer.current?.setMode(mode), [mode])
  useEffect(() => viewer.current?.setCurtain(curtain), [curtain])

  const measBefore = useMemo(() => (meta && base ? measurements(base, meta) : null), [meta, base])
  const measAfter = useMemo(() => (meta && edited ? measurements(edited, meta) : null), [meta, edited])

  // Ölçüm çizgileri (F15): kaydırıcıyla birlikte güncellenir; yalnız açıkken hesaplanır.
  useEffect(() => {
    overlay.current?.setVisible(showMeas)
    if (showMeas && meta && base) {
      overlay.current?.update(base, edited, meta)
      overlay.current?.setView(view)
    }
  }, [showMeas, meta, base, edited, view])
  // Fark haritası (F16): sonrası − öncesi, öncesi yüzey normali boyunca (mm). Kaydırıcıyla anlık güncellenir.
  const baseNormals = useMemo(() => (base && faces ? topoNormals(base, faces) : null), [base, faces])
  const diff = useMemo(() => {
    if (!showDiff || !meta || !edited || !baseNormals) return null
    const signed = signedDisplacement(base, edited, faces, baseNormals)
    const scale = diffScale(signed)
    return { ...scale, colors: diffColors(signed, scale.max, meta.topology.glb_to_topo) }
  }, [showDiff, meta, base, edited, faces, baseNormals])
  useEffect(() => viewer.current?.setDiffColors(diff?.colors ?? null), [diff])

  // Örtüşme: fotoğraflar önce yüklemeden (props), yoksa ekrandan seçilen; seçilen öncelikli.
  // Görünümler: modeli kuran bütün giriş fotoğrafları (eski 5 yuva + p01, p02, …; GOREVLER §9 görev 12).
  const viewsUsed = job?.views_used ?? report?.views_used
  const ovViews = useMemo(() => overlayViews(meta, viewsUsed), [meta, viewsUsed])
  // Karne: fotoğraf başına uyum (görev 12). İş durumundaki views_used yalnız kullanılmama nedeni için.
  const photoList = useMemo(() => photoRows(report, meta, job?.views_used), [report, meta, job])
  const photos = useMemo(
    () => ({ ...normalizePhotos(givenPhotos, ovViews), ...pickedPhotos }),
    [givenPhotos, ovViews, pickedPhotos],
  )
  // Seçili görünüm modelde yoksa (ör. etiketsiz yüklemede "front" yok) öne en yakın görünüm.
  const ovSlot = ovViews.some((v) => v.slot === ovPick) ? ovPick : defaultView(ovViews) ?? ovPick
  const ovLabel = ovViews.find((v) => v.slot === ovSlot)?.label ?? ovSlot
  useEffect(() => {
    if (!showOv || !meta || !base || !ovBox.current) return undefined
    const ov = new Overlay(ovBox.current, viewer.current)
    // Kutuyu yüksekliğe göre boyutla: dikey fotoğraf yatay alanda genişliğe göre boyutlanırsa oran bozulur
    // (aspect-ratio + max-height çakışır) ve model fotoğrafa oturmaz.
    Object.assign(ov.wrap.style, { width: 'auto', height: '100%', maxWidth: '100%' })
    ovRef.current = ov
    return () => {
      ov.dispose()
      ovRef.current = null
    }
  }, [showOv, meta, base])
  const ovCam = inputCamera(meta, ovSlot)
  const ovPhoto = photoForSlot(photos, job, ovSlot)
  const ovHint = !ovCam
    ? 'Bu model için giriş kamerası yok (yedek modelde örtüşme yok).'
    : !ovPhoto
      ? `${ovLabel} fotoğrafını seçin (fotoğraf yalnız tarayıcıda kalır, sunucuya gitmez). Birden çok fotoğrafı birlikte seçerseniz dosya adıyla eşlenir.`
      : null
  useEffect(() => {
    const ov = ovRef.current
    if (!showOv || !ov || !ovCam || !ovPhoto) return undefined
    let stale = false
    const photo = ovPhoto
    const cam = ovCam
    ov.setPhoto(photo, cam)
      .then(({ aspectMismatch }) => {
        if (stale) return
        ov.resize()
        setOvMsg(aspectMismatch ? 'Fotoğrafın en-boy oranı kamerayla uyuşmuyor: yanlış fotoğraf seçilmiş olabilir.' : null)
      })
      .catch((e) => !stale && setOvMsg(`Fotoğraf açılamadı: ${e.message}`))
    return () => {
      stale = true
    }
  }, [showOv, ovCam, ovPhoto])
  useEffect(() => ovRef.current?.setOpacity(ovOpacity), [ovOpacity, showOv])
  useEffect(() => ovRef.current?.setWireframe(ovWire), [ovWire, showOv])
  useEffect(() => ovRef.current?.setSource(ovSource), [ovSource, showOv])
  // Tek dosya: seçili görünüme. Çok dosya: dosya adıyla görünümlere (views_used[].file).
  const pickPhotos = (fileList) => {
    const files = [...(fileList ?? [])]
    if (files.length === 0) return
    if (files.length === 1) {
      setPickedPhotos((p) => ({ ...p, [job?.slots_used?.[ovSlot] ?? ovSlot]: files[0] }))
      return
    }
    const { assigned, unmatched } = matchPhotos(files, ovViews)
    setPickedPhotos((p) => ({ ...p, ...assigned }))
    const n = Object.keys(assigned).length
    setOvPickMsg(unmatched.length
      ? `${n} fotoğraf görünümüyle eşlendi; ${unmatched.length} dosya adı modeldeki fotoğraflarla eşleşmedi (${unmatched.slice(0, 3).join(', ')}${unmatched.length > 3 ? ', …' : ''}).`
      : `${n} fotoğraf görünümüyle eşlendi.`)
  }

  const toggleMeas = () => {
    if (!showMeas && !['right90', 'left90'].includes(view)) goView('right90') // çizgiler profilde okunur
    setShowMeas((s) => !s)
  }

  // Perde tutamacı: görüntüleyicinin üstünde sürüklenebilir dikey çizgi (OrbitControls'a geçmez).
  const startCurtainDrag = (e) => {
    e.preventDefault()
    e.stopPropagation()
    const el = e.currentTarget
    el.setPointerCapture(e.pointerId)
    const rect = box.current.getBoundingClientRect()
    const move = (ev) => setCurtain(Math.min(1, Math.max(0, (ev.clientX - rect.left) / rect.width)))
    const up = () => {
      el.removeEventListener('pointermove', move)
      el.removeEventListener('pointerup', up)
      el.removeEventListener('pointercancel', up)
    }
    el.addEventListener('pointermove', move)
    el.addEventListener('pointerup', up)
    el.addEventListener('pointercancel', up)
  }
  const goView = (id) => {
    setView(id)
    viewer.current?.setView(id, { animate: true })
  }
  const selectTool = (t) => {
    setActive(t.id)
    goView(t.view) // araç seçilince ilgili görünüme geç (F6)
  }
  const setValue = (id, v) => setValues((s) => ({ ...s, [id]: v }))
  // Kaydırıcı: yüzeyi katlayan (ters üçgen) değer uygulanmaz; katlanmadan gidilebilen son değerde
  // durulur ve uyarı gösterilir (ARCH §7.1). Geri al/yinele doğrudan uygulanır; o durumdan çıkış
  // limitToFoldFree'de serbesttir (katlanmayı azaltan hareket).
  const foldCache = useRef({}) // bulunan sınır: aynı araç + aynı öteki değerler için yeniden aranmaz
  const slide = (id, v) => {
    const faces = viewer.current?.topoFaces
    if (!meta || !base || !faces) return setValue(id, v)
    const r = limitToFoldFree(base, meta, faces, valuesRef.current, id, v, foldCache.current)
    const t = toolById(meta, id)
    setFoldWarn(r.limited ? { id, text: `${fmt(t, v)} yüzeyi katlıyor; ${fmt(t, r.value)} değerinde durduruldu.` } : null)
    valuesRef.current = { ...valuesRef.current, [id]: r.value }
    setValue(id, r.value)
  }
  const startDrag = (id) => {
    dragFrom.current[id] ??= valuesRef.current[id] ?? 0
  }
  const commit = (id) => {
    if (!(id in dragFrom.current)) return // sürükleme/tuş başlangıcı yok: kaydedilecek değişiklik yok
    const to = valuesRef.current[id] ?? 0 // uygulanan (sınırlanmış olabilir) değer
    history.commit(id, dragFrom.current[id], to)
    delete dragFrom.current[id]
    bump((x) => x + 1)
  }
  const undo = () => {
    const r = history.undo()
    if (r) setValue(r.tool, r.value)
    setFoldWarn(null)
    bump((x) => x + 1)
  }
  const redo = () => {
    const r = history.redo()
    if (r) setValue(r.tool, r.value)
    setFoldWarn(null)
    bump((x) => x + 1)
  }
  const reset = () => {
    history.reset(values)
    setValues({})
    setFoldWarn(null)
    dragFrom.current = {}
    bump((x) => x + 1)
  }

  const makeChanges = async () => buildChanges({
    meta, job, values, history: history.entries(), base, edited, measBefore, measAfter,
    glbSha256: await sha256Hex(glbBuf.current), maxDisplacementMm: maxDisplacement(base, edited), subject,
  })

  // Pafta görüntüleyicinin geçici durumunu değiştirir (çizgiler, fark haritası); sonra ekrandaki duruma dönülür.
  const makePafta = (changes) => {
    try {
      return buildPafta({ viewer: viewer.current, overlay: overlay.current, meta, base, edited, faces, changes, measBefore, measAfter })
    } finally {
      overlay.current?.setVisible(showMeas)
      if (showMeas) overlay.current?.update(base, edited, meta)
      overlay.current?.setView(view)
      viewer.current?.setDiffColors(diff?.colors ?? null)
    }
  }

  const [busy, setBusy] = useState(null)
  const doExport = async () => {
    setError(null)
    setBusy('Teslim paketi hazırlanıyor…')
    await nextPaint()
    try {
      const changes = await makeChanges()
      // Şema denetimi teslimi ENGELLEMEZ (test üretiminde süre kritik); sorun varsa ekranda yazar.
      const problems = validateChanges(changes, meta)
      const warnings = problems.length ? [`changes.json uyarısı: ${problems.join('; ')}`] : []
      // Pafta üretilemezse paket paftasız gider (teslim engellenmez).
      let pafta = null
      try {
        pafta = makePafta(changes)
      } catch (e) {
        warnings.push(`Pafta üretilemedi, paket paftasız: ${e.message}`)
      }
      const res = await exportPackage(job.job_id, changes, pafta?.base64 ?? null)
      if (res.mock || !res.zip_url) {
        // Mock'ta da teslim biçimini göster: örnek GLB + değişiklikler + pafta.
        if (res.mock && glbBuf.current) {
          downloadBlob(new Blob([glbBuf.current], { type: 'model/gltf-binary' }), `${changes.subject}_original.glb`)
        }
        downloadJson(changes, `${changes.subject}_changes.json`)
        if (pafta) downloadBlob(pafta.blob, pafta.filename)
      } else {
        // Zip doğrudan iner (demoda ayrıca bağlantıya tıklamak gerekmesin). Adres backend'e çözülür:
        // geliştirmede arayüz 5173, backend 8000 portunda; "/api/..." olduğu gibi kullanılırsa yanlış sunucuya gider.
        try {
          const zip = await fetchArrayBuffer(resolveUrl(res.zip_url))
          downloadBlob(new Blob([zip], { type: 'application/zip' }), `${changes.subject}_teslim.zip`)
        } catch (e) {
          warnings.push(`Zip otomatik inmedi (${e.message}); aşağıdaki bağlantıyı kullanın.`)
        }
      }
      setExportInfo({ ...res, subject: changes.subject })
      if (warnings.length) setError(warnings.join(' · '))
    } catch (e) {
      setError(`Dışa aktarılamadı: ${e.message}`)
    } finally {
      setBusy(null)
    }
  }

  const doPafta = async () => {
    setError(null)
    setBusy('Pafta hazırlanıyor…')
    await nextPaint()
    try {
      const pafta = makePafta(await makeChanges())
      downloadBlob(pafta.blob, pafta.filename)
    } catch (e) {
      setError(`Pafta üretilemedi: ${e.message}`)
    } finally {
      setBusy(null)
    }
  }

  const groups = meta ? ['temel', 'ek'].map((lv) => [lv, meta.tools.filter((t) => t.level === lv)]) : []
  // Cerrahi eşlik önerileri: araç eşiği geçince altında görünür; düğme hedef aracı açar (değeri kullanıcı seçer)
  const companions = meta ? activeCompanions(values, meta.tools) : []
  const openTool = (id) => {
    const t = toolById(meta, id)
    if (!t) return
    selectTool(t)
    document.getElementById(`tool-${id}`)?.scrollIntoView({ behavior: 'smooth', block: 'center' })
  }

  return (
    <section className="editor">
      <div className="viewer-col">
        <div className="viewer" ref={box}>
          {mode === 'curtain' && (
            <div className="curtain-handle" style={{ left: `${curtain * 100}%` }}
              role="slider" tabIndex={0} aria-label="Perde (öncesi solda, sonrası sağda)"
              aria-valuemin={0} aria-valuemax={100} aria-valuenow={Math.round(curtain * 100)}
              onPointerDown={startCurtainDrag}
              onKeyDown={(e) => {
                const d = { ArrowLeft: -0.02, ArrowRight: 0.02, Home: -1, End: 1 }[e.key]
                if (d) { e.preventDefault(); setCurtain((c) => Math.min(1, Math.max(0, c + d))) }
              }}>
              <span className="knob" aria-hidden="true">⟷</span>
            </div>
          )}
          {mode !== 'single' && <span className="tag left">Öncesi</span>}
          <span className="tag right">{mode === 'single' ? 'Sonrası (düzenlenmiş)' : 'Sonrası'}</span>
          {diff && (
            <div className={`diff-legend ${mode === 'single' ? '' : 'right'}`} role="img"
              aria-label={`Fark haritası lejantı: mavi içeri, kırmızı dışarı, ölçek artı eksi ${diff.max} milimetre`}>
              <div className="diff-title">Fark haritası: sonrası − öncesi (mm)</div>
              <div className="diff-bar" style={{ background: legendGradient() }} />
              <div className="diff-ticks"><span>−{diff.max}</span><span>0</span><span>+{diff.max}</span></div>
              <div className="diff-ticks sub"><span>içeri (küçültme)</span><span>dışarı (büyütme)</span></div>
              <div className="diff-peak">
                {diff.peak === 0 ? 'Değişiklik yok' : (
                  <>
                    <span>En çok içeri: {diff.inward < -0.05 ? `−${Math.abs(diff.inward).toFixed(1)} mm` : '—'}</span>
                    <span>En çok dışarı: {diff.outward > 0.05 ? `+${diff.outward.toFixed(1)} mm` : '—'}</span>
                  </>
                )}
              </div>
            </div>
          )}
          {showOv && (
            <div className="ov-layer">
              <div className="ov-host" ref={ovBox} />
              {(ovHint ?? ovMsg) && <p className="ov-msg" role="status">{ovHint ?? ovMsg}</p>}
              <span className="tag left">Fotoğraf + model ({ovLabel}, {ovSource === 'after' ? 'sonrası' : 'öncesi'})</span>
            </div>
          )}
        </div>
        {showOv && (
          <div className="toolbar ov-controls">
            {ovViews.length <= OV_BUTTON_MAX ? (
              ovViews.map((v) => (
                <button key={v.slot} className={ovSlot === v.slot ? 'on' : ''} onClick={() => setOvPick(v.slot)}
                  title={v.file ?? undefined}>{v.label}</button>
              ))
            ) : (
              <label>Fotoğraf{' '}
                <select value={ovSlot} onChange={(e) => setOvPick(e.target.value)} aria-label="Karşılaştırılacak fotoğraf">
                  {ovViews.map((v) => (
                    <option key={v.slot} value={v.slot}>
                      {v.label}{photoForSlot(photos, job, v.slot) ? '' : ' (fotoğraf seçilmedi)'}
                    </option>
                  ))}
                </select>
                <span className="ov-count">{ovViews.length} fotoğraf</span>
              </label>
            )}
            <span className="sep" />
            <label>Saydamlık{' '}
              <input type="range" min="0" max="1" step="0.05" value={ovOpacity}
                onChange={(e) => setOvOpacity(+e.target.value)} aria-label="Model saydamlığı" />
            </label>
            <label><input type="checkbox" checked={ovWire} onChange={(e) => setOvWire(e.target.checked)} /> Tel kafes</label>
            <button className={ovSource === 'before' ? 'on' : ''} onClick={() => setOvSource('before')}>Öncesi</button>
            <button className={ovSource === 'after' ? 'on' : ''} onClick={() => setOvSource('after')}>Sonrası</button>
            <label className="ov-pick">Fotoğraf seç{' '}
              <input type="file" multiple accept="image/jpeg,image/png,image/heic" onChange={(e) => pickPhotos(e.target.files)} />
            </label>
            {ovPickMsg && <span className="ov-count" role="status">{ovPickMsg}</span>}
          </div>
        )}
        <div className="toolbar">
          {Object.entries(VIEW_LABELS).map(([id, label]) => (
            <button key={id} className={view === id ? 'on' : ''} onClick={() => goView(id)}>{label}</button>
          ))}
          {extraViewIds(meta).map((id) => (
            <button key={id} className={`extra${view === id ? ' on' : ''}`} onClick={() => goView(id)}
              title="Ekranda bakmak için; paftada 6 standart görünüm var">{EXTRA_VIEWS[id].label}</button>
          ))}
          <span className="sep" />
          {[['single', 'Tek'], ['side', 'Yan yana'], ['curtain', 'Perde']].map(([id, label]) => (
            <button key={id} className={mode === id ? 'on' : ''} onClick={() => setMode(id)}>{label}</button>
          ))}
          <span className="sep" />
          <button className={showMeas ? 'on' : ''} onClick={toggleMeas} disabled={!meta}>Ölçüm çizgileri</button>
          <button className={showDiff ? 'on' : ''} onClick={() => setShowDiff((s) => !s)} disabled={!meta}>Fark haritası</button>
          <button className={showOv ? 'on' : ''} onClick={() => setShowOv((s) => !s)} disabled={!meta || ovViews.length === 0}
            title={ovViews.length === 0 ? 'Bu modelde giriş kamerası yok' : 'Modeli giriş fotoğrafının üstünde göster'}>
            Fotoğrafla karşılaştır
          </button>
        </div>
      </div>

      <aside className="panel">
        <div className="meta-line">
          <span className={`level ${job.level}`}>{job.level}</span>
          {elapsedS != null && <span>{elapsedS.toFixed(1)} sn’de üretildi</span>}
          {USE_MOCK && <span className="mock">mock</span>}
        </div>
        {job.warnings?.map((w) => <p key={w.code} className={`warn ${w.severity}`}>{w.message}</p>)}

        <details className="scorecard" open>
          <summary>Benzerlik karnesi</summary>
          {card.rows.length > 0 && (
            <dl>
              {card.rows.map((r) => (
                <div key={r.id} className="sc-row" title={r.help}>
                  <dt>{r.label}</dt>
                  <dd>
                    {r.status && (
                      <span className={`sc-status ${r.status}`}>
                        <span className="dot" aria-hidden="true" />{STATUS_LABEL[r.status]}
                      </span>
                    )}
                    <span className="sc-value">{r.value}</span>
                  </dd>
                </div>
              ))}
            </dl>
          )}
          {photoList.length > 0 && (
            <details className="sc-photos">
              <summary>
                Fotoğraf başına uyum ({photoList.filter((r) => r.used).length}/{photoList.length} fotoğraf kullanıldı)
              </summary>
              <table>
                <tbody>
                  {photoList.map((r) => (
                    <tr key={r.slot} className={r.used ? '' : 'unused'} title={`${r.file ?? r.slot}: ${r.help}`}>
                      <th scope="row">{r.label}</th>
                      <td className="kind">{r.kind}</td>
                      <td>
                        {r.status && (
                          <span className={`sc-status ${r.status}`}>
                            <span className="dot" aria-hidden="true" />{STATUS_LABEL[r.status]}
                          </span>
                        )}{' '}
                        <span className="sc-value">{r.value}</span>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
              <p className="hint small">
                Bu sayılar modele giren fotoğraflarda ölçüldü (fit uyumu). Fotoğrafı modelden saklayıp ölçen bağımsız
                test: saklı görünüm tablosu (sunum).
              </p>
            </details>
          )}
          {card.note && <p className="hint small">{card.note}</p>}
          {card.rows.length > 0 && (
            <p className="hint small">Açıklama için satırın üstüne gelin. "iyi/orta/zayıf" takımın kalite eşiğidir, klinik yargı değildir.</p>
          )}
        </details>

        {groups.map(([lv, tools]) => (
          <div key={lv} className="tool-group">
            <h3>{lv === 'temel' ? 'Temel araçlar' : 'Ek araçlar'}</h3>
            {tools.map((t) => (
              <div key={t.id} id={`tool-${t.id}`} className={`tool ${active === t.id ? 'active' : ''}`} onClick={() => selectTool(t)}>
                <div className="tool-head">
                  <span>{t.label}</span>
                  <span className="val">{fmt(t, values[t.id] ?? 0)}</span>
                </div>
                <input type="range" min={t.min} max={t.max} step={t.step} value={values[t.id] ?? 0}
                  onPointerDown={() => { selectTool(t); startDrag(t.id) }}
                  onKeyDown={(e) => { if (SLIDER_KEYS.has(e.key)) { selectTool(t); startDrag(t.id) } }}
                  onChange={(e) => slide(t.id, +e.target.value)}
                  onPointerUp={() => commit(t.id)}
                  onKeyUp={(e) => SLIDER_KEYS.has(e.key) && commit(t.id)}
                  onBlur={() => commit(t.id)} />
                {foldWarn?.id === t.id && <p className="warn warn" role="status">{foldWarn.text}</p>}
                {companions.filter((c) => c.when.tool === t.id).map((c) => (
                  <div key={c.id} className="companion" role="note">
                    <p>{c.text}</p>
                    <div className="companion-row">
                      <button type="button" onClick={(e) => { e.stopPropagation(); openTool(c.target) }}>{c.action} →</button>
                      {c.sources.map((src) => (
                        <a key={src.url} href={src.url} target="_blank" rel="noreferrer" onClick={(e) => e.stopPropagation()}>{src.label}</a>
                      ))}
                    </div>
                  </div>
                ))}
              </div>
            ))}
          </div>
        ))}

        <div className="row">
          <button onClick={undo} disabled={!history.canUndo()}>Geri al</button>
          <button onClick={redo} disabled={!history.canRedo()}>Yinele</button>
          <button onClick={reset}>Sıfırla</button>
        </div>

        {measBefore && (
          <>
            <table className="meas">
              <thead><tr><th /><th>Öncesi</th><th>Sonrası</th><th>Tipik</th><th>Estetik hedef</th></tr></thead>
              <tbody>
                {Object.entries(MEASUREMENT_LABELS).map(([k, label]) => {
                  const { typical, aesthetic } = MEASUREMENT_REFS[k]
                  const hit = inAestheticTarget(k, measAfter?.[k])
                  return (
                    <tr key={k}>
                      <td>{label}</td>
                      <td className={measurementStatus(k, measBefore[k]) ?? ''}>{measBefore[k]}</td>
                      <td className={measurementStatus(k, measAfter?.[k]) ?? ''}>{measAfter?.[k]}</td>
                      <td className="ref" title={typical?.note}>{bandText(typical)}</td>
                      <td className={`ref ${hit ? 'hit' : ''}`} title={aesthetic?.note}>
                        {bandText(aesthetic)}{hit ? ' ✓' : ''}
                      </td>
                    </tr>
                  )
                })}
              </tbody>
            </table>
            <p className="hint small">
              Renk tipik aralığa göre (nüfus ortalaması ± 1 SS): yeşil içinde, turuncu dışında. ✓: sonrası
              estetik hedefte. Kaynak için aralığın üstüne gelin. Bilgi amaçlıdır, klinik tavsiye değildir.
            </p>
          </>
        )}

        <div className="row">
          {/* Test üretiminde 3 kişi: dosya adları kisiN_* olur (§8.13). Seçim tarayıcıda hatırlanır. */}
          <label className="subject">
            Kişi{' '}
            <select value={subject} onChange={(e) => pickSubject(e.target.value)} aria-label="Teslim edilen kişi">
              {SUBJECTS.map((s) => <option key={s} value={s}>{s}</option>)}
            </select>
          </label>
          <button className="primary" onClick={doExport} disabled={!meta || !!busy}>
            {USE_MOCK ? 'Örnek teslim dosyalarını indir' : 'Teslim paketini indir'}
          </button>
          <button onClick={doPafta} disabled={!meta || !!busy}>Pafta (PDF)</button>
          <button onClick={onBack}>Yeni kişi</button>
        </div>
        {busy && <p className="hint" role="status">{busy}</p>}
        {exportInfo?.zip_url && (
          <a href={resolveUrl(exportInfo.zip_url)} download={`${exportInfo.subject}_teslim.zip`}>
            {exportInfo.subject}_teslim.zip ({exportInfo.files.join(', ')})
          </a>
        )}
        {error && <p className="error">{error}</p>}
      </aside>
    </section>
  )
}
