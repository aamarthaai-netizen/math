# MathEat (Emath1) - Panduan Kontes & Referensi Developer AI

Dokumen ini adalah **titik masuk observasi (Point of View / POV) utama bagi AI Assistant** maupun pengembang di masa depan untuk langsung "tune-in" atau mendapatkan _working memory/vibe_ dari struktur game edukasi ini sebelum menulis atau memodifikasi kode.

Harap baca panduan ini untuk memahami arsitektur unik Google Apps Script yang digunakan pada proyek ini.

---

## 🚀 1. Identitas Proyek & "Vibe" Coding

- **Nama Project**: MathEat (atau Emath1)
- **Genre**: Mini-game Web Edukasi Matematika Interaktif.
- **Platform/Stack**: Berjalan sebagai **Google Apps Script (GAS) Web App**.
- **Tech Stack**: **100% murni Vanilla** (HTML5, CSS3, ES6 JavaScript) di-embed bersama-sama tanpa framework (No React, No Vue, No Phaser). Berjalan di peladen asinkron milik Google dengan backend database **Google Sheets**.
- **Konsep Visual**:
  - Tema _Fantasy RPG_ (menggunakan aset background peta perbukitan asri).
  - _Responsive & Fluid_: Berbasis UI Flexbox dan `clamp()` untuk tipografi skalar. Diutamakan untuk layar sentuh potret/lanskap.

---

## 🎮 2. Tiga Mode Modul Utama Permainan

Saat ini terdapat **3 Sistem Permainan** yang berjalan dalam satu Single Page Application (SPA), dikomandoi lewat tab pelindung (display flex/none):

### A. Main Game (Pemakan Matematika)

- Mode: `easy`, `medium`, `hard`.
- Pemain mengendalikan karakter statis di tengah-bawah layar. Makanan jatuh dari atas (bersama dengan stempel label operasi/angka).
- Terdapat kalkulasi "jarak dan waktu jatuh" berbasis _Time-Based Distance_ (agar makanan tepat sampai bawah di detik ke-`20s/50s/60s`), bukan menggunakan kecepatan kaku.

### B. Matching Game (Garis Penghubung)

- Mode: `match_addsub` ([+], [-]) dan `match_muldiv` ([x], [:]).
- Papan dibagi jadi 3 kolom transparan di atas map RPG:
  - Kolom Kiri: Soal Math 1
  - Kolom Tengah: Bola-bola jawaban (teracak)
  - Kolom Kanan: Soal Math 2
- Memakai fitur HTML `<canvas>` dan objek geometri absolut untuk menggambar tali karet (Line Drawing) antar kotak setiap diklik (Selected/Connected target).

### C. Quiz Game / SD (Integrasi GSheet Dinamis)

- Mode: Module `sd1` sampai `sd6`.
- Data puluhan soal (Pertanyaan, Opsi A-D, Kunci) dikuras via API server `getQuizData` dari Tab Google Spreadsheets.
- SOAL DI-ACAK otomatis pada ranah server (`Code.gs`) secara algoritmik **"Berkerumun/Chunks per 10 nomor"** (cth: soal 1-10 diacak di balok 1, 11-20 diacak di balok 2) dengan metode _Fisher-Yates Shuffle_.
- Integrasi Feedbacks Visual: Saat dijawab, mengeluarkan popup _Overlay GIF Animasi_ memuji Benar/Salah (di-fetch secara raw random dari array ID Google Drive pengguna).

---

## 📂 3. Struktur File & Pembagian Otoritas

File-file berikut digabung menjadi satu payload HTML final ketika fungsi `doGet()` dipanggil di _Google Apps Script_.

1. **`Code.gs` (Controller Backend)**
   - Backend logika penarik data sheet. Menjelajahi header tab dan array, mengekstrak data dinamis `getQuizData`.
   - Handle AJAX call: Menyediakan metode yang dibidik lewat `google.script.run`.

2. **`Index.html` (Kerangka DOM Dasar)**
   - Menampung wrapper navigasi dari ke-3 state layer tadi.
   - Layer aktif (`display: flex; flexDirection: column`), layer non-aktif di hide (`display: none`).

3. **`Style.html` (Styling & CSS)**
   - Variabel warna, animasi `@keyframes` ledakan, goyang (`.shake-effect`).
   - Modifikasi tombol _Glassmorphism_ dan pembentukan transparansi latar (_Opacity: 0.85_).

4. **`Script.html` (Logika Klien JavaScript)**
   - Controller DOM sisi-Klien, Timer game engine `requestAnimationFrame` / `setInterval`.
   - Penempatan Base64, Arrays Google URL, state skor, interaksi user, Canvas matching lines, dan routing `goHome()`.

---

## 🛠️ 4. "The Golden Rules" & Problem Solver (WAJIB BACA OLEH AI)

Jika Anda AI / agen koding yang ditugaskan merevisi repo ini, patuhi "Jebakan" _(Pitfalls)_ berikut:

### 📡 A. Isu Akses Iframe (Akses URL / Navigasi Reload)

1. **Google Drive Blocked**: URL Foto/Image dari Google drive _TIDAK BISA_ menggunakan jalur `/view` biasa, melainkan harus menggunakan rute **Thumbnail API** (`https://drive.google.com/thumbnail?id=ID_FILE&sz=w1000`) agar lolos dari jeratan CORS dan x-frame-option App Script!
2. **Window Reload Blank**: Jangan pernah menggunakan `location.reload()` atau `window.location.reload()` langsung di menu permainan untuk "kembali" ke Dashboard. Karena ia berada dalam lapisan _Sandbox Iframe Google_, halaman akan berubah menjadi polos/putih (Blank).
   - **SOLUSI:** Gunakan pure-DOM routing seperti fungsi `goHome()` (mematikan paksa `display:none` game berjalan, hapus `clearInterval`, lalu memanggil kembali `start-screen` secara murni DOM).

### 🔈 B. Rekayasa Audio & DOM Elements

1. **Base64 Audio Hack**: File Audio `.mp3` efek benar/salah dibuat bertipe _String URI Data Base64 Raksasa_ di dalam JavaScript (`Script.html`). _Saat Anda harus menimpa/memperbaiki `Script.html`, JAGA jangan sampai ratusan ribu karakter String Audio Base64 ini dirusak/terpotong oleh pengeditan reguler / Regex._
2. **Audio Sprite**: Menghemat ukuran dan HTTP request dengan menggunakan teknik pemotongan MP3. Sebuah Audio bisa memanggil varian kata acak dengan `currentTime` pecahan durasi lalu ditimpa logik `setTimeout` stop.

### 🪄 C. UI & CSS Trap

1. **Jangan Pakai `display: block`**: Pada file manipulasi DOM, saat anda ingin menghidupkan wrapper panel container (cth: `#game-ui`, `#match-game-ui`), SELALU kembalikan modenya ke `display: "flex"`. Jika memakai "block", semua arsitektur layout (Gap, justifyContent) akan bertabrakan hancur lebur.
2. **Opacity Transparan**: Tema utamanya adalah mempertahankan estetika RPG background. Pada kotak soal/navigasi yang berwarna solid yang menghalanginya, dianjurkan meletakkan `opacity: 0.85` atau memakai `background: transparent`/`rgba(...)` supaya layer peta perbukitan tetap mengintip di belakang teks.

Sekian panduan inti developer. Anda kini siap mengembangkan, mengusut bug, atau memodifikasi modul dalam aplikasi Emath1 (MathEat). Happy Coding! 💻✨
