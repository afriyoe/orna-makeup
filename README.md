# 💄 ORNA Makeup Studio

Pipeline otomatis untuk membuat **item Makeup Roblox** (FaceMakeup · EyeMakeup · LipMakeup) dengan bantuan AI,
dari ide sampai file **siap import ke Roblox Studio**. Dashboard ada di GitHub Pages, proses berat jalan di GitHub Actions.

```
Ide/pasar → Desain (preset / stiker AI / AI paint / tekstur sendiri) → Build (Actions)
   → tekstur UV 1024 (ALB/MET/RGH/NOR) di layout template RESMI Roblox
   → auto-clean (anti-reject) + validasi → Blender: template head resmi → FBX + render 3D
   → Release (ZIP + FBX + sheet upload) → kamu import & upload di Studio
```

## Kenapa hasilnya lolos validasi Roblox
- Region (Face / Eyes / Lips) diturunkan **langsung dari template resmi Roblox** (Photoshop/GIMP mesh templates) — lihat `templates/*/mask_*.png`.
- **Auto-clean**: potong ke region + margin 2 px, buang piksel alpha < 10 (penyebab reject paling umum: brush glitter / noise AI), buang bintik kecil, color-bleed agar tidak ada halo gelap.
- **Validator**: ukuran 1024, RGBA, piksel di luar region, piksel samar, bintik, jarak ke batas, maks 6 decal, nama ≤ 50 karakter, harga ≥ 30, deteksi kata brand/artis (risiko IP).
- **FBX** diekspor dari template head resmi dengan setting dokumentasi Roblox: *Path Mode Copy + Embed Textures, FBX Unit Scale, tanpa leaf bones, tanpa bake animation, Custom Properties ON, Only Deform Bones ON*. Objek `TransferTexture_<Region>_NN` → Studio otomatis membuat `Decal` + `WrapTextureTransfer`.
- Posisi eyeliner untuk kepala **realistic** dikalibrasi dari geometri 3D (rim kelopak diukur dari jarak ke bola mata), diverifikasi dengan render.

## Struktur
| Folder | Isi |
|---|---|
| `docs/` | Dashboard (GitHub Pages): Buat Look, Hasil, AI Studio, Pasar, Panduan |
| `looks/<slug>/look.json` | Resep 1 look (+ gambar AI). Push = build otomatis |
| `pipeline/` | `procedural.py` (18 preset), `ai_modes.py` (paint/stamp/texture), `clean.py`, `validate.py`, `pbr.py`, `preview.py`, `blender_build.py`, `build.py`, `market.py`, `make_guides.py` |
| `templates/blocky`, `templates/realistic` | Template head resmi (.blend), mask region, kanvas kulit, anchor |
| `tools/` | Refresh mask kalau Roblox update template + kalibrasi lash line |
| `.github/workflows/` | `build-look.yml` (build + release), `market-scan.yml` (scan pasar tiap Senin) |

## Setup sekali (5 menit)
1. **Settings → Pages** → Source: *Deploy from a branch* → `main` / `/docs` → Save. Dashboard: `https://afriyoe.github.io/orna-makeup/`
2. **Settings → Actions → General → Workflow permissions** → *Read and write permissions* → Save.
3. Buat token: GitHub → Settings → Developer settings → *Fine-grained tokens* → repo `orna-makeup` → **Contents: Read and write**, **Actions: Read** → tempel di dashboard tab ⚙️ Pengaturan.
4. (Opsional) Actions → *Market scan* → Run workflow, untuk data pasar terbaru.

## Cara pakai
**Dashboard** → ✨ Buat Look → isi nama, pilih template (Blocky/Realistic), tambah item (maks 6) → tiap item bisa beberapa lapisan:
- **Preset** (tanpa AI): blush_round, blush_gyaru, blush_kawaii, nose_blush, under_eye, freckles, stickers, face_paint_stripes, beauty_mark, eyeshadow, smokey_eye, eyeliner, lower_liner, eye_glitter, lipstick, lip_gloss, lip_ombre, lip_liner.
- **Stamp**: upload 1 stiker hasil AI (latar putih) → ditempel simetris di pipi/bawah mata/dahi/dll.
- **Paint**: AI mengedit `docs/assets/ai_canvas_<template>.png` → sistem ambil bagian yang berubah saja (koreksi warna otomatis). Satu gambar bisa jadi item Eyes + Lips + Face sekaligus.
- **Texture**: PNG UV 1024 buatan sendiri (pakai `paint_outlines_<template>.png`).

Klik **🚀 Build di GitHub** → ±3–6 menit → tab 📦 Hasil: render 3D, tes 4 warna kulit, laporan validasi, **ZIP / FBX** (GitHub Release `look-<slug>`).

**CLI** (lokal):
```bash
pip install -r requirements.txt            # numpy pillow scipy
pip install -r requirements-blender.txt    # bpy (Python 3.13) untuk FBX + render
python -m pipeline.build looks/strawberry-kawaii/look.json --blender
```

