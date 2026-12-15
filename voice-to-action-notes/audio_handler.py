"""
Modul audio_handler.py
Bertugas menangani input audio dari dua sumber (rekaman mikrofon langsung dan
upload file audio), memvalidasi format/ukuran, serta mengekstrak byte stream
agar siap dikirim ke API transkripsi tanpa perlu menyimpan file sementara ke disk.
"""

from typing import Any, Dict, Tuple

# Batas maksimal ukuran file untuk Groq API Free Tier adalah 25 MB
MAX_AUDIO_SIZE_BYTES = 25 * 1024 * 1024
ALLOWED_EXTENSIONS = {"mp3", "wav", "m4a", "ogg"}


def extract_audio_bytes(audio_source: Any, source_type: str) -> Tuple[bytes, str, Dict[str, Any]]:
    """
    Membaca byte stream audio dari widget Streamlit dan memvalidasi kelayakannya.

    Cara kerja teknis:
    1. Jika berasal dari `st.audio_input` (source_type="mic"), Streamlit menangkap
       audio dari mikrofon browser melalui Web Audio API dan mengembalikannya sebagai
       objek `UploadedFile` berformat `.wav` yang tersimpan langsung di RAM.
    2. Jika berasal dari `st.file_uploader` (source_type="upload"), objek `UploadedFile`
       juga sudah berada di memori dan memiliki atribut `.name` serta `.getvalue()`.
    3. Method `.getvalue()` membaca seluruh isi biner (raw bytes) tanpa mengubah
       pointer file, sehingga aman dibaca berulang kali jika diperlukan.

    Args:
        audio_source: Objek UploadedFile dari `st.audio_input` atau `st.file_uploader`.
        source_type: Penanda sumber input, bernilai `"mic"` atau `"upload"`.

    Returns:
        Tuple berisi:
        - audio_bytes (bytes): Data biner audio mentah.
        - filename (str): Nama file beserta ekstensi yang valid untuk metadata API.
        - metadata (dict): Informasi ukuran file dalam KB/MB dan tipe sumber.

    Raises:
        ValueError: Jika file kosong, format tidak didukung, atau ukuran melebihi 25 MB.
    """
    if audio_source is None:
        raise ValueError("Tidak ada data audio yang diterima.")

    # Membaca raw bytes dari objek UploadedFile di memori
    audio_bytes = audio_source.getvalue()

    if not audio_bytes or len(audio_bytes) == 0:
        raise ValueError("File audio kosong atau gagal direkam. Silakan coba lagi.")

    # Validasi batas ukuran maksimal 25 MB sesuai limit Groq Whisper API
    file_size_bytes = len(audio_bytes)
    if file_size_bytes > MAX_AUDIO_SIZE_BYTES:
        size_mb = file_size_bytes / (1024 * 1024)
        raise ValueError(
            f"Ukuran file ({size_mb:.2f} MB) melebihi batas maksimal 25 MB untuk transkripsi."
        )

    # Menentukan nama file dan memvalidasi ekstensi
    if source_type == "mic":
        # st.audio_input selalu menghasilkan stream audio berformat WAV
        filename = "rekaman_langsung.wav"
    else:
        filename = getattr(audio_source, "name", "audio_upload.wav")
        ext = filename.rsplit(".", 1)[-1].lower() if "." in filename else ""
        if ext not in ALLOWED_EXTENSIONS:
            raise ValueError(
                f"Format '.{ext}' tidak didukung. Gunakan format: {', '.join(sorted(ALLOWED_EXTENSIONS))}."
            )

    metadata = {
        "source_type": "Rekaman Mikrofon" if source_type == "mic" else "Upload File",
        "filename": filename,
        "size_kb": round(file_size_bytes / 1024, 2),
        "size_mb": round(file_size_bytes / (1024 * 1024), 2),
    }

    return audio_bytes, filename, metadata
