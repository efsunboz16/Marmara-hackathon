---
name: sync
description: Main branch ile senkronize olur ve çakışmaları çözer. Kullanım: /sync
---
1. `git status` ile commit edilmemiş değişiklik var mı bak; varsa kullanıcıya sor.
2. `git fetch` ve `git merge origin/main` yap.
3. Çakışma varsa her birini açıkla, CLAUDE.md'deki API sözleşmesine göre çözüm öner, onayla uygula.
4. Testleri çalıştır ve sonucu raporla.
