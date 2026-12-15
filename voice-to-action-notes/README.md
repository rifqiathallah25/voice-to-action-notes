# 🎙️ Voice-to-Action Notes (Notulen Kuliah & Rapat Otomatis)

Aplikasi web berbasis Python & Streamlit untuk mengubah rekaman suara kuliah atau rapat menjadi notulen terstruktur 5 bagian secara otomatis, dilengkapi fitur tanya-jawab isi rekaman (*Chat with Audio*) serta ekspor instan ke PDF dan Word.

## ✨ Fitur Utama
- **Dual Audio Input**: Rekam langsung lewat mikrofon (`st.audio_input`) atau unggah file `.mp3`, `.wav`, `.m4a`, `.ogg`.
- **Transkripsi Cepat & Akurat**: Menggunakan Groq Whisper (`whisper-large-v3-turbo`) dengan dukungan Bahasa Indonesia + istilah teknis Bahasa Inggris, lengkap dengan metrik waktu eksekusi dan jumlah kata.
- **Notulen Terstruktur 5 Bagian**: Judul Topik, Ringkasan Eksekutif (3–4 kalimat), Poin Materi/Keputusan, Daftar Tugas (*Action Items* + PIC & Deadline), dan Kata Kunci menggunakan Gemini API (`google-genai`).
- **Tanya Isi Rekaman (Chat with Audio)**: Bertanya langsung mengenai isi rekaman berdasarkan konteks transkrip.
- **Ekspor Dokumen Instan**: Download langsung sebagai **PDF (`.pdf`)** via `fpdf2` dan **Word (`.docx`)** via `python-docx`.
- **Riwayat Sesi**: Berpindah antar hasil notulen dalam satu sesi tanpa perlu memproses ulang audio.

## 🚀 Cara Menjalankan Secara Lokal

1. **Clone repository** lalu masuk ke folder proyek:
   ```bash
   git clone <url-repo-anda>
   cd voice-to-action-notes
   ```
2. **Buat virtual environment & instal dependensi**:
   ```bash
   python -m venv venv
   # Windows:
   venv\Scripts\activate
   # Linux / macOS:
   source venv/bin/activate

   pip install -r requirements.txt
   ```
3. **Siapkan API Key**:
   Salin `.env.example` menjadi `.env` lalu isi `GROQ_API_KEY` dan `GEMINI_API_KEY`.
4. **Jalankan Streamlit**:
   ```bash
   streamlit run app.py
   ```

## ☁️ Cara Hosting Gratis di Streamlit Community Cloud (via GitHub)
1. Push seluruh isi folder ini ke repository GitHub Anda (file `.env` otomatis diabaikan oleh `.gitignore`).
2. Buka [share.streamlit.io](https://share.streamlit.io) dan login dengan akun GitHub.
3. Klik **New app**, pilih repository, branch, dan `app.py` sebagai main file.
4. Pada menu **Advanced settings → Secrets**, masukkan API key Anda dalam format TOML:
   ```toml
   GROQ_API_KEY = "gsk_..."
   GEMINI_API_KEY = "AIzaSy..."
   ```
5. Klik **Deploy!**
