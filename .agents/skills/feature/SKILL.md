---
name: feature
description: Yeni bir özelliği uçtan uca ekler (plan, kod, test, review). Kullanım: feature <özellik açıklaması>
---
Kullanıcının istediği özellik için:
1. AGENTS.md'yi ve API sözleşmesini oku.
2. 5-8 maddelik kısa bir plan çıkar ve onay iste.
3. Onaydan sonra kodu yaz.
4. Değişen kod için kısa testler yaz ve çalıştır.
5. git diff'i gözden geçir: hata, gizli anahtar, kırık import, AGENTS.md kurallarına uyum. Bulunan sorunları düzelt.
6. Conventional commit formatında bir commit mesajı öner (commit'i kullanıcı onaylarsa at).
