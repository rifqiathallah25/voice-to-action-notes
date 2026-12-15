"""
Modul ai_processor.py
Mengelola koneksi ke API kecerdasan buatan:
1. Groq Whisper (`whisper-large-v3-turbo`) untuk Speech-to-Text berkecepatan tinggi.
2. Google Gemini (`gemini-2.5-flash`) melalui SDK `google-genai` untuk menyusun
   notulen terstruktur (Structured Output JSON) dan fitur Chat with Audio.
"""

import json
import os
import time
from typing import Any, Dict, List, Tuple

from dotenv import load_dotenv
from google import genai
from google.genai import types
from groq import Groq
from pydantic import BaseModel, Field
import streamlit as st

# Memuat variabel lingkungan dari file .env di direktori proyek (untuk penggunaan lokal)
load_dotenv()

WHISPER_MODEL = "whisper-large-v3-turbo"
GEMINI_MODEL = "gemini-3.5-flash-lite"


class ActionItemSchema(BaseModel):
    """Skema terstruktur untuk satu item tugas / tindak lanjut."""
    tugas: str = Field(description="Deskripsi singkat tugas atau tindak lanjut yang harus dilakukan.")
    penanggung_jawab: str = Field(description="Pihak/peran yang bertugas, atau 'Tidak disebutkan'.")
    deadline: str = Field(description="Tenggat waktu jika disebutkan, atau 'Tidak disebutkan'.")


class NotulenSchema(BaseModel):
    """Skema 5 bagian wajib notulen kuliah & rapat otomatis."""
    judul_topik: str = Field(description="Judul topik utama yang ringkas dan jelas.")
    ringkasan_eksekutif: str = Field(description="Ringkasan eksekutif tepat 3 hingga 4 kalimat.")
    poin_materi: List[str] = Field(description="Daftar poin-poin inti materi atau keputusan rapat.")
    action_items: List[ActionItemSchema] = Field(
        description="Daftar tugas / action items beserta deadline jika ada."
    )
    kata_kunci: List[str] = Field(description="Daftar 5-10 kata kunci atau istilah teknis penting.")


def _get_api_key(key_name: str) -> str:
    """
    Mengambil API key dari `.env` (lokal) atau `st.secrets` (saat di-hosting di Streamlit Cloud).
    """
    env_val = os.getenv(key_name, "").strip()
    if env_val:
        return env_val
    try:
        return str(st.secrets.get(key_name, "")).strip()
    except Exception:
        return ""


def validate_api_keys() -> Tuple[bool, List[str]]:
    """
    Memeriksa ketersediaan GROQ_API_KEY dan GEMINI_API_KEY dari environment (.env) atau secrets.

    Cara kerja teknis:
    Membaca nilai `os.getenv(...)` setelah `load_dotenv()` dipanggil, serta fallback ke
    `st.secrets` untuk deployment cloud, lalu memastikan keduanya tidak kosong atau placeholder.

    Returns:
        Tuple berisi:
        - is_valid (bool): True jika kedua API key siap digunakan.
        - missing_keys (list[str]): Daftar nama key yang belum diisi dengan benar.
    """
    missing_keys = []
    groq_key = _get_api_key("GROQ_API_KEY")
    gemini_key = _get_api_key("GEMINI_API_KEY")

    if not groq_key or "isi_dengan" in groq_key:
        missing_keys.append("GROQ_API_KEY")
    if not gemini_key or "isi_dengan" in gemini_key:
        missing_keys.append("GEMINI_API_KEY")

    return len(missing_keys) == 0, missing_keys


