"""
Modul app.py
Titik masuk utama aplikasi web Streamlit "Voice-to-Action Notes".
Mengatur antarmuka pengguna (UI), dual input audio, tampilan metrik,
riwayat sesi di `st.session_state`, fitur Chat with Audio, dan ekspor dokumen.
"""

from datetime import datetime
import uuid

import streamlit as st

from ai_processor import (
    ask_about_audio,
    generate_structured_notes,
    transcribe_audio,
    validate_api_keys,
)
from audio_handler import extract_audio_bytes
from doc_exporter import export_to_docx, export_to_pdf


def init_session_state() -> None:
    """
    Menginisialisasi variabel `st.session_state` agar data tidak hilang saat rerun.

    Cara kerja teknis:
    Streamlit mengeksekusi ulang seluruh skrip `app.py` setiap kali pengguna berinteraksi
    dengan tombol atau input. Dengan menyimpan list `history` dan dict `chat_histories`
    di `st.session_state`, hasil notulen dan percakapan tetap tersimpan selama sesi browser aktif.
    """
    if "history" not in st.session_state:
        st.session_state.history = []
    if "active_note_id" not in st.session_state:
        st.session_state.active_note_id = None
    if "chat_histories" not in st.session_state:
        st.session_state.chat_histories = {}


def get_active_record() -> dict | None:
    """Mengambil record notulen yang sedang dipilih berdasarkan `active_note_id`."""
    active_id = st.session_state.active_note_id
    for record in st.session_state.history:
        if record["id"] == active_id:
            return record
    return None


def render_sidebar(keys_valid: bool, missing_keys: list[str]) -> None:
    """Merender sidebar berisi status API key dan daftar Riwayat Sesi."""
    with st.sidebar:
        st.header("⚙️ Status Sistem")
        if keys_valid:
            st.success("Groq Whisper & Gemini API siap digunakan.")
        else:
            st.error(f"API Key belum lengkap: {', '.join(missing_keys)}")
            st.caption("Salin `.env.example` menjadi `.env` lalu isi API Key Anda.")

        st.divider()
        st.header("🗂️ Riwayat Sesi")
        if not st.session_state.history:
            st.info("Belum ada notulen yang dibuat pada sesi ini.")
        else:
            st.caption("Klik riwayat di bawah untuk membuka kembali tanpa memproses ulang audio:")
            for item in reversed(st.session_state.history):
                judul = item["notes"].get("judul_topik", "Notulen")
                label = (
                    f"📄 {judul[:32]}... ({item['meta']['created_at']})"
                    if len(judul) > 32
                    else f"📄 {judul} ({item['meta']['created_at']})"
                )
                is_active = item["id"] == st.session_state.active_note_id
                if st.button(
                    label,
                    key=f"hist_{item['id']}",
                    use_container_width=True,
                    type="primary" if is_active else "secondary",
                ):
                    st.session_state.active_note_id = item["id"]
                    st.rerun()


def render_note_result(record: dict) -> None:
    """Menampilkan metrik proses, notulen 5 bagian, tombol ekspor, dan Chat with Audio."""
    notes = record["notes"]
    transcript = record["transcript"]
    meta = record["meta"]
    note_id = record["id"]

    st.divider()
    st.subheader(f"📌 {notes.get('judul_topik', 'Hasil Notulen')}")

    # 1. Metrik Proses Transkripsi
    col1, col2, col3, col4 = st.columns(4)
    col1.metric("⏱️ Waktu Transkripsi", f"{meta['duration_sec']} dtk")
    col2.metric("📝 Jumlah Kata", f"{meta['word_count']} kata")
    col3.metric("🎙️ Sumber Audio", meta["source_type"])
    col4.metric("📦 Ukuran File", f"{meta['size_kb']} KB")

    # 2. Ekspor Dokumen Instan (PDF & DOCX)
    st.markdown("#### 📥 Ekspor Dokumen")
    exp_col1, exp_col2 = st.columns(2)
    safe_filename = "".join(
        c if c.isalnum() or c in (" ", "-", "_") else "_"
        for c in notes.get("judul_topik", "notulen")
    ).strip()[:40]

    pdf_bytes = export_to_pdf(notes, transcript, meta)
    docx_bytes = export_to_docx(notes, transcript, meta)

    with exp_col1:
        st.download_button(
            label="📄 Download PDF (.pdf)",
            data=pdf_bytes,
            file_name=f"{safe_filename or 'notulen'}.pdf",
            mime="application/pdf",
            use_container_width=True,
        )
    with exp_col2:
        st.download_button(
            label="📝 Download Word (.docx)",
            data=docx_bytes,
            file_name=f"{safe_filename or 'notulen'}.docx",
            mime="application/vnd.openxmlformats-officedocument.wordprocessingml.document",
            use_container_width=True,
        )

    # 3. Notulen Terstruktur 5 Bagian
    st.markdown("#### 1. Ringkasan Eksekutif")
    st.info(notes.get("ringkasan_eksekutif", "-"))

    c_left, c_right = st.columns(2)
    with c_left:
        st.markdown("#### 2. Poin-Poin Materi / Keputusan")
        for poin in notes.get("poin_materi", []):
            st.markdown(f"- {poin}")

    with c_right:
        st.markdown("#### 3. Daftar Tugas (Action Items)")
        action_items = notes.get("action_items", [])
        if not action_items:
            st.caption("Tidak ada action item spesifik yang terdeteksi.")
        else:
            for item in action_items:
                st.markdown(
                    f"- **{item.get('tugas', '-')}**  \n"
                    f"  PIC: `{item.get('penanggung_jawab', 'Tidak disebutkan')}` | "
                    f"Deadline: `{item.get('deadline', 'Tidak disebutkan')}`"
                )

    st.markdown("#### 4. Kata Kunci & Istilah Penting")
    keywords = notes.get("kata_kunci", [])
    if keywords:
        st.write(" ".join([f"`#{kw}`" for kw in keywords]))

    with st.expander("📃 Lihat Transkrip Mentah (Groq Whisper)"):
        st.write(transcript)

    # 4. Fitur Tanya Isi Rekaman (Chat with Audio)
    st.divider()
    st.markdown("#### 💬 Tanya Isi Rekaman (Chat with Audio)")
    st.caption("Ajukan pertanyaan spesifik mengenai isi rekaman ini kepada Gemini.")

    if note_id not in st.session_state.chat_histories:
        st.session_state.chat_histories[note_id] = []

    chat_history = st.session_state.chat_histories[note_id]

    for msg in chat_history:
        with st.chat_message(msg["role"]):
            st.markdown(msg["content"])

    user_question = st.chat_input(
        "Contoh: Apa deadline tugas yang disebutkan pembicara?",
        key=f"chat_{note_id}",
    )
    if user_question:
        chat_history.append({"role": "user", "content": user_question})
        with st.chat_message("user"):
            st.markdown(user_question)

        with st.chat_message("assistant"):
            with st.spinner("Mencari jawaban dari transkrip..."):
                try:
                    answer = ask_about_audio(transcript, notes, user_question, chat_history[:-1])
                    st.markdown(answer)
                    chat_history.append({"role": "assistant", "content": answer})
                except Exception as exc:
                    st.error(f"Terjadi kesalahan: {exc}")


