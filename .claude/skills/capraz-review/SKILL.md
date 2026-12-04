---
name: capraz-review
description: Başka bir AI aracının (Claude veya Codex) yazdığı branch'i merge öncesi inceler. Kullanım: capraz-review <branch-adı>
---
1. `git fetch` yap, `git diff main...<branch>` ile değişiklikleri al.
2. AGENTS.md'deki kurallar ve API sözleşmesine göre incele.
3. Sadece gerçek sorunları listele: `dosya:satır — sorun — öneri`. Öncelik: (1) çalışmayı bozan hatalar, (2) API sözleşmesi ihlali, (3) güvenlik, (4) demo'da sorun çıkaracak kenar durumlar.
4. Sorun yoksa "Merge'e uygun" yaz. Kod değiştirme; sadece raporla.
