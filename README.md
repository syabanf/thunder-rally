# Thunder Rally

Game balap kart 3D untuk browser: sepuluh pembalap dengan kart masing-masing, dua belas trek (dari Thunder Bowl sampai Heaven Above, Hellfire Pass, dan The Afterlife), slide turbo tiga tahap, enam item, dan balapan online sampai 8 pemain lewat kode room.

## Pasang dan main

Yang dibutuhkan: Git, Node, dan Unity 6000.7.0f1 dengan modul **Web Build Support** (pasang lewat Unity Hub, lisensi sudah aktif). Hasil build tidak ikut di repo, jadi bangun sendiri setelah clone:

```bash
git clone https://github.com/syabanf/thunder-rally.git
cd thunder-rally
./build.sh
cd server && npm start
```

Setiap ada perubahan baru:

```bash
git pull && ./build.sh
```

Tutup proyek di Unity Editor sebelum menjalankan `build.sh`. Build pertama mengimpor semua model dan jauh lebih lama; build berikutnya memakai hasil impor itu. Di Windows, jalankan lewat Git Bash. Kalau Unity terpasang di folder lain, isi variabel `UNITY` dengan alamat programnya.

Buka http://localhost:8123. Server Node ini menyajikan `ThunderRally/Builds/Web` sekaligus menangani room online di alamat yang sama (`/ws`).

## Terbitkan ke GitHub Pages

```bash
node pages/publish.mjs
```

Perintah ini mengirim `ThunderRally/Builds/Web` ke cabang `gh-pages`, dan game tampil di https://syabanf.github.io/thunder-rally/. Pages hanya menyajikan berkas, jadi balapan online tidak ada di sana karena butuh `server/`. Ponsel tetap bisa menjadi kontroler: ia tersambung langsung ke layar game lewat WebRTC, dan layanan publik PeerJS (`0.peerjs.com`) mempertemukan keduanya lewat kode. Pakai Wi-Fi yang sama supaya sambungannya lancar. Kodenya ada di `pages/phone-link.js`.

## Main online dengan teman

1. **RACE ONLINE**, isi nama, lalu **CREATE ROOM**.
2. Bagikan kode empat huruf, atau kirim tautan `https://alamat-server/?room=KODE`.
3. Host memilih trek, jumlah lap, dan pembalap komputer, lalu menekan **START RACE**.

Teman di jaringan yang sama membuka `http://IP-komputer-ini:8123`. Untuk internet, taruh folder `server/` dan `ThunderRally/Builds/Web/` (dengan susunan folder yang sama) di host yang menjalankan Node 20 ke atas. Pasang HTTPS di depannya supaya unduhan memakai file Brotli yang jauh lebih kecil. Port diatur lewat variabel `PORT`. Tiap trek tersimpan sebagai berkas sendiri di `StreamingAssets/` dan baru diunduh saat dimainkan, jadi server harus mengirim berkas `.br` dengan header `Content-Encoding: br`. `server.mjs` sudah melakukannya. Ponsel mendapat berkas tekstur ASTC sendiri: `Build/Phone.data.br` dan `StreamingAssets/phone/`.

Komputer host menjalankan pembalap komputer, jadi tab host harus tetap terlihat selama balapan. Bila host keluar, pemain berikutnya mengambil alih.

## Kontrol

| Aksi | Tombol |
| --- | --- |
| Gas, rem | W S atau panah atas bawah |
| Belok | A D atau panah kiri kanan |
| Lompat, tahan untuk slide | Spasi |
| Nitro | Shift |
| Pakai item | E atau Enter |
| Kamera, lihat belakang | C, Q |
| Reset kart, pause | R, Esc |

### Ponsel sebagai kontroler

Layar judul di komputer menampilkan QR dan kode empat angka. Pindai QR dengan kamera ponsel, atau buka alamat yang tertulis di layar dan ketik kodenya. Ponsel yang membuka alamat game langsung mendapat halaman kontroler (`controller.html`). Di menu, ponsel menampilkan tombol yang ada di layar. Saat balapan, ponsel menjadi kemudi dengan DRIFT, NITRO, BRAKE, item, dan jeda. Satu layar menerima satu ponsel; ponsel kedua dengan kode yang sama mengambil alih. Jika ponsel terputus, balapan berhenti di menu jeda. Nama pemain dan kode room online tetap diketik di komputer.

Game mengirim dan menerima pesan ponsel lewat `PhonePad.cs` dan `Phone.jslib`, `server.mjs` meneruskannya, dan `QrCode.cs` menggambar QR.

