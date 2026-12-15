"""
Modul app.py
Titik masuk utama aplikasi web Streamlit "Voice-to-Action Notes".
Mengatur antarmuka pengguna (UI) modern, dual input audio, tampilan metrik,
riwayat sesi di `st.session_state`, fitur Chat with Audio, dan ekspor dokumen.
"""

from datetime import datetime
import html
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


def inject_custom_css() -> None:
    """
    Menyuntikkan CSS kustom agar tampilan aplikasi lebih modern, bersih, dan siap demo.
    """
    st.markdown(
        """
        <style>
        /* Hero Header Banner */
        .hero-banner {
            background: linear-gradient(135deg, #1E3A8A 0%, #2563EB 55%, #0EA5E9 100%);
            padding: 1.8rem 2rem;
            border-radius: 16px;
            color: #FFFFFF;
            margin-bottom: 1.25rem;
            box-shadow: 0 10px 25px rgba(37, 99, 235, 0.18);
        }
        .hero-title {
            font-size: 2rem;
            font-weight: 800;
            margin: 0 0 0.35rem 0;
            letter-spacing: -0.02em;
        }
        .hero-subtitle {
            font-size: 1rem;
            opacity: 0.92;
            margin: 0 0 1rem 0;
        }
        .hero-badges {
            display: flex;
            flex-wrap: wrap;
            gap: 0.5rem;
        }
        .hero-badge {
            background: rgba(255, 255, 255, 0.18);
            border: 1px solid rgba(255, 255, 255, 0.3);
            padding: 0.25rem 0.75rem;
            border-radius: 999px;
            font-size: 0.8rem;
            font-weight: 600;
        }

        /* Strip Alur 3 Langkah */
        .step-grid {
            display: grid;
            grid-template-columns: repeat(3, 1fr);
            gap: 0.75rem;
            margin-bottom: 1.5rem;
        }
        .step-card {
            background: #FFFFFF;
            border: 1px solid #E2E8F0;
            border-radius: 12px;
            padding: 0.85rem 1rem;
            box-shadow: 0 2px 6px rgba(15, 23, 42, 0.04);
        }
        .step-num {
            color: #2563EB;
            font-weight: 700;
            font-size: 0.8rem;
            text-transform: uppercase;
            margin-bottom: 0.2rem;
        }
        .step-text {
            color: #1E293B;
            font-size: 0.9rem;
            font-weight: 600;
        }

        /* Kartu Metrik */
        div[data-testid="stMetric"] {
            background-color: #FFFFFF;
            border: 1px solid #E2E8F0;
            padding: 0.9rem 1rem;
            border-radius: 12px;
            box-shadow: 0 2px 8px rgba(15, 23, 42, 0.04);
        }

        /* Kartu Konten Notulen */
        .note-card {
            background: #FFFFFF;
            border: 1px solid #E2E8F0;
            border-radius: 14px;
            padding: 1.25rem 1.4rem;
            margin-bottom: 1rem;
            box-shadow: 0 2px 10px rgba(15, 23, 42, 0.04);
        }
        .summary-box {
            background: #EFF6FF;
            border-left: 4px solid #2563EB;
            padding: 1rem 1.2rem;
            border-radius: 0 12px 12px 0;
            color: #1E293B;
            line-height: 1.6;
            margin-bottom: 1rem;
        }
        .keyword-pill {
            display: inline-block;
            background: #EFF6FF;
            color: #1D4ED8;
            border: 1px solid #BFDBFE;
            padding: 0.28rem 0.75rem;
            border-radius: 999px;
            font-size: 0.85rem;
            font-weight: 600;
            margin: 0.2rem 0.35rem 0.2rem 0;
        }
        .action-card {
            background: #F8FAFC;
            border: 1px solid #E2E8F0;
            border-left: 4px solid #0EA5E9;
            border-radius: 10px;
            padding: 0.75rem 1rem;
            margin-bottom: 0.65rem;
        }
        .action-title {
            font-weight: 700;
            color: #0F172A;
            margin-bottom: 0.25rem;
        }
        .action-meta {
            font-size: 0.82rem;
            color: #475569;
        }
        @media (max-width: 768px) {
            .step-grid { grid-template-columns: 1fr; }
        }
        </style>
        """,
        unsafe_allow_html=True,
    )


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
        st.markdown("### ⚙️ Status Sistem")
        if keys_valid:
            st.success("Groq Whisper & Gemini API siap digunakan.")
        else:
            st.error(f"API Key belum lengkap: {', '.join(missing_keys)}")
            st.caption("Salin `.env.example` menjadi `.env` atau isi Streamlit Secrets.")

        st.divider()
        st.markdown("### 🗂️ Riwayat Sesi")
        if not st.session_state.history:
            st.info("Belum ada notulen yang dibuat pada sesi ini.")
        else:
            st.caption("Pilih riwayat untuk membuka ulang tanpa memproses audio kembali:")
            for item in reversed(st.session_state.history):
                judul = item["notes"].get("judul_topik", "Notulen")
                label = (
                    f"📄 {judul[:28]}... ({item['meta']['created_at']})"
                    if len(judul) > 28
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
    ringkasan_safe = html.escape(notes.get("ringkasan_eksekutif", "-"))
    st.markdown(f'<div class="summary-box">{ringkasan_safe}</div>', unsafe_allow_html=True)

    c_left, c_right = st.columns(2, gap="medium")
    with c_left:
        st.markdown("#### 2. Poin-Poin Materi / Keputusan")
        poin_list = notes.get("poin_materi", [])
        if poin_list:
            poin_html = "".join(f"<li>{html.escape(str(p))}</li>" for p in poin_list)
            st.markdown(
                f'<div class="note-card"><ul style="margin:0; padding-left:1.2rem; line-height:1.6;">{poin_html}</ul></div>',
                unsafe_allow_html=True,
            )
        else:
            st.caption("Tidak ada poin materi yang tercatat.")

    with c_right:
        st.markdown("#### 3. Daftar Tugas (Action Items)")
        action_items = notes.get("action_items", [])
        if not action_items:
            st.markdown(
                '<div class="note-card">Tidak ada action item spesifik yang terdeteksi.</div>',
                unsafe_allow_html=True,
            )
        else:
            cards_html = ""
            for item in action_items:
                tugas = html.escape(str(item.get("tugas", "-")))
                pj = html.escape(str(item.get("penanggung_jawab", "Tidak disebutkan")))
                deadline = html.escape(str(item.get("deadline", "Tidak disebutkan")))
                cards_html += (
                    f'<div class="action-card">'
                    f'<div class="action-title">{tugas}</div>'
                    f'<div class="action-meta">👤 PIC: <b>{pj}</b> &nbsp;|&nbsp; 📅 Deadline: <b>{deadline}</b></div>'
                    f'</div>'
                )
            st.markdown(cards_html, unsafe_allow_html=True)

    st.markdown("#### 4. Kata Kunci & Istilah Penting")
    keywords = notes.get("kata_kunci", [])
    if keywords:
        pills_html = "".join(
            f'<span class="keyword-pill">#{html.escape(str(kw))}</span>' for kw in keywords
        )
        st.markdown(f"<div>{pills_html}</div>", unsafe_allow_html=True)

    st.write("")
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
    inject_custom_css()
    init_session_state()

    keys_valid, missing_keys = validate_api_keys()
    render_sidebar(keys_valid, missing_keys)

    # Hero Banner
    st.markdown(
        """
        <div class="hero-banner">
            <div class="hero-title">🎙️ Voice-to-Action Notes</div>
            <div class="hero-subtitle">Notulen Kuliah &amp; Rapat Otomatis berbasis AI — Rekam suara, ekstrak poin penting, dan ekspor dokumen dalam hitungan detik.</div>
            <div class="hero-badges">
                <span class="hero-badge">⚡ Groq Whisper Large v3 Turbo</span>
                <span class="hero-badge">✨ Google Gemini Structured Notes</span>
                <span class="hero-badge">📄 Instant PDF &amp; DOCX</span>
            </div>
        </div>
        <div class="step-grid">
            <div class="step-card">
                <div class="step-num">Langkah 1</div>
                <div class="step-text">Rekam langsung via mic atau unggah audio</div>
            </div>
            <div class="step-card">
                <div class="step-num">Langkah 2</div>
                <div class="step-text">Transkripsi &amp; susun 5 bagian notulen otomatis</div>
            </div>
            <div class="step-card">
                <div class="step-num">Langkah 3</div>
                <div class="step-text">Unduh PDF/Word atau tanya isi rekaman</div>
            </div>
        </div>
        """,
        unsafe_allow_html=True,
    )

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
