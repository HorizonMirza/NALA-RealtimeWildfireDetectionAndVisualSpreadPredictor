# BUKU PANDUAN PENGGUNA (MANUAL BOOK)
# NALA — Realtime Wildfire Detection & Visual Spread Predictor

**Versi Aplikasi:** 1.0  
**URL Aplikasi Live:** [https://nala-wildfire.vercel.app](https://nala-wildfire.vercel.app)  
**URL API Backend:** [https://nala-realtimewildfiredetectionandvisualspreadpre-production.up.railway.app/health](https://nala-realtimewildfiredetectionandvisualspreadpre-production.up.railway.app/health)  
**Repository GitHub:** [HorizonMirza/NALA-RealtimeWildfireDetectionAndVisualSpreadPredictor](https://github.com/HorizonMirza/NALA-RealtimeWildfireDetectionAndVisualSpreadPredictor)

---

## Daftar Isi

1. [Pendahuluan](#1-pendahuluan)
2. [Persyaratan Sistem & Akses Aplikasi](#2-persyaratan-sistem--akses-aplikasi)
3. [Pengenalan Antarmuka (UI)](#3-pengenalan-antarmuka-ui)
4. [Cara Menggunakan Mode Live Stream (Kamera)](#4-cara-menggunakan-mode-live-stream-kamera)
5. [Cara Menggunakan Mode Offline Upload (Foto & Video)](#5-cara-menggunakan-mode-offline-upload-foto--video)
6. [Panduan Pengaturan Parameter (Settings) & Preset](#6-panduan-pengaturan-parameter-settings--preset)
7. [Menyimpan & Mengekspor Hasil Analisa](#7-menyimpan--mengekspor-hasil-analisa)
8. [Cara Membaca Visualisasi Deteksi & Prediksi Sebaran](#8-cara-membaca-visualisasi-deteksi--prediksi-sebaran)
9. [Pemecahan Masalah (Troubleshooting)](#9-pemecahan-masalah-troubleshooting)

---

## 1. Pendahuluan

**NALA (Realtime Wildfire Detection & Visual Spread Predictor)** adalah aplikasi web pemantauan kebakaran hutan berbasis kecerdasan buatan (*Artificial Intelligence*) yang dirancang untuk mendeteksi dini titik **api (`FIRE`)** dan kepulan **asap (`SMOKE`)** dari citra udara drone maupun kamera langsung, sekaligus memprediksi arah dan risiko perambatan api secara visual.

### Teknologi Inti
- **Deteksi Objek:** Model **YOLO26s** (`yolo26s_best.pt`) yang dilatih khusus untuk kelas `fire` dan `smoke`.
- **Estimasi Angin & Prediksi Sebaran:** Algoritma **Farneback Optical Flow** (OpenCV) yang membaca pergerakan asap antar-frame lalu menggabungkannya dengan laju pertumbuhan titik api (*fire momentum*) menggunakan bobot parameter $\alpha$.
- **Antarmuka:** Web dashboard bergaya **Pop-Art Comic** yang responsif di Desktop, Tablet, dan Smartphone, mendukung dwibahasa (**Indonesia / Inggris**) serta **Mode Terang / Gelap**.

---

## 2. Persyaratan Sistem & Akses Aplikasi

### Persyaratan Pengguna
- **Perangkat:** PC/Laptop, Tablet, atau Smartphone.
- **Browser:** Google Chrome, Microsoft Edge, Firefox, atau Safari versi terbaru.
- **Koneksi Internet:** Diperlukan untuk terhubung ke server AI (Railway) dan memuat tampilan web (Vercel).
- **Kamera (Opsional):** Diperlukan hanya jika ingin menggunakan mode **Live Stream**.

### Alamat Akses
- **Halaman Pembuka (Cover):** `https://nala-wildfire.vercel.app/welcome`
- **Halaman Dashboard Utama:** `https://nala-wildfire.vercel.app/app`

---

## 3. Pengenalan Antarmuka (UI)

### 3.1 Halaman Pembuka (`/welcome`)
Saat pertama kali membuka aplikasi, pengguna akan disambut oleh kartu Cover NALA. Klik tombol merah **`START MONITORING!`** (atau **`MULAI PANTAU!`**) untuk masuk ke Dashboard utama dengan efek transisi *Zoom Blast*.

### 3.2 Bilah Atas (Top Bar)
Terdapat 4 kontrol utama di bilah merah bagian atas:
| Elemen | Posisi | Fungsi |
| :--- | :--- | :--- |
| **Logo Maskot Drone NALA** | Pojok Kiri | Kembali ke halaman Cover (`/welcome`) sekaligus menghentikan kamera & musik. |
| **Tombol Musik (`🔇` / `🔊`)** | Pojok Kanan (1) | Menyalakan atau mematikan musik latar (*default*: mati). Tidak mengeluarkan efek bunyi klik. |
| **Tombol Tema (`🌙` / `☀️`)** | Pojok Kanan (2) | Mengganti tema **Mode Terang** (*Light Mode*) dan **Mode Gelap** (*Dark Mode*). |
| **Tombol Bahasa (`EN` / `ID`)** | Pojok Kanan (3) | Mengganti bahasa seluruh aplikasi antara **Bahasa Inggris** dan **Bahasa Indonesia**, termasuk label deteksi dan arah pada layar. |

### 3.3 Tata Letak Dashboard (`/app`)
Dashboard dibagi menjadi 3 kolom utama (otomatis menyesuaikan tumpukan 1 kolom di HP dan 2 kolom di Tablet):
1. **Panel Kiri (Kontrol & Pengaturan):** Pengalih mode (`LIVE STREAM` / `OFFLINE UPLOAD`), area unggah media, 4 slider pengaturan AI + tombol `RESET DEFAULT`, kotak **`DRONE DATA`** (`DATA DRONE`) opsional, serta tombol aksi utama.
2. **Panel Tengah (Viewport Utama):** Menampilkan siaran kamera atau foto/video unggahan lengkap dengan lapisan (*overlay*) kotak deteksi dan panah prediksi sebaran.
3. **Panel Kanan (Telemetri & Log):** Menampilkan kartu metrik (*Live FPS*, *Active Detections* / *Total Logged Events*, *Expanding Hotspots*, *Inferred Wind*) dan tabel **Event Log Table** secara real-time.

---

## 4. Cara Menggunakan Mode Live Stream (Kamera)

1. Pada bagian **MODE** di panel kiri, pastikan tombol **`LIVE STREAM`** (`SIARAN LANGSUNG`) aktif (berwarna merah).
2. Klik tombol **`START CAMERA`** (`NYALAKAN KAMERA`) di bagian bawah panel kiri.
3. Jika browser meminta izin akses kamera, klik **Allow / Izinkan**.
4. Gambar kamera akan tampil di Viewport Tengah, dan sistem otomatis mengirim frame secara real-time ke server **YOLO26s + Farneback Optical Flow** melalui WebSocket.
5. Kotak deteksi **API** / **ASAP**, panah arah sebaran, estimasi angin, dan tabel log kejadian di panel kanan akan diperbarui secara langsung.
   - Jika koneksi putus atau server penuh, pesan muncul di bagian atas Viewport dan NALA menyambung ulang sendiri.
6. Klik **`STOP CAMERA`** (`MATIKAN KAMERA`) untuk menghentikan pemantauan.

---

## 5. Cara Menggunakan Mode Offline Upload (Foto & Video)

1. Pada bagian **MODE** di panel kiri, klik **`OFFLINE UPLOAD`** (`UNGGAH OFFLINE`).
2. Akan muncul kotak unggah **`UPLOAD PHOTO / VIDEO`** (`UNGGAH FOTO / VIDEO`).
3. **Klik kotak tersebut** untuk memilih file dari perangkat Anda, atau **tarik dan lepas (*drag & drop*)** file ke dalam kotak.
   - Format **Foto** yang didukung: `.jpg`, `.jpeg`, `.png`, `.webp`.
   - Format **Video** yang didukung: `.mp4`, `.mov`, `.webm`, `.avi`.
4. **Untuk Foto:**
   - Hasil deteksi **YOLO26s** muncul otomatis dalam 1–2 detik lengkap dengan bounding box dan daftar log.
   - Jika Anda menggeser slider **Confidence** atau **IoU Threshold**, sistem akan **otomatis mendeteksi ulang** foto tersebut secara langsung tanpa perlu unggah ulang.
5. **Untuk Video:**
   - Video langsung diputar di Viewport Tengah dan setiap frame-nya dianalisa secara real-time sinkron dengan detik video (termasuk saat Anda menggeser / *scrub* timeline video).
   - Menggeser ke-4 slider Settings langsung memengaruhi deteksi secara real-time saat video berjalan.

---

## 6. Panduan Pengaturan Parameter (Settings) & Preset

Panel **SETTINGS** (`PENGATURAN`) memiliki 4 slider untuk menyesuaikan perilaku model AI:

| Parameter | Rentang | Nilai Default | Fungsi |
| :--- | :---: | :---: | :--- |
| **Confidence** (`Ambang Keyakinan`) | `0.05 – 0.95` | **`0.25`** | Batas minimal tingkat keyakinan model. Makin kecil makin sensitif (mendeteksi asap tipis), makin besar makin ketat (mengurangi *false alarm*). |
| **IoU Threshold** (`Ambang IoU`) | `0.10 – 0.95` | **`0.45`** | Mengatur penyaringan kotak deteksi yang bertumpuk (*Non-Maximum Suppression*). |
| **Spread Window** (`Jendela Sebaran`) | `5F – 120F` | **`30F`** | Jumlah frame histori yang dipakai untuk menghitung laju perluasan titik api (`30F` ≈ 1 detik pada video 30 FPS). |
| **Wind Weight ($\alpha$)** (`Bobot Angin`) | `0.00 – 1.00` | **`0.70`** | Bobot perbandingan antara arah angin asap (*Optical Flow*) dan pergeseran kotak api. Nilai `0.70` memberi bobot 70% pada arah angin asap. |

### Tombol `↺ RESET DEFAULT` (`ATUR ULANG`)
Klik tombol **`↺ RESET DEFAULT`** di bawah slider keempat untuk langsung mengembalikan semua parameter ke nilai default (`0.25 / 0.45 / 30F / 0.70`).

### Rekomendasi Preset
| Skenario Penggunaan | Confidence | IoU | Spread Window | Wind Weight ($\alpha$) |
| :--- | :---: | :---: | :---: | :---: |
| **Umum / Video Drone (Rekomendasi)** | `0.25 – 0.30` | `0.45` | `30F` | `0.70` |
| **Deteksi Dini (Drone tinggi / asap jauh)** | `0.20` | `0.45` | `20F` | `0.75` |
| **Webcam Ruangan (Anti *false alarm*)** | `0.45` | `0.40` | `40F` | `0.50` |

### Data Drone (Opsional)
Kotak **`DRONE DATA`** (`DATA DRONE`) di bawah Settings boleh dikosongkan. Isi jika datanya diketahui:

| Isian | Fungsi |
| :--- | :--- |
| **Heading** (`Arah Kamera`) | Arah kompas yang dihadapi kamera, `0–360°` (0 = Utara, 90 = Timur). Jika diisi, arah angin dan sebaran memakai mata angin. Jika kosong, arah ditulis menurut layar, misalnya `KANAN ATAS`. |
| **Altitude, Lat, Lon** (`Ketinggian`, `Lat`, `Lon`) | Hanya dicetak pada label foto hasil `SAVE RESULT`. Isian yang kosong tidak dicetak. |

Perbarui **Arah Kamera** jika drone berputar. Nilainya berlaku untuk seluruh video yang disimpan. Arah mata angin paling tepat saat kamera menghadap miring atau tegak lurus ke bawah.

---

## 7. Menyimpan & Mengekspor Hasil Analisa

Pada mode **Offline Upload**, tersedia dua tombol ekspor di bagian bawah panel kiri dengan format penamaan file otomatis yang seragam:
> **`Nala - HH.MM - D Month YYYY.<ekstensi>`**  
> Contoh: `Nala - 10.30 - 9 December 2026.mp4`

1. **`SAVE RESULT`** (`SIMPAN HASIL`):
   - **Jika media berupa Foto:** Langsung mengunduh gambar resolusi tinggi (`.png`) lengkap dengan kotak deteksi. Foto tidak memiliki panah sebaran karena arah sebaran dihitung dari pergerakan antar-frame.
   - **Jika media berupa Video:** Server memproses **100% seluruh durasi video** yang diunggah dengan **YOLO26s + Farneback Optical Flow + kerucut dan label prediksi sebaran**, lalu mengunduh file `.mp4` utuh.
2. **`EXPORT RESULT`** (`EKSPOR HASIL`) / Tombol **`XLS`** di Tabel Log:
   - Mengunduh catatan deteksi yang tampil di tabel ke file `.xls` berisi kolom `timestamp_sec`, `frame_id`, `track_id`, `class_name`, `timestamp`, `confidence`, dan `message` yang dapat langsung dibuka di **Microsoft Excel** atau **Google Sheets**.

---

## 8. Cara Membaca Visualisasi Deteksi & Prediksi Sebaran

- **Kotak Merah (`FIRE` / `API`):** Menunjukkan titik api aktif disertai nomor ID pelacakan dan persentase keyakinan (contoh: `ID:01 API [88%]`).
- **Kotak Kuning (`SMOKE` / `ASAP`):** Menunjukkan kepulan asap yang juga digunakan sebagai area pembacaan arah angin oleh *Farneback Optical Flow*.
- **Panah & Kerucut Kuning (`SPREAD → ...` / `SEBARAN → ...`):** Menunjukkan arah prediksi perambatan api beserta estimasi kecepatannya (`KM/H`).
- **Angka `KM/H`:** Perkiraan relatif dari gerakan piksel, bukan hasil alat ukur angin. Gunakan untuk membandingkan cepat atau lambat, bukan sebagai kecepatan sebenarnya.
- **Gerakan Kamera:** Gerakan drone (geser, putar, maju) dikurangi otomatis dari perhitungan. Hasilnya kurang andal jika latar polos atau asap menutupi hampir seluruh gambar.
- **Arah Menurut Layar** (saat **Arah Kamera** kosong): `ATAS`, `KANAN ATAS`, `KANAN`, dan seterusnya.
- **Arah Mata Angin** (saat **Arah Kamera** diisi):
  - Inggris: `N`, `NE`, `E`, `SE`, `S`, `SW`, `W`, `NW`
  - Indonesia: `U` (Utara), `TL` (Timur Laut), `T` (Timur), `TG` (Tenggara), `S` (Selatan), `BD` (Barat Daya), `B` (Barat), `BL` (Barat Laut)
- **Label Tingkat Risiko:** `LOW` (`RENDAH`), `MODERATE` (`SEDANG`), `HIGH` (`TINGGI`), dan `EXTREME` (`EKSTREM`).

---

## 9. Pemecahan Masalah (Troubleshooting)

| Kendala | Penyebab Umum | Solusi |
| :--- | :--- | :--- |
| **Kamera tidak mau menyala** | Izin kamera ditolak browser atau kamera sedang dipakai aplikasi lain (Zoom/Meet). | Klik ikon gembok di address bar browser → ubah **Camera** menjadi **Allow**, lalu refresh halaman. |
| **Muncul pesan "Server sedang sibuk" atau "Server penuh"** | Terlalu banyak permintaan dalam satu menit atau terlalu banyak kamera aktif. | Tunggu sekitar satu menit, lalu coba lagi. |
| **Muncul pesan file terlalu besar atau tidak bisa dibaca** | Ukuran lebih dari 200 MB, atau format video tidak didukung browser. | Potong videonya, atau ubah ke `.mp4` (H.264). |
| **Api/asap tidak terdeteksi** | Nilai slider `Confidence` terlalu tinggi atau objek terlalu kecil/gelap. | Turunkan slider **Confidence** ke `0.20` – `0.25` atau klik **`RESET DEFAULT`**. |
| **Banyak deteksi palsu (*false alarm*)** | Cahaya lampu oranye/kuning atau awan terang terdeteksi di ruangan. | Naikkan slider **Confidence** ke `0.40` – `0.50`. |
| **`SAVE RESULT` video butuh waktu lama** | Video berdurasi panjang (misal 3+ menit) sedang diproses frame-by-frame oleh AI di server CPU. | Tunggu hingga status tombol `SAVING...` selesai dan file `.mp4` otomatis terunduh. Jangan tutup tab selama proses berjalan. |
| **Deteksi sempat lambat di awal** | Server backend sedang *cold start* (bangun dari mode hemat daya). | Tunggu ~10–15 detik lalu coba unggah atau jalankan kembali. |
