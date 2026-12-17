# George Shepherd 1946 Retro-Futuristic Flying Boat — 3D Engineering Workspace

Bu çalışma alanı, George Shepherd'ın 1946 tarihli ikonik retro-fütüristik uçan gemisinin (**Flying Boat / Aerial Cruise Liner**) **Blender 4.5 LTS** üzerinde parametrik Python (`bpy`) koduyla yüksek kaliteli, temiz topolojili, animasyona ve web (`Three.js` / `.glb`) kullanımına hazır 3D modelini inşa etmek için oluşturulmuştur.

---

## 1. Referanslar ve Tek Kaynak Tasarım Kilidi

Öncelikle şu yerel referans dosyalarının tamamını incele (`refs_clean/` birincil tutarlı ortografik kaynaklardır):
- Teknik ve tarihsel tasarım dokümanı: `retro_ucak_proje_dokumani.md`
- Orijinal 1946 illüstrasyonu (ana renk ve atmosfer referansı): `refs/George Shepherd.jpg`
- **Birincil Temiz Referanslar (`refs_clean/`):**
  - 3/4 izole görünüm: `refs_clean/01_iso_3q.jpg`
  - Tam yandan ortografik (Side): `refs_clean/02_side.jpg`
  - Tam önden ortografik (Front): `refs_clean/03_front.jpg`
  - Tam üstten ortografik (Top): `refs_clean/04_top.jpg`

*(Not: `_poc_v1/` yalnızca eski arşivdir; yeni inşa tamamen sıfırdan `scripts/` içine temiz olarak yapılmalıdır.)*

### Tasarım Tutarlılık Kilidi
1. **Pervaneler:** Tüm 4 motorda kesinlikle **3 palli**, koyu yeşil gövdeli, sarı uçlu ve kırmızı spinner konili pervaneler bulunur. Her pervane kendi yerel ekseninde dönebilecek ayrı obje (`Prop_L1`, `Prop_L2`, `Prop_R1`, `Prop_R2`) olmalıdır.
2. **Ölçek ve Koordinat Sistemi:**
   - Blender eksenleri: `+Y` burun (ileri), `-Y` kuyruk (geri), `+X` sancak (sağ kanat), `-X` iskele (sol kanat), `+Z` yukarı.
   - Gerçekçi "uçan cruise gemisi" ölçeği: Toplam gövde uzunluğu `~42.0 m`, kanat açıklığı `~54.0 m`, gövde yüksekliği (omurgadan cam tavana) `~11.5 m`, kuyruk tepesi `~16.5 m`, su hattı `Z = 0.0 m`.
3. **Gövde (Chined V-Hull + İçbükey Pruva Kemeri / Bow Flare):**
   - Küt, yüksek ve dikey yükselen yuvarlatılmış burun (sivri jet burnu değil).
   - **Kritik Pruva Detayı (`03_front.jpg` & `01_iso_3q.jpg`):** Ön-alt gövde basit düz bir kutu altı değildir; merkezdeki keskin dikey omurga çizgisinden (`X = 0`, burun ambleminin hemen altından) iki yan chine kenarına doğru **belirgin yukarı kavisli bir içbükey kemer (arched concave bow flare / spray chine)** ile açılır ve aşağı doğru derin bir deniz uçağı V-karinasına (`V-hull`) iner. Alt orta bölgenin gerisinde keskin hidrodinamik basamak (`hydrodynamic step`) yer alır.
   - Su hattı ve alt karina sıcak tuğla kırmızısı / kırmızı-turuncu (`#C83E1B`), ana gövde zengin 1946 krom/hardal sarısı (`#E8A317`).
4. **Üst Gözlem Güvertesi (Cam Tavan):**
   - Burun üstünden kanat köküne kadar uzanan kavisli sera/cam tavan (`Observation Deck`), sarı gövde kaburga çerçeveleri, şeffaf mavi-yeşilimsi cam ve **`04_top.jpg`'de net görünen çift sıralı yolcu/kokpit koltuk düzeni**.
   - Burnun en üst ucunda ikonik küçük dairesel halka anten (`loop antenna`).