def main() -> None:
    """Fungsi utama untuk menjalankan alur UI Streamlit."""
    st.set_page_config(
        page_title="Voice-to-Action Notes",
        page_icon="🎙️",
        layout="wide",
    )
    init_session_state()

    keys_valid, missing_keys = validate_api_keys()
    render_sidebar(keys_valid, missing_keys)

    st.title("🎙️ Voice-to-Action Notes")
    st.caption("Notulen Kuliah & Rapat Otomatis berbasis Groq Whisper + Google Gemini")

    if not keys_valid:
        st.warning(
            f"Konfigurasi `.env` / Secrets belum lengkap ({', '.join(missing_keys)}). "
            "Lengkapi terlebih dahulu sebelum memproses audio."
        )

    tab_mic, tab_upload = st.tabs(["🎙️ Rekam Langsung", "📁 Upload Rekaman"])

    selected_audio = None
    selected_source_type = None

    with tab_mic:
        st.write("Gunakan mikrofon Anda untuk merekam penjelasan dosen atau diskusi secara langsung.")
        mic_audio = st.audio_input("Klik ikon mikrofon untuk mulai merekam")
        if mic_audio is not None:
            selected_audio = mic_audio
            selected_source_type = "mic"

    with tab_upload:
        st.write("Unggah file rekaman kuliah atau rapat (maksimal 25 MB).")
        uploaded_audio = st.file_uploader(
            "Pilih file audio",
            type=["mp3", "wav", "m4a", "ogg"],
        )
        if uploaded_audio is not None:
            st.audio(uploaded_audio)
            selected_audio = uploaded_audio
            selected_source_type = "upload"

    if st.button("🚀 Proses Audio Menjadi Notulen", type="primary", disabled=not keys_valid):
        if selected_audio is None:
            st.warning("Silakan rekam suara atau upload file audio terlebih dahulu.")
        else:
            try:
                with st.status("Memproses audio Anda...", expanded=True) as status:
                    st.write("1️⃣ Membaca dan memvalidasi byte stream audio...")
                    audio_bytes, filename, audio_meta = extract_audio_bytes(
                        selected_audio, selected_source_type
                    )

                    st.write("2️⃣ Mentranskripsi suara dengan Groq Whisper (`whisper-large-v3-turbo`)...")
                    stt_result = transcribe_audio(audio_bytes, filename)

                    st.write("3️⃣ Menyusun notulen terstruktur 5 bagian dengan Gemini API...")
                    notes_data = generate_structured_notes(stt_result["text"])

                    status.update(label="✅ Notulen berhasil dibuat!", state="complete", expanded=False)

                new_id = str(uuid.uuid4())[:8]
                record = {
                    "id": new_id,
                    "transcript": stt_result["text"],
                    "notes": notes_data,
                    "meta": {
                        "created_at": datetime.now().strftime("%H:%M:%S"),
                        "duration_sec": stt_result["duration_sec"],
                        "word_count": stt_result["word_count"],
                        "source_type": audio_meta["source_type"],
                        "size_kb": audio_meta["size_kb"],
                    },
                }
                st.session_state.history.append(record)
                st.session_state.active_note_id = new_id
                st.rerun()

            except ValueError as val_err:
                st.error(f"Validasi Audio Gagal: {val_err}")
            except RuntimeError as api_err:
                st.error(f"Proses AI Gagal: {api_err}")
            except Exception as exc:
                st.error(f"Terjadi kesalahan tak terduga: {exc}")

    active_record = get_active_record()
    if active_record is not None:
        render_note_result(active_record)


if __name__ == "__main__":
    main()
