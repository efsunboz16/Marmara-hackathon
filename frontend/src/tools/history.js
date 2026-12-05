// Geri al / yinele / sıfırla geçmişi (ARCHITECTURE §12.7 history). Sahip: Üye4.
// Kayıt kaydırıcı BIRAKILINCA (commit) yapılır, sürüklerken değil.
// Geri alma da bir kayıttır: changes.json history'sine from/to ters olarak düşer.

/** Yerel saat, ofsetli ISO 8601 (ör. 2026-12-06T12:41:10+03:00). Ekran kaydındaki saatle karşılaştırılabilir. */
export function localIso(d = new Date()) {
  const p = (n) => String(Math.abs(n)).padStart(2, '0')
  const off = -d.getTimezoneOffset()
  const sign = off >= 0 ? '+' : '-'
  return `${d.getFullYear()}-${p(d.getMonth() + 1)}-${p(d.getDate())}T${p(d.getHours())}:${p(d.getMinutes())}:${p(d.getSeconds())}`
    + `${sign}${p(Math.trunc(off / 60))}:${p(off % 60)}`
}

export function createHistory(now = () => localIso()) {
  const log = [] // changes.json history: {seq, tool, from, to, t}
  const undoStack = []
  const redoStack = []
  let seq = 0

  const record = (tool, from, to) => {
    const e = { seq: ++seq, tool, from, to, t: now() }
    log.push(e)
    return e
  }

  return {
    /** Kaydırıcı bırakıldı: değer from → to. */
    commit(tool, from, to) {
      if (from === to) return null
      redoStack.length = 0
      undoStack.push({ tool, from, to })
      return record(tool, from, to)
    },
    /** → {tool, value} (uygulanacak değer) veya null */
    undo() {
      const op = undoStack.pop()
      if (!op) return null
      redoStack.push(op)
      record(op.tool, op.to, op.from)
      return { tool: op.tool, value: op.from }
    },
    redo() {
      const op = redoStack.pop()
      if (!op) return null
      undoStack.push(op)
      record(op.tool, op.from, op.to)
      return { tool: op.tool, value: op.to }
    },
    /** Tüm araçları sıfırla; values: mevcut {tool: değer}. Her değişen araç için kayıt düşer. */
    reset(values) {
      for (const [tool, v] of Object.entries(values)) {
        if (v) {
          undoStack.push({ tool, from: v, to: 0 })
          record(tool, v, 0)
        }
      }
      redoStack.length = 0
    },
    canUndo: () => undoStack.length > 0,
    canRedo: () => redoStack.length > 0,
    entries: () => log.slice(),
  }
}