def transcribe_audio(audio_bytes: bytes, filename: str) -> Dict[str, Any]:
    """
    Mengubah byte audio menjadi teks menggunakan Groq Whisper (whisper-large-v3-turbo).

    Cara kerja teknis:
    - Mengirim tuple `(filename, audio_bytes)` melalui multipart/form-data ke endpoint
      audio transcription milik Groq tanpa menyimpan file ke hard disk.
    - Parameter `language="id"` memberi petunjuk bahasa utama Indonesia, sedangkan
      parameter `prompt` membantu model mengenali istilah teknis Bahasa Inggris
      (code-switching) yang sering muncul di perkuliahan atau rapat IT/bisnis.
    - Mengukur durasi eksekusi menggunakan `time.perf_counter()` untuk metrik demo.

    Args:
        audio_bytes: Data biner audio mentah.
        filename: Nama file beserta ekstensinya (contoh: "rekaman_langsung.wav").

    Returns:
        Dictionary berisi `text` (transkrip mentah), `duration_sec` (waktu proses),
        dan `word_count` (jumlah kata).

    Raises:
        RuntimeError: Jika terjadi kesalahan autentikasi, jaringan, atau gagal transkripsi.
    """
    api_key = _get_api_key("GROQ_API_KEY")
    if not api_key:
        raise RuntimeError("GROQ_API_KEY belum ditemukan. Periksa file .env atau Secrets Anda.")

    client = Groq(api_key=api_key)
    start_time = time.perf_counter()

    try:
        transcription = client.audio.transcriptions.create(
            file=(filename, audio_bytes),
            model=WHISPER_MODEL,
            language="id",
            prompt=(
                "Transkripsi kuliah atau rapat dalam Bahasa Indonesia yang juga "
                "mengandung istilah teknis Bahasa Inggris seperti API, database, deadline, "
                "server, deployment, machine learning, dan action items."
            ),
            response_format="verbose_json",
            temperature=0.0,
        )
    except Exception as exc:
        raise RuntimeError(f"Gagal memproses transkripsi di Groq Whisper: {exc}") from exc

    elapsed_time = round(time.perf_counter() - start_time, 2)
    transcript_text = (getattr(transcription, "text", "") or "").strip()

    if not transcript_text:
        raise RuntimeError(
            "Whisper tidak mendeteksi suara yang jelas pada audio. "
            "Pastikan mikrofon aktif atau rekaman tidak hening."
        )

    return {
        "text": transcript_text,
        "duration_sec": elapsed_time,
        "word_count": len(transcript_text.split()),
    }


def generate_structured_notes(transcript: str) -> Dict[str, Any]:
    """
    Mengubah transkrip mentah menjadi notulen terstruktur 5 bagian menggunakan Gemini API.

    Cara kerja teknis:
    - Menggunakan `google.genai.Client` dengan model `gemini-2.5-flash`.
    - Memanfaatkan fitur Structured Outputs (`response_mime_type="application/json"`
      dan `response_schema=NotulenSchema`) sehingga Gemini dijamin mengembalikan JSON
      yang sesuai persis dengan 5 bagian notulen tanpa teks pembuka/penutup acak.

    Args:
        transcript: Teks hasil transkripsi mentah dari Whisper.

    Returns:
        Dictionary terstruktur berisi 5 bagian: `judul_topik`, `ringkasan_eksekutif`,
        `poin_materi`, `action_items`, dan `kata_kunci`.

    Raises:
        RuntimeError: Jika pemanggilan Gemini API gagal atau hasil JSON tidak valid.
    """
    api_key = _get_api_key("GEMINI_API_KEY")
    if not api_key:
        raise RuntimeError("GEMINI_API_KEY belum ditemukan. Periksa file .env atau Secrets Anda.")

    client = genai.Client(api_key=api_key)

    system_instruction = (
        "Anda adalah asisten notulen akademik dan rapat profesional berbahasa Indonesia. "
        "Tugas Anda menganalisis transkrip suara mentah (yang mungkin memiliki sedikit typo STT "
        "atau campuran istilah teknis Inggris) dan menyusunnya menjadi notulen terstruktur "
        "yang akurat, padat, dan siap dibagikan. Jangan mengarang fakta di luar transkrip."
    )

    user_prompt = (
        "Susun notulen terstruktur dari transkrip berikut ke dalam 5 bagian wajib:\n"
        "1. judul_topik: Judul topik utama yang jelas.\n"
        "2. ringkasan_eksekutif: Ringkasan eksekutif dalam 3 hingga 4 kalimat.\n"
        "3. poin_materi: Poin-poin penting materi kuliah atau keputusan rapat.\n"
        "4. action_items: Daftar tugas / action items, penanggung jawab, dan deadline jika ada.\n"
        "5. kata_kunci: Kata kunci atau istilah teknis penting yang dibahas.\n\n"
        f"TRANSKRIP:\n{transcript}"
    )

    try:
        response = client.models.generate_content(
            model=GEMINI_MODEL,
            contents=user_prompt,
            config=types.GenerateContentConfig(
                system_instruction=system_instruction,
                temperature=0.2,
                response_mime_type="application/json",
                response_schema=NotulenSchema,
            ),
        )
        raw_json = response.text
        parsed_data = json.loads(raw_json)
        return parsed_data
    except Exception as exc:
        raise RuntimeError(f"Gagal menyusun notulen dengan Gemini API: {exc}") from exc


