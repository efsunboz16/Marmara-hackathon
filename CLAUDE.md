@AGENTS.md

## Claude Code'a özel
Proje bilgisi ve kurallar yukarıdaki AGENTS.md'den gelir; burada yalnızca Claude Code'a özel araçlar var. Proje kuralını buraya değil AGENTS.md'ye yaz.

### Slash komutları (`.claude/skills/`)
- `/mimari-kurulu <konu>`: derin araştırma + 3 bağımsız mimari + red-team + judge → `docs/ARCHITECTURE.md`. Yalnızca Claude'da var.
- `/feature <özellik>`: plan → onay → kod → tester → reviewer → commit önerisi.
- `/sync`: main ile birleştir, çakışmaları API sözleşmesine göre çöz.
- `/devir [kaydet|yukle]`: ilerleme notu kaydet / kaldığın yerden devam et. Kaydettikten sonra bağlam doluysa `/clear`.
- `/demo-kontrol`: demo öncesi uçtan uca kontrol.
- `/capraz-review <branch>`: Codex'in yazdığı branch'i merge öncesi incele.

### Subagent'lar (`.claude/agents/`)
- `architect` (API sözleşmesi, veri modeli), `researcher`, `tester`, `reviewer`.
- `pitch-coach`: son 6 saatte sunum metni, slayt taslağı, jüri soru-cevap.
- Mimari kurulu (`council/`): `sota-scout`, `problem-scout`, `architect-bold`, `architect-pragmatic`, `architect-ai-native`, `red-team`, `judge`.
