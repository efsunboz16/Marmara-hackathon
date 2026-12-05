// Düzenleme ekranı: görüntüleyici + 12 araç + karşılaştırma + teslim (F5-F12).
// Sahip: Talha (GOREVLER §6.2; görüntüleyici, düzen, araç mantığı).
import { useEffect, useMemo, useRef, useState } from 'react'
import { exportPackage, fetchArrayBuffer, fetchJson, resolveUrl, USE_MOCK } from '../api'
import { buildChanges, downloadJson, sha256Hex } from '../features/exportPackage'
import { createMeasureOverlay } from '../features/measureOverlay'
import { createHistory } from '../tools/history'
import { MEASUREMENT_LABELS, MEASUREMENT_REFS, measurements, measurementStatus } from '../tools/measure'
import { applyTools, maxDisplacement } from '../tools/noseTools'
import { VIEW_LABELS } from '../viewer/cameras'
import { Viewer } from '../viewer/Viewer'

export default function Editor({ job, elapsedS, onBack }) {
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
  const [exportInfo, setExportInfo] = useState(null)
  const [error, setError] = useState(null)
  const [, bump] = useState(0) // geri al düğmelerinin durumu için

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
        setMeta(m)
        setBase(b)
      } catch (e) {
        setError(`Model yüklenemedi: ${e.message}`)
      }
    })()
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
  const toggleMeas = () => {
    if (!showMeas && !['right90', 'left90'].includes(view)) goView('right90') // çizgiler profilde okunur
    setShowMeas((s) => !s)
  }

  const goView = (id) => {
    setView(id)
    viewer.current?.setView(id)
  }
  const selectTool = (t) => {
    setActive(t.id)
    goView(t.view) // araç seçilince ilgili görünüme geç (F6)
  }
  const setValue = (id, v) => setValues((s) => ({ ...s, [id]: v }))
  const commit = (id, to) => {
    history.commit(id, dragFrom.current[id] ?? 0, to)
    delete dragFrom.current[id]
    bump((x) => x + 1)
  }
  const undo = () => {
    const r = history.undo()
    if (r) setValue(r.tool, r.value)
    bump((x) => x + 1)
  }
  const redo = () => {
    const r = history.redo()
    if (r) setValue(r.tool, r.value)
    bump((x) => x + 1)
  }
  const reset = () => {
    history.reset(values)
    setValues({})
    bump((x) => x + 1)
  }

  const doExport = async () => {
    setError(null)
    try {
      const changes = buildChanges({
        meta, job, values, history: history.entries(), base, edited, measBefore, measAfter,
        glbSha256: await sha256Hex(glbBuf.current), maxDisplacementMm: maxDisplacement(base, edited),
      })
      // TODO(Üye4): pafta.js ile PDF üret ve ikinci argüman olarak gönder.
      const res = await exportPackage(job.job_id, changes, null)
      if (res.mock || !res.zip_url) downloadJson(changes, 'kisi1_changes.json')
      setExportInfo(res)
    } catch (e) {
      setError(`Dışa aktarılamadı: ${e.message}`)
    }
  }

  const groups = meta ? ['temel', 'ek'].map((lv) => [lv, meta.tools.filter((t) => t.level === lv)]) : []

  return (
    <section className="editor">
      <div className="viewer-col">
        <div className="viewer" ref={box}>
          {mode === 'curtain' && (
            <input className="curtain" type="range" min="0" max="1" step="0.001" value={curtain}
              onChange={(e) => setCurtain(+e.target.value)} aria-label="Perde" />
          )}
          {mode !== 'single' && <span className="tag left">Öncesi</span>}
          {mode !== 'single' && <span className="tag right">Sonrası</span>}
        </div>
        <div className="toolbar">
          {Object.entries(VIEW_LABELS).map(([id, label]) => (
            <button key={id} className={view === id ? 'on' : ''} onClick={() => goView(id)}>{label}</button>
          ))}
          <span className="sep" />
          {[['single', 'Tek'], ['side', 'Yan yana'], ['curtain', 'Perde']].map(([id, label]) => (
            <button key={id} className={mode === id ? 'on' : ''} onClick={() => setMode(id)}>{label}</button>
          ))}
          <span className="sep" />
          <button className={showMeas ? 'on' : ''} onClick={toggleMeas} disabled={!meta}>Ölçüm çizgileri</button>
        </div>
      </div>

      <aside className="panel">
        <div className="meta-line">
          <span className={`level ${job.level}`}>{job.level}</span>
          {elapsedS != null && <span>{elapsedS.toFixed(1)} sn’de üretildi</span>}
          {USE_MOCK && <span className="mock">mock</span>}
        </div>
        {job.warnings?.map((w) => <p key={w.code} className={`warn ${w.severity}`}>{w.message}</p>)}

        {groups.map(([lv, tools]) => (
          <div key={lv} className="tool-group">
            <h3>{lv === 'temel' ? 'Temel araçlar' : 'Ek araçlar'}</h3>
            {tools.map((t) => (
              <div key={t.id} className={`tool ${active === t.id ? 'active' : ''}`} onClick={() => selectTool(t)}>
                <div className="tool-head">
                  <span>{t.label}</span>
                  <span className="val">{(values[t.id] ?? 0).toFixed(t.step < 1 ? 1 : 0)} {t.unit}</span>
                </div>
                <input type="range" min={t.min} max={t.max} step={t.step} value={values[t.id] ?? 0}
                  onPointerDown={() => { dragFrom.current[t.id] ??= values[t.id] ?? 0 }}
                  onChange={(e) => setValue(t.id, +e.target.value)}
                  onPointerUp={(e) => commit(t.id, +e.target.value)}
                  onKeyUp={(e) => commit(t.id, +e.target.value)} />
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
              <thead><tr><th /><th>Öncesi</th><th>Sonrası</th><th>Referans</th></tr></thead>
              <tbody>
                {Object.entries(MEASUREMENT_LABELS).map(([k, label]) => {
                  const ref = MEASUREMENT_REFS[k]
                  return (
                    <tr key={k}>
                      <td>{label}</td>
                      <td className={measurementStatus(k, measBefore[k]) ?? ''}>{measBefore[k]}</td>
                      <td className={measurementStatus(k, measAfter?.[k]) ?? ''}>{measAfter?.[k]}</td>
                      <td className="ref" title={ref?.note}>{ref ? `${ref.min}–${ref.max}` : '—'}</td>
                    </tr>
                  )
                })}
              </tbody>
            </table>
            <p className="hint small">Yeşil: referans aralığında, turuncu: dışında. Bilgi amaçlıdır, klinik tavsiye değildir.</p>
          </>
        )}

        <div className="row">
          <button className="primary" onClick={doExport} disabled={!meta}>Teslim paketini indir</button>
          <button onClick={onBack}>Yeni kişi</button>
        </div>
        {exportInfo?.zip_url && <a href={exportInfo.zip_url} download>export.zip ({exportInfo.files.join(', ')})</a>}
        {error && <p className="error">{error}</p>}
      </aside>
    </section>
  )
}