5. **Pencere Katları, Biniş Kapısı ve Merdiven/Rampa:**
   - Gövde yanlarında ve küt burun etrafında dönen 4 yatay sıra küçük dikdörtgen pencere bandı + kanat ön yüzeyindeki küçük gömülü pencereler (`03_front.jpg`).
   - Alt gövde yanında biniş kapısı (`Boarding_Door` — menteşeli) ve açılabilir biniş rampası/merdiveni (`Boarding_Ramp` — ayrı pivotlu, `01_iso_3q.jpg` ve `02_side.jpg` uyumlu).
6. **Kanatlar, Motorlar ve Denge Dubaları:**
   - Gövdenin üst-orta kısmına oturan kalın retro airfoil kanatlar, kırmızı-turuncu firar kenarı flap şeridi ve kırmızı-turuncu kanat uçları (`04_top.jpg`).
   - Kanat altında simetrik 2 adet damla formlu denge dubası (`Float_L`, `Float_R`) + kalın sağlam V-dikme destekleri (duba üstüne tam saplanan, havada kalmayan).
   - Kanat ön kenarına gömülü 4 adet büyük kırmızı-turuncu silindirik motor yuvası (`Engine_L2`, `Engine_L1`, `Engine_R1`, `Engine_R2`).
7. **Kuyruk ve Burun Arması:**
   - Geniş oval hatlı, arka dümen kısmı kırmızı-turuncu şeritli büyük dikey kuyruk + kırmızı elevatör şeritli yatay stabilizeler.
   - Burun ön ortasında Art Deco kanatlı metalik krom amblem.

---

## 2. Blender 4.5 LTS & Live Bridge Çalışma Protokolü

- **Blender Yolu:** `<PATH_TO_BLENDER_4.5>\blender.exe`
- **Python Yolu (sistemde Python yoksa fallback):** `<PATH_TO_BLENDER_4.5>\4.5\python\bin\python.exe`
- **Canlı Köprü (`127.0.0.1:9876`):** Kullanıcı `start_blender_live.bat` ile Blender 4.5'i canlı köprü aktif halde açar. Tüm kod yürütme, sahne sorgulama, kayıt ve doğrulama render'ları `bridge/client.py` üzerinden yapılır.

### Temel Köprü Komutları
```powershell
python bridge/client.py ping
python bridge/client.py scene
python bridge/client.py exec -f scripts/01_setup_scene.py
python bridge/client.py capture --tag 02_hull
python bridge/client.py capture --tag 02_hull_wip --fast
python bridge/client.py save
```

