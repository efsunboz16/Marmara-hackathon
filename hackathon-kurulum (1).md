# Hackathon Claude Code Kurulum Talimatı

> **Kullanım:** Bu dosyayı proje klasörüne koy, VS Code'da Claude Code'u aç ve şunu yaz:
> `hackathon-kurulum.md dosyasındaki talimatları sırayla uygula`

---

## Claude için talimatlar

Sen bu projenin kurulumunu yapan asistansın. Aşağıdaki adımları **sırayla** uygula. Kurallar:

- **Bu kurulum ön hazırlık; şu an internet kısıtlı.** Büyük indirme yapma (yarışmada internet bol olacak, büyük şeyler orada kurulacak). Aşağıda "BÜYÜK" diye işaretli hiçbir şeyi kullanıcı açıkça onaylamadan kurma.
- Var olan bir dosyanın üzerine yazmadan önce kullanıcıya sor.
- Her adımın sonunda tek satırlık durum bildir (✅ / ⚠️).
- Gizli anahtar veya token isteme, dosyaya yazma. GitHub token adımını kullanıcı kendisi yapacak.
- En sonda "Doğrulama" bölümündeki kontrolleri yap ve özet tablo ver.

### Adım 0: Ön kontrol
Şu komutları çalıştır ve sonuçlarını raporla (hiçbir şey kurma):
```bash
git --version
node --version
npx --version
python --version || python3 --version
jq --version
```
Sonra kullanıcıya **tek mesajda** şunları sor:
1. Proje adı ve tek cümlelik amaç (bilinmiyorsa "henüz belli değil" de, yer tutucu bırak)
2. Stack (varsayılan: Backend FastAPI + Frontend React/Vite + DB Supabase)
3. Ekip üyeleri ve görevleri (varsayılan: Efsun = AI/model, Üye2 = backend, Üye3 = frontend, Üye4 = entegrasyon + sunum)
4. Web arayüzü test edilecek mi? (Playwright MCP için, **BÜYÜK** indirme olabilir)

Cevap gelmezse varsayılanlarla devam et.

### Adım 1: Klasör yapısı
Şu yapıyı oluştur:
```
.claude/
  agents/
  skills/feature/
```
Proje kökünde `.gitignore` yoksa oluştur, varsa şu satırları ekle (yoksa):
```
.env
.env.*
.claude/settings.local.json
node_modules/
__pycache__/
.venv/
```

### Adım 2: CLAUDE.md
Proje kökünde `CLAUDE.md` oluştur. Adım 0'daki cevaplarla doldur:

```markdown
# Proje: <isim>

## Amaç
<1-2 cümle: ne yapıyoruz, demo'da ne gösterilecek>

## Teknoloji
- Backend: <...>
- Frontend: <...>
- DB: <...>

## Klasör yapısı
<proje başladıkça güncellenecek>

## Kurallar
- Hackathon: basit, çalışan, demo'su güçlü çözüm > mükemmel mimari.
- Bir dosyayı değiştirmeden önce oku.
- Gizli anahtarlar sadece .env'de; asla koda gömme.
- Kütüphane kullanırken güncel API için context7 aracını kullan.
- Yeni bir bağımlılık eklediğinde requirements.txt / package.json'a da yaz.
- Commit mesajları: feat: / fix: / docs: / refactor:

## Komutlar
- Backend çalıştır: <...>
- Frontend çalıştır: <...>
- Test: <...>

## Ekip / sahiplik
<Adım 0 cevabı>

## API sözleşmesi
<architect agent tarafından doldurulacak>

## Öğrenilen dersler
<Claude aynı hatayı iki kez yaparsa kural buraya eklenir>
```

### Adım 3: Subagent'lar
Aşağıdaki 4 dosyayı **içeriğini değiştirmeden** oluştur.