def ask_about_audio(
    transcript: str,
    notes: Dict[str, Any],
    question: str,
    chat_history: List[Dict[str, str]],
) -> str:
    """
    Menjawab pertanyaan spesifik pengguna berdasarkan konteks transkrip rekaman.

    Cara kerja teknis:
    - Menyisipkan transkrip penuh dan notulen sebagai konteks dasar di `system_instruction`.
    - Menyertakan riwayat tanya-jawab sesi agar pengguna bisa mengajukan pertanyaan lanjutan.
    - Menginstruksikan model untuk jujur menyatakan jika informasi tidak ada dalam rekaman.

    Args:
        transcript: Transkrip mentah rekaman.
        notes: Dictionary notulen terstruktur yang sudah dihasilkan.
        question: Pertanyaan terbaru dari pengguna.
        chat_history: List riwayat pesan sebelumnya [{"role": "user"|"assistant", "content": "..."}].

    Returns:
        String jawaban dari Gemini dalam Bahasa Indonesia yang rapi.
    """
    api_key = _get_api_key("GEMINI_API_KEY")
    if not api_key:
        raise RuntimeError("GEMINI_API_KEY belum ditemukan. Periksa file .env atau Secrets Anda.")

    client = genai.Client(api_key=api_key)

    system_instruction = (
        "Anda adalah asisten Tanya-Jawab untuk aplikasi Voice-to-Action Notes. "
        "Jawablah pertanyaan pengguna HANYA berdasarkan transkrip dan notulen rekaman di bawah ini. "
        "Jika jawaban tidak disebutkan dalam rekaman, katakan dengan jelas bahwa topik tersebut "
        "tidak dibahas di dalam rekaman.\n\n"
        f"--- NOTULEN RINGKAS ---\n{json.dumps(notes, ensure_ascii=False, indent=2)}\n\n"
        f"--- TRANSKRIP LENGKAP ---\n{transcript}"
    )

    # Menyusun riwayat percakapan singkat agar model memahami konteks pertanyaan lanjutan
    history_text = ""
    for msg in chat_history[-6:]:
        peran = "Pengguna" if msg["role"] == "user" else "Asisten"
        history_text += f"{peran}: {msg['content']}\n"

    prompt = f"{history_text}Pengguna: {question}\nAsisten:"

    try:
        response = client.models.generate_content(
            model=GEMINI_MODEL,
            contents=prompt,
            config=types.GenerateContentConfig(
                system_instruction=system_instruction,
                temperature=0.3,
            ),
        )
        return (response.text or "Maaf, saya tidak dapat menghasilkan jawaban.").strip()
    except Exception as exc:
        raise RuntimeError(f"Gagal menjawab pertanyaan di Gemini API: {exc}") from exc
