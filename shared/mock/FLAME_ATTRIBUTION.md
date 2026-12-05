# FLAME atfı

`flame_mean_head.glb` ve `flame_mean_meta.json`, **FLAME 2023 Open** modelinin ortalama kafasından (`v_template`, ifade ve şekil parametreleri 0) türetilmiştir. Kişisel veri içermez.

- Model: FLAME 2023 Open, Max Planck Institute for Intelligent Systems — https://flame.is.tue.mpg.de
- Lisans: CC-BY-4.0 (FLAME 2023 Open için; https://flame.is.tue.mpg.de/modellicense.html)
- Atıf: T. Li, T. Bolkart, M. J. Black, H. Li, J. Romero. "Learning a model of facial shape and expression from 4D scans." ACM Transactions on Graphics (SIGGRAPH Asia), 2017.
- Değişiklikler: köşeler milimetreye çevrildi, Frankfort çerçevesine döndürüldü, orta düzleme göre ötelendi ve aynasıyla ortalanarak tam simetrik yapıldı; burun araç bölgeleri ve landmark'lar eklendi (`shared/mock/make_flame_mean.py`). FLAME maskeleri ve MediaPipe gömmesi kullanılmadı.