## Contoh `look.json`
```json
{
  "name": "Strawberry Kawaii", "template": "blocky", "price": 30, "tags": ["kawaii","pink"],
  "layers": [
    {"id": "blush", "name": "Strawberry Kawaii Blush", "region": "face", "parts": [
      {"mode": "preset", "preset": "blush_kawaii", "color": "#ff6f91", "opacity": 0.6},
      {"mode": "stamp", "image": "ai_heart.png", "anchor": "cheeks", "size": 0.22, "offset": [0.28, 0.12], "finish": "gloss"}]},
    {"id": "eyes", "region": "eyes", "parts": [
      {"mode": "preset", "preset": "eyeshadow", "color": "#ff8fb1", "color2": "#c2185b"},
      {"mode": "preset", "preset": "eyeliner", "color": "#2b1020", "wing": 0.3}]},
    {"id": "lips", "region": "lips", "parts": [{"mode": "preset", "preset": "lip_gloss", "color": "#ff3d77"}]}
  ],
  "variants": [{"suffix": "Berry", "hue_shift": -50}]
}
```
`finish`: matte · satin · velvet · gloss · shimmer · glitter · metallic · chrome (mengatur peta MET/RGH/NOR).

## Upload ke Roblox (manual, sesuai aturan Roblox)
1. Buka `MakeupBeta.rbxl` (https://github.com/Roblox/avatar/tree/main/Makeup) di Studio.
2. **Home → Import 3D** → `<slug>.fbx`. Cek tiap `Decal` punya `WrapTextureTransfer`.
3. **Avatar → Setup** → + decal → pilih tipe → cek di Face › Makeup & Animations.
4. Publish tiap decal. Nama/deskripsi/tag ada di `UPLOAD.md`.

Biaya (Des 2026): upload **80 Robux/item**, publishing advance sesuai kalkulator Creator Hub (makeup rilis: 1.000, kembali dari penjualan), harga pasar **30 Robux**. Butuh verifikasi ID; Roblox Plus/Premium untuk item 3D.

## Tes di banyak kepala (Zeslin & kepala populer)
`studio/ORNA_HeadTest.server.lua` — import FBX look → ganti nama Model jadi `ORNA_Makeup` → taruh script di ServerScriptService → **Play**.
Script memunculkan 16 kepala (6 Zeslin cewek, 3 Zeslin cowok, Faceless Makeup Head, Sleek Tired Girl, Chocolate Yum Girl, Chibi Doll Girl, VVinner boy, ROBLOX Girl/Boy) dalam 2 baris: **dengan** vs **tanpa** makeup.
Kepala dipanggil langsung dari katalog lewat `HumanoidDescription` (tidak menyalin mesh kreator lain) dan makeup ditempel dengan logika yang sama seperti script resmi `MakeupBeta.rbxl` (`AssetService:ComposeDecalAsync`). Ubah daftar `HEADS` di atas script untuk menambah kepala.

## Generate AI langsung di dashboard
Tab **🎨 Generate AI**: isi Gemini API key (aistudio.google.com, disimpan di browser saja) → pilih mode (Paint/Stamp), template, bagian, gaya atau tulis ide → tambah **foto referensi** (maks 3, klik/seret/paste) → **Generate**. Tiap hasil langsung diberi **pratinjau ekstraksi** (hanya makeup, dipotong ke region resmi) → **➕ Pakai di Buat Look** (jadi item Face/Eyes/Lips atau stiker) → Build. Hasil dari Flow/AI lain bisa di-upload ke galeri yang sama.

## Generate lewat ChatGPT (Tampermonkey, seperti Outfit Lab / Poster Bot)
1. Install `tampermonkey/orna-makeup-autogen.user.js` (Raw → Tampermonkey).
2. Buka tab **https://chatgpt.com/?orna=makeup** (login, biarkan terbuka).
3. Dashboard → 🎨 Generate AI → Mesin AI: **ChatGPT** → Generate. Job (prompt + kanvas + foto referensi) dikirim lewat penyimpanan Tampermonkey ke tab itu, tiap gambar dibuat di temporary chat baru, hasil otomatis kembali ke dashboard. Tanpa server.
Hasil ChatGPT otomatis di-*align* ke kanvas resmi (ECC affine) sebelum diekstrak.
> Poster Bot perlu 1 baris tambahan supaya tidak ikut jalan di tab makeup — lihat `tampermonkey/PATCH-poster-bot.md`.

## Face mark / tattoo (Left & Right)
Gaya **Mark** (flame, void scar, smoke eye, cyber tribal, half skull, tribal ink, cybernetic, splatter, garis artistik) + pilihan **Sisi** + **Jual Left+Right**: satu desain otomatis jadi 2 item cermin (`"mirror_pair": true, "side": "left"`). Foto referensi default dipakai sebagai **inspirasi** (desain orisinal) supaya aman dari klaim hak cipta.

## Face paint lewat AI
Dashboard → 🤖 AI Studio → Gaya **🎭 Face paint** (kupu-kupu, harimau, kucing, sugar skull, badut, spiderweb, galaxy, tribal, bendera merah putih, pelangi) atau tulis **Ide sendiri** → copy prompt → generate di Google Flow/Gemini/OpenArt dengan kanvas `ai_canvas_<template>.png` → di Buat Look pilih item **Face**, lapisan **Paint**, upload hasilnya.

## Batasan yang perlu diketahui
- Upload ke Marketplace tetap manual (Roblox tidak menyediakan API upload makeup).
- Render Blender adalah preview; tampilan akhir di Roblox bisa sedikit beda di kepala dengan cage lama (≈10% kepala).
- Mask diturunkan dari template resmi per Des 2026. Jika Roblox mengubah batas region, jalankan `tools/derive_templates.py` lalu `tools/calibrate_lash.py`.