*(Sistemde `python` PATH'te bulunmazsa `"<PATH_TO_BLENDER_4.5>\4.5\python\bin\python.exe" bridge/client.py ...` kullan.)*

---

## 3. Modüler İnşa Planı ve Zorunlu Görsel Doğrulama Döngüsü

Her modül **idempotent** (tekrar çalıştırıldığında kendi koleksiyonunu temizleyip yeniden kuran) olmalı ve sırayla `scripts/` içine yazılmalıdır:

1. `scripts/01_setup_scene.py` — Koleksiyon iskeleti (`00_Studio`, `01_Hull`, `02_Canopy`, `03_Windows`, `04_Wings_Engines`, `05_Tail`, `06_Details`), 4 sabit doğrulama kamerası (`Cam_Poster`, `Cam_Side`, `Cam_Front`, `Cam_Top`), dengeli gün ışığı + stüdyo ışıkları, `BLENDER_EEVEE_NEXT` ayarları.
2. `scripts/02_hull.py` — Parametrik kesit profilleriyle (`bmesh` loft + `Subdivision Surface` + keskin `chine`, `hydrodynamic step` ve **içbükey pruva kemeri / concave bow flare**) gövde omurgası ve küt burun.
3. `scripts/03_canopy.py` — Üst cam gözlem kubbesi, sarı taşıyıcı kaburgalar, iç güverte + çift sıralı koltuk düzeni ve burun üstü krom halka anten.
4. `scripts/04_windows.py` — Gövde yüzeyine temiz oturan 4 katlı yatay pencere şeritleri, alt biniş kapısı (`Boarding_Door`) ve ayrı pivotlu biniş rampası/merdiveni (`Boarding_Ramp`).
5. `scripts/05_wings_engines.py` — Kalın airfoil kanatlar (ön küçük kanat pencereleri + kırmızı firar/uç şeritleri), kanat altı 2 denge dubası + sağlam V-dikmeleri, 4 adet retro kırmızı motor yuvası ve ayrı pivotlu 4 adet **3 palli** koyu yeşil/sarı uçlu pervane.
6. `scripts/06_tail.py` — Büyük oval dikey stabilize/kırmızı dümen ve kırmızı elevatörlü yatay stabilizeler.
7. `scripts/07_details_materials.py` — Burun Art Deco kanatlı krom amblemi, üst anten/astro-kubbe, kanat ucu seyrüsefer ışıkları ve 1946 PBR materyalleri.
8. `scripts/08_export_glb.py` — Tüm 26+ uçak objesini tek kök `Plane_Root` altında topla (pervaneler, kapı ve rampa ayrı pivotlu alt node olarak kalsın), scale/normal doğrulaması yap, `scene/george_shepherd_plane.blend` olarak kaydet ve `exports/george_shepherd_plane.glb` olarak dışa aktar.
9. `scripts/09_replay_assembly.py` — **Etkileşimli Adım-Adım Montaj Sahnesi (`scene/george_shepherd_assembly.blend`):** Ana `.blend` ve `.glb` dosyasına dokunmadan ayrı bir showcase sahnesi kur (`Frame 1..480` @ `24 fps` = `20 sn` temiz timeline animasyonu):
   - `Frame 1–70`: Gövde wireframe kesit halkaları (skeleton ribs) burundan kuyruğa sırayla belirir.
   - `Frame 70–130`: Sarı/kırmızı ana gövde kabuğu yumuşakça scale/appear ile oturur (wireframe kaburgalar söner).
   - `Frame 130–200`: Cam gözlem tavanı kaburgaları, iç koltuklar, cam ve halka anten sırayla yerine yerleşir.
   - `Frame 200–270`: 4 sıra yatay pencere burundan kuyruğa dalga dalga (`scale 0 -> 1` veya parça parça) açılır.
   - `Frame 270–370`: Kanatlar, kanat altı dubaları ve 4 kırmızı motor tek tek yerine oturur; 3 palli yeşil pervaneler takılıp sürekli dönmeye başlar.
   - `Frame 370–440`: Kuyruk takımı, krom burun arması, biniş kapısı ve inen merdiven/rampa tamamlanır.
   - `Frame 1–480`: `Cam_Showcase` uçağın etrafında yumuşak bir yörüngede süzülür (son karede tam 1946 poster açısına oturur). Kullanıcı Blender'da `Space` (Play) tuşuna bastığında baştan sona akıcı canlı montajı izleyebilmelidir.

### Zorunlu "Bak → Eleştir → Düzelt" Döngüsü (Vision Self-Critique)
Her modülü çalıştırdıktan sonra:
1. `python bridge/client.py capture --tag <adim>` çalıştır.
2. `renders/verify/<adim>_poster.png`, `_side.png`, `_front.png`, `_top.png` görsellerini **bizzat görüntüle** (`read_file`) ve `refs_clean/` karşılıklarıyla yan yana kıyasla.
3. Özellikle `02_hull` aşamasında önden ve 3/4 açıdaki **içbükey pruva kemerini (`bow flare`)** kontrol et; oran, silüet, duba dikmesi veya pencere hizasında kusur varsa sonraki modüle geçmeden revize et.
4. Her büyük mil taşında `python bridge/client.py save` çalıştır.

---

## 4. Blender 4.5 LTS API Kuralları (Hata Önleyici)

- **Render Motoru:** `scene.render.engine = 'BLENDER_EEVEE_NEXT'`.
- **Principled BSDF Girişleri (4.x):** `'Base Color'`, `'Metallic'`, `'Roughness'`, `'IOR'`, `'Alpha'`, `'Transmission Weight'`, `'Coat Weight'`, `'Coat Roughness'`, `'Emission Color'`, `'Emission Strength'`, `'Specular IOR Level'`. (Eski 3.x `'Transmission'`, `'Clearcoat'`, `'Emission'`, `'Specular'` kullanma.)
- **Auto Smooth (4.1+):** `mesh.use_auto_smooth` kaldırılmıştır; `bmesh` sharp edge + `WeightedNormal` veya `shade_smooth_by_angle()` kullan.
- **glTF / Three.js Uyumluluğu:** Tüm materyaller `Principled BSDF` tabanlı ve temiz ayrı material slot'larıyla kurulmalı ki `.glb` ihracında renk şeritleri ve camlar kaybolmasın.
- **Normal Hijyeni:** `bmesh` ile üretilen her mesh'te `bmesh.ops.recalc_face_normals(bm, faces=bm.faces)` çağır.