### Bermain langsung di ponsel

Pilih "Play on this phone instead" di halaman kontroler, atau buka alamat game dengan `?play`. Tautan undangan room (`?room=ABCD`) juga langsung membuka game.

Di ponsel dan tablet, gas berjalan sendiri. Geser jempol kiri di mana saja di sisi kiri layar untuk belok. Sisi kanan berisi DRIFT, NITRO, BRAKE, dan tombol item. Tahan NITRO saat hitungan mencapai GO untuk start cepat. Reset kart ada di menu jeda (II). Game berjalan dalam posisi layar mendatar.

Lepas Spasi saat percikan berwarna biru, oranye, atau merah muda untuk turbo yang makin panjang.

## Grafis

Pilihan **HIGH** di menu Settings menyalakan ambient occlusion, pantulan genangan dan danau, blur kecepatan, dan sorot matahari. **FAST** mematikan semuanya dan menjadi pilihan awal di ponsel. Ponsel tidak menjalankan efek itu walau memakai HIGH.

Setiap trek punya bayangan dan partikel sendiri, diatur di `TrackSpec.cs`:

- `leafShade` dan `cloudSize`: pola bayangan daun atau awan yang dilewatkan matahari (`Art.SunCookie`, digerakkan `SunShade.cs`). `cloudSize = 0` mematikannya.
- `weather`: partikel di udara (`Weather` di `Air.cs`), misalnya hujan, daun, pasir, bara, bulu, atau kunang-kunang.
- `glow` dan `ember`: cahaya lava di tebing dan retakan panas di aspal. Awan dan lava digambar `Sea.shader`, dengan tepi yang dihitung `make_track.py`.
- `haze`: kabut tipis di dekat tanah. `dust` dan `spray`: debu atau air dari ban, di luar jalan dan di atas jalan.

HIGH di komputer memakai semua partikel dan bayangan 4096 sampai 170 m. FAST dan ponsel memakai 40% partikel udara dan butiran tanah.

Langit, udara, dan warna juga diatur per trek di `TrackSpec.cs`:

- `cover`, `cloudBase`, `cloudDepth`, `cloudSun`, `cloudSky`, `cloudBelow`: awan volumetrik (`Clouds.shader`). `Atmosphere.cs` menggambarnya ke peta kubah langit 2048 piksel, satu petak dari 64 per frame. FAST dan ponsel memakai peta 1024 dan langkah lebih sedikit.
- `airHeight`, `airBlue`, `glare`: hamburan cahaya di udara (`Scatter.hlsl`), berupa Rayleigh untuk langit dan Henyey-Greenstein untuk debu di sekitar matahari. Semua shader permukaan memakai fungsi `Aerial()` yang sama.
- `shadows`, `highlights`, `warmth`: color grading HDR lewat berkas `*_Post.asset`.

Material benda memakai peta warna, normal, dan `_metallicRoughness` (logam di RGB, kehalusan di alpha). `make_surfaces.py` membuat peta yang belum ada dari berkas `.blend`.

## Mengubah game

- `ThunderRally/`: proyek Unity 6000.7. Menu **Thunder Rally > Rebuild Everything** merakit ulang prefab dan scene, **Build for Web** membuat build rilis.
- `BlenderSource/raw/`: model asli dari Sketchfab. Sepuluh berkas di atas 100 MB ada di lampiran [Release `source-models`](https://github.com/syabanf/thunder-rally/releases/tag/source-models); unduh ke folder ini dan ekstrak dengan `gunzip *.gz` kalau mau memproses ulang model. Build game tidak membutuhkannya.
- `BlenderSource/scripts/`: pembuat trek (`make_track.py`), pemandangan lima trek pembalap (`make_themes.py`) kota dan salju (`make_places.py`), serta surga dan neraka (`make_beyond.py`), ketiganya memakai `scenery.py`, peta kekasaran dan normal yang kurang (`make_surfaces.py`), properti (`make_props.py`), item (`make_items.py`), kart (`process_kart.py`, dan `make_karts.py` untuk lima kart yang dirakit sendiri), pembalap berangka dan bentuk wajah (`process_driver.py`), pewarnaan patung Jesus (`make_jesus.py`).
- `server/`: server room. `npm test` menjalankan tes protokolnya.
- `CREDITS.md`: atribusi model CC BY. Isinya juga tampil di menu Credits, dan harus ikut bila game dibagikan.
