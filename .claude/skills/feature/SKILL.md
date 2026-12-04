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
