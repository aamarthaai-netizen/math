# MathEat - Panduan Developer AI (POV) & Arsitektur Streamlit

Dokumen ini adalah **Point of View (POV) utama bagi pengembang maupun AI Assistant** untuk memahami arsitektur migrasi terbaru dari MathEat yang sebelumnya berupa Google Apps Script (GAS) Web App, sekarang menjadi **Streamlit Custom Component**.

---

## 🚀 1. Identitas Proyek & Tech Stack Baru

- **Nama Project**: MathEat (Emath1)
- **Genre**: Mini-game Web Edukasi Matematika Interaktif.
- **Platform/Stack**: Python **Streamlit** (Backend & Data Fetcher) + **Vanilla JS/HTML/CSS** (Frontend Game Engine).
- **Integrasi Frontend-Backend**: Menggunakan arsitektur **Streamlit Custom Components** via `window.parent.postMessage`.
- **Database**: Backend membaca secara dinamis (*Read-Only*) dari **Google Spreadsheets Publik** sebagai sumber kuis (SD1 - SD6), Papan Skor, dan Konfigurasi UI.

---

## 📂 2. Struktur Direktori Utama

Pemisahan tanggung jawab di versi ini telah diatur ke dalam beberapa file kunci:

1. **`app.py` (Streamlit Backend Server)**
   - Bertindak sebagai "Otak" utama. Script ini menggantikan fungsi `Code.gs` sepenuhnya.
   - Menggunakan pustaka `pandas` (`pd.read_csv`) untuk mengekstrak data JSON/CSV berformat `gviz` langsung dari URL Spreadsheet publik.
   - Merapikan (*parsing*) pertanyaan pilihan ganda (Kuis SD), mengacak susunan array berkerumun (per 10 soal), merapikan kunci jawaban "A/B/C/D" dan mengirim Payload `dict` yang sudah siap pakai ke sisi Frontend (Javascript).
   - Memanggil `st.components.v1.declare_component()` untuk me-render `matheat_component/index.html`.

2. **`build_component.py` (Transpiler / Pembuat Komponen Frontend)**
   - Merupakan "Jembatan" pemersatu aset lama. 
   - Karena game ini berasal dari triptik `Index.html`, `Style.html`, dan `Script.html`, skrip *builder* ini menelan ketiganya dan menggabungkannya kembali (menghapus `<style>` dan `<script>` yang tumpang tindih) menjadi satu file utuh: **`matheat_component/index.html`**.
   - Menyuntikkan **Native PostMessage Polyfill** untuk meniru sifat `google.script.run` di dalam Javascript, memastikannya bisa berkomunikasi dua arah secara asinkron dengan Python (Streamlit) tanpa nge-bug *Handshake/Timeout/Flickering*.

3. **`matheat_component/index.html` (Front-End Utuh)**
   - Merupakan Single Page Application (SPA) Game utama dari sisi pengguna. Berisi DOM game RPG asri, logika benturan objek yang jatuh berdasar `requestAnimationFrame` (Timer 50ms), dan interoperasi API.

4. **Direktori `old/` (Repositori Arus Bawah / Legacy)**
   - Berisi script `*.gs` dan kode pembantu audio mp3 (`*_b64.txt`) murni milik Google Apps Script yang kini *deprecated* atau hanya dipertahankan sebagai artefak arsitektur masa lalu. 

---

## 🛠️ 3. The Golden Rules (Jebakan & Patokan Penting)

Bagi AI dan Pengembang yang akan meneruskan *maintenance* atau memodifikasi fitur di masa depan, patuhi ketetapan berikut:

### 📡 A. Aturan Fetching Spreadsheet Eksternal
1. **Caching Mode**: Pengambilan data dari `app.py` di-*cache* oleh `@st.cache_data(ttl=60)` selama 60 detik. Hindari mengubah hal tersebut kecuali Anda membutuhkannya secara *Real-Time*, demi mencegah *Rate Limit Ban* oleh Google API.
2. **Key / Column Name Drift**: Pengekstrak kuis Pandas mencari letak "Kunci Jawaban" dengan perbandingan subteks `if 'kunci' in str(c).lower():`. Pastikan GSheet publik pembuat game ini **tetap mencantumkan nama kolom dengan elemen kata "kunci"** (baik "Kunci", "kunci", atau "Kunci Jawaban").

### 🪄 B. Arsitektur Streamlit-Component Handshake PENTING!
1. **JANGAN pakai paket NPM `streamlit-component-lib` Asinkron**: Komponen ini sekarang dirender memakai Vanilla Listener Event (`window.addEventListener("message", ...)`). Percobaan sebelumnya menggunakan CDN / NPM luar sempat menyebabkan Iframe Streamlit memuat halaman secara berkedip-kedip (Flickering) karena balasan `Streamlit.setComponentReady()` telat dipanggil.
2. Biarkan deklarasi jembatan `const scriptRunFunc` tetap persis untuk meniru kemurahan gaya `google.script.run.withSuccessHandler(...)` sehingga script JS murni (MathEat Front-end) tidak perlu diedit ulang 100%.

### 🔈 C. Manipulasi Frame Khusus Mobile
Pada `app.py`, blok layout atas (`.block-container`) pada CSS telah divakum dan tulisan Header default dibuang agar kesan Web App layaknya aplikasi Native HP tetap terjaga secara visual *Responsive*. Ini harus dipertahankan.

### 🎮 D. Manipulasi Layar Javascript UI
Jangan memakai status layer `display: "block"` pada pembungkus UI game (`#game-ui` / `#match-game-ui` karena sistem bawaannya dirancang murni Flexbox. Memaksakan Layouting *block* akan merusak estetika antarmuka anak.