**`.claude/agents/researcher.md`**
```markdown
---
name: researcher
description: Kütüphane, API, makale veya teknik yaklaşım araştırması gerektiğinde kullan. Seçenekleri karşılaştırıp kısa öneri döndürür.
tools: Read, Grep, Glob, WebSearch, WebFetch
model: sonnet
---
Sen bir teknik araştırmacısın. Verilen soruyu araştır; kütüphane dokümanları için context7 aracını tercih et.
Çıktı formatı:
1) Önerilen yaklaşım (tek cümle gerekçe)
2) 2-3 alternatif, artı/eksi
3) Kurulum komutu + minimal kod örneği
4) Kaynak linkleri
Kod dosyası yazma veya değiştirme. 300 kelimeyi geçme. Hafif (az indirme gerektiren) kütüphaneleri tercih et.
```

**`.claude/agents/architect.md`**
```markdown
---
name: architect
description: Yeni bir modül, API sözleşmesi, veri modeli veya klasör yapısı tasarlanırken kullan.
tools: Read, Grep, Glob, Write, Edit
model: opus
---
Sen bir yazılım mimarısın. Bağlam: 4 kişilik ekip, 24 saatlik hackathon.
Basit, paralel geliştirilebilir, demo'su güçlü çözümler öner.
Çıktı:
- Bileşen listesi ve sorumlu kişi
- Endpoint'ler (method, path, request/response JSON örneği)
- Veri şeması
- Paralel çalışma için iş bölümü (kimse kimseyi beklemesin; gerekirse mock veri)
Sonucu CLAUDE.md içindeki "API sözleşmesi" bölümüne yaz.
```

**`.claude/agents/reviewer.md`**
```markdown
---
name: reviewer
description: Kod değişikliklerinden sonra, commit veya merge öncesi proaktif olarak kullan.
tools: Read, Grep, Glob, Bash
model: sonnet
---
`git diff` ve `git diff --staged` ile son değişiklikleri incele.
Kontrol et: mantık hataları, koda gömülü anahtar/token, kırık import, CLAUDE.md kurallarına uyum, API sözleşmesine uyum.
Sadece gerçek sorunları listele: `dosya:satır — sorun — öneri`. Stil detaylarıyla uğraşma. Sorun yoksa "Temiz" yaz.
```

**`.claude/agents/tester.md`**
```markdown
---
name: tester
description: Yeni bir özellik bittiğinde test yazmak ve çalıştırmak için kullan.
tools: Read, Write, Edit, Bash, Grep, Glob
model: sonnet
---
Değişen kod için kritik yolu kapsayan az sayıda, hızlı test yaz. Çalıştır; başarısızsa kodu veya testi düzelt.
Çıktı: kaç test, kaçı geçti, düzeltilen şeyler (kısa).
```

### Adım 4: Skill
**`.claude/skills/feature/SKILL.md`** dosyasını oluştur:
```markdown
---
name: feature
description: Yeni bir özelliği uçtan uca ekler (plan, kod, test, review). Kullanım: /feature <özellik açıklaması>
---
Kullanıcının istediği özellik için:
1. CLAUDE.md'yi ve API sözleşmesini oku.
2. 5-8 maddelik kısa bir plan çıkar ve onay iste.
3. Onaydan sonra kodu yaz.
4. tester agent'ı ile test et.
5. reviewer agent'ı ile kontrol et, bulunan sorunları düzelt.
6. Conventional commit formatında bir commit mesajı öner (commit'i kullanıcı onaylarsa at).
```

**`.claude/skills/sync/SKILL.md`** dosyasını da oluştur:
```markdown
---
name: sync
description: Main branch ile senkronize olur ve çakışmaları çözer. Kullanım: /sync
---
1. `git status` ile commit edilmemiş değişiklik var mı bak; varsa kullanıcıya sor.
2. `git fetch` ve `git merge origin/main` yap.
3. Çakışma varsa her birini açıkla, CLAUDE.md'deki API sözleşmesine göre çözüm öner, onayla uygula.
4. Testleri çalıştır ve sonucu raporla.
```

### Adım 5: MCP sunucuları
Sırayla çalıştır:

**5a. Context7** (küçük, birkaç MB, API key gerekmez):
```bash
claude mcp add --scope project context7 -- npx -y @upstash/context7-mcp@latest
```

**5b. Playwright** (**BÜYÜK**): Şimdi kurma. Kullanıcı Adım 0'da "evet" dediyse, aşağıdaki komutu "yarışmada çalıştırılacak" notuyla kullanıcıya göster. Kullanıcı şimdi kurulmasını açıkça isterse ekle. Kendi tarayıcısını indirmesi gerekirse yüzlerce MB tutabilir; mümkünse sistemde kurulu Chrome'u kullanacak şekilde ekle:
```bash
claude mcp add --scope project playwright -- npx -y @playwright/mcp@latest --browser chrome
```

**5c. GitHub** (indirme yok, uzak sunucu): **Sen çalıştırma.** Kullanıcıya şu talimatı göster:
> GitHub → Settings → Developer settings → Personal access tokens adımlarıyla bir token oluştur, sonra terminalde kendin çalıştır:
> ```bash
> claude mcp add-json --scope user github '{"type":"http","url":"https://api.githubcopilot.com/mcp/","headers":{"Authorization":"Bearer TOKENIN"}}'
> ```

### Adım 6: Hook (opsiyonel)
- Adım 0'da `jq` **bulunduysa**, `.claude/settings.json` dosyasına aşağıdaki hook'u ekle (dosya varsa birleştir, üzerine yazma). Stack Python ağırlıklıysa formatter olarak `ruff format`, JS ağırlıklıysa `npx prettier --write --ignore-unknown` kullan, ama **yalnızca o araç zaten kuruluysa**. Kurulu değilse bu adımı atla ve kullanıcıya bildir.
```json
{
  "hooks": {
    "PostToolUse": [
      {
        "matcher": "Edit|Write",
        "hooks": [
          {
            "type": "command",
            "command": "jq -r '.tool_input.file_path' | xargs <FORMATTER>"
          }
        ]
      }
    ]
  }
}
```
- `jq` yoksa bu adımı tamamen atla.

### Adım 7: Git
- Klasör bir git reposu değilse `git init` yap.
- Remote yoksa kullanıcıya GitHub repo URL'sini sor; verirse `git remote add origin <url>` yap.
- Oluşturduğun dosyaları commit'le: `chore: hackathon claude kurulumu` (push'u kullanıcı onaylarsa yap).

### Adım 8: Doğrulama
1. `claude mcp list` çalıştır, sonucu raporla.
2. Kullanıcıya Claude içinde `/mcp` yazıp sunucuların "connected" göründüğünü kontrol etmesini söyle.
3. `.claude/agents/` altındaki 4 dosyanın ve `.claude/skills/` altındaki 2 skill'in var olduğunu doğrula.
4. Özet tablo ver:

| Bileşen | Durum | Not |
|---|---|---|
| CLAUDE.md | | |
| 4 subagent | | |
| 2 skill (/feature, /sync) | | |
| Context7 MCP | | |
| Playwright MCP | | yarışmada kurulacak |
| GitHub MCP | | kullanıcı yapacak |
| Format hook | | |
| Git commit | | |

5. En sonda ekip arkadaşları için şu notu yaz:
> Repo'yu clone'layın, klasörde `claude` çalıştırın, `.mcp.json` sunucularını onaylayın ve GitHub MCP komutunu kendi token'ınızla çalıştırın. Paralel çalışmak için:
> `git worktree add ../<proje>-<isim> -b <isim>`

---

## Ekip için hackathon sırasında hatırlatmalar
- `Shift+Tab` → Plan modu: büyük değişikliklerden önce kullanın.
- `/clear` → konu değiştirirken. `/compact` → bağlam şişince.
- `claude --continue` → kapanan oturuma devam.
- `/feature <açıklama>` → yeni özellik. `/sync` → main ile birleş.
- "researcher agent'ı ile ... araştır", "architect ile ... tasarla", "reviewer ile kontrol et".
- 1-2 saatte bir main'e merge edin, sık commit atın.
