"""
Modul doc_exporter.py
Mengonversi hasil notulen terstruktur dan transkrip menjadi dokumen siap unduh:
1. Format PDF (.pdf) menggunakan `fpdf2` secara eksplisit (pengaturan font, warna,
   margin, judul, spasi, dan bullet list tertulis langsung dalam kode).
2. Format Word (.docx) menggunakan `python-docx` secara eksplisit.
"""

import io
from typing import Any, Dict

from docx import Document
from docx.shared import Inches, Pt, RGBColor
from fpdf import FPDF


def _sanitize_latin1(text: str) -> str:
    """
    Menormalkan karakter Unicode non-Latin-1 agar aman dicetak oleh font bawaan FPDF.

    Cara kerja teknis:
    Font standar bawaan `fpdf2` (seperti Helvetica/Arial) menggunakan encoding Latin-1.
    Karakter seperti em-dash (`—`), kutip lengkung (`“ ”`), atau bullet (`•`) dari output LLM
    dapat memicu `FPDFUnicodeEncodingException` jika tidak dikonversi terlebih dahulu.
    """
    replacements = {
        "\u2014": "-",   # em-dash
        "\u2013": "-",   # en-dash
        "\u2018": "'",   # left single quote
        "\u2019": "'",   # right single quote
        "\u201c": '"',   # left double quote
        "\u201d": '"',   # right double quote
        "\u2022": "-",   # bullet
        "\u2026": "...", # ellipsis
    }
    for src, target in replacements.items():
        text = text.replace(src, target)
    return text.encode("latin-1", errors="replace").decode("latin-1")


class NotulenPDF(FPDF):
    """Subclass FPDF untuk menambahkan header dan footer nomor halaman otomatis."""

    def header(self) -> None:
        """Mencetak header kecil di bagian atas setiap halaman."""
        self.set_font("Helvetica", "I", 8)
        self.set_text_color(120, 120, 120)
        self.cell(0, 8, "Voice-to-Action Notes | Notulen Otomatis", align="R", new_x="LMARGIN", new_y="NEXT")
        self.ln(2)

    def footer(self) -> None:
        """Mencetak nomor halaman di bagian bawah setiap halaman."""
        self.set_y(-15)
        self.set_font("Helvetica", "I", 8)
        self.set_text_color(120, 120, 120)
        self.cell(0, 10, f"Halaman {self.page_no()}/{{nb}}", align="C")


def _pdf_section_heading(pdf: FPDF, title: str) -> None:
    """
    Helper eksplisit untuk mencetak judul bagian (heading) dengan garis aksen di PDF.
    """
    pdf.ln(4)
    pdf.set_font("Helvetica", "B", 12)
    pdf.set_text_color(25, 65, 130)
    pdf.cell(0, 8, _sanitize_latin1(title), new_x="LMARGIN", new_y="NEXT")
    # Menggambar garis tipis di bawah judul bagian
    y_pos = pdf.get_y()
    pdf.set_draw_color(200, 210, 230)
    pdf.line(10, y_pos, 200, y_pos)
    pdf.ln(3)


def export_to_pdf(notes: Dict[str, Any], transcript: str, meta: Dict[str, Any]) -> bytes:
    """
    Membangun dokumen PDF rapi secara eksplisit menggunakan library `fpdf2`.

    Cara kerja teknis:
    - Menginisialisasi objek `NotulenPDF` dengan ukuran kertas A4 dan margin 10 mm.
    - Mengatur jenis, gaya (Bold/Regular/Italic), dan ukuran font per elemen via `set_font()`.
    - Menggunakan `multi_cell()` agar teks panjang otomatis wrap ke baris berikutnya.
    - Mencetak bullet list dengan indentasi `set_x(14)` agar poin menjorok rapi ke dalam.
    - Mengembalikan hasil akhir berupa `bytes` dari `pdf.output()` untuk `st.download_button`.

    Args:
        notes: Dictionary notulen terstruktur 5 bagian.
        transcript: Teks transkrip mentah.
        meta: Metadata proses (waktu pembuatan, durasi transkripsi, jumlah kata).

    Returns:
        Bytes file PDF siap unduh.
    """
    pdf = NotulenPDF(orientation="P", unit="mm", format="A4")
    pdf.alias_nb_pages()
    pdf.set_auto_page_break(auto=True, margin=18)
    pdf.set_margins(left=10, top=12, right=10)
    pdf.add_page()

    # 1. Judul Topik Utama
    pdf.set_font("Helvetica", "B", 16)
    pdf.set_text_color(20, 20, 20)
    judul = _sanitize_latin1(notes.get("judul_topik", "Notulen Tanpa Judul"))
    pdf.multi_cell(0, 9, judul)

    # Sub-info metadata proses
    pdf.set_font("Helvetica", "I", 9)
    pdf.set_text_color(100, 100, 100)
    info_line = (
        f"Dibuat: {meta.get('created_at', '-')} | "
        f"Sumber: {meta.get('source_type', '-')} | "
        f"Jumlah Kata: {meta.get('word_count', 0)}"
    )
    pdf.cell(0, 6, _sanitize_latin1(info_line), new_x="LMARGIN", new_y="NEXT")

    # 2. Ringkasan Eksekutif
    _pdf_section_heading(pdf, "1. Ringkasan Eksekutif")
    pdf.set_font("Helvetica", "", 10.5)
    pdf.set_text_color(35, 35, 35)
    ringkasan = _sanitize_latin1(notes.get("ringkasan_eksekutif", "-"))
    pdf.multi_cell(0, 6, ringkasan)

    # 3. Poin-Poin Materi / Keputusan (Bullet List)
    _pdf_section_heading(pdf, "2. Poin-Poin Materi / Keputusan")
    pdf.set_font("Helvetica", "", 10.5)
    pdf.set_text_color(35, 35, 35)
    for poin in notes.get("poin_materi", []):
        pdf.set_x(14)
        pdf.multi_cell(0, 6, f"- {_sanitize_latin1(str(poin))}")
        pdf.ln(1)

    # 4. Daftar Tugas / Action Items
    _pdf_section_heading(pdf, "3. Daftar Tugas (Action Items)")
    pdf.set_font("Helvetica", "", 10.5)
    action_items = notes.get("action_items", [])
    if not action_items:
        pdf.multi_cell(0, 6, "Tidak ada action item spesifik yang disebutkan.")
    else:
        for item in action_items:
            tugas = _sanitize_latin1(str(item.get("tugas", "-")))
            pj = _sanitize_latin1(str(item.get("penanggung_jawab", "Tidak disebutkan")))
            deadline = _sanitize_latin1(str(item.get("deadline", "Tidak disebutkan")))
            pdf.set_x(14)
            pdf.multi_cell(0, 6, f"- {tugas} (PIC: {pj} | Deadline: {deadline})")
            pdf.ln(1)

    # 5. Kata Kunci / Istilah Penting
    _pdf_section_heading(pdf, "4. Kata Kunci & Istilah Penting")
    pdf.set_font("Helvetica", "", 10.5)
    keywords = ", ".join(str(k) for k in notes.get("kata_kunci", [])) or "-"
    pdf.multi_cell(0, 6, _sanitize_latin1(keywords))

    # 6. Lampiran Transkrip Mentah
    _pdf_section_heading(pdf, "5. Lampiran Transkrip Mentah")
    pdf.set_font("Helvetica", "", 9.5)
    pdf.set_text_color(70, 70, 70)
    pdf.multi_cell(0, 5.5, _sanitize_latin1(transcript))

    return bytes(pdf.output())


def export_to_docx(notes: Dict[str, Any], transcript: str, meta: Dict[str, Any]) -> bytes:
    """
    Membangun dokumen Microsoft Word (.docx) secara eksplisit menggunakan `python-docx`.

    Cara kerja teknis:
    - Membuat objek `Document()`, lalu mengatur margin halaman menjadi 0.8 inci.
    - Menambahkan judul utama (`add_heading(..., level=0)`), sub-judul bagian (`level=1`),
      serta paragraf dengan style bawaan `"List Bullet"` untuk daftar poin dan tugas.
    - Menulis hasil dokumen ke `io.BytesIO()` di memori dan mengembalikan `bytes`.

    Args:
        notes: Dictionary notulen terstruktur 5 bagian.
        transcript: Teks transkrip mentah.
        meta: Metadata proses.

    Returns:
        Bytes file DOCX siap unduh.
    """
    doc = Document()

    # Pengaturan margin dokumen
    for section in doc.sections:
        section.top_margin = Inches(0.8)
        section.bottom_margin = Inches(0.8)
        section.left_margin = Inches(0.8)
        section.right_margin = Inches(0.8)

    # Pengaturan font default dokumen
    normal_style = doc.styles["Normal"]
    normal_style.font.name = "Calibri"
    normal_style.font.size = Pt(11)

    # 1. Judul Topik
    judul = notes.get("judul_topik", "Notulen Tanpa Judul")
    doc.add_heading(judul, level=0)

    meta_para = doc.add_paragraph()
    meta_run = meta_para.add_run(
        f"Dibuat: {meta.get('created_at', '-')}  |  "
        f"Sumber: {meta.get('source_type', '-')}  |  "
        f"Jumlah Kata: {meta.get('word_count', 0)}"
    )
    meta_run.italic = True
    meta_run.font.size = Pt(9.5)
    meta_run.font.color.rgb = RGBColor(100, 100, 100)

    # 2. Ringkasan Eksekutif
    doc.add_heading("1. Ringkasan Eksekutif", level=1)
    doc.add_paragraph(notes.get("ringkasan_eksekutif", "-"))

    # 3. Poin-Poin Materi / Keputusan
    doc.add_heading("2. Poin-Poin Materi / Keputusan", level=1)
    for poin in notes.get("poin_materi", []):
        doc.add_paragraph(str(poin), style="List Bullet")

    # 4. Daftar Tugas / Action Items
    doc.add_heading("3. Daftar Tugas (Action Items)", level=1)
    action_items = notes.get("action_items", [])
    if not action_items:
        doc.add_paragraph("Tidak ada action item spesifik yang disebutkan.")
    else:
        for item in action_items:
            p = doc.add_paragraph(style="List Bullet")
            run_tugas = p.add_run(str(item.get("tugas", "-")))
            run_tugas.bold = True
            p.add_run(
                f" — PIC: {item.get('penanggung_jawab', 'Tidak disebutkan')} "
                f"| Deadline: {item.get('deadline', 'Tidak disebutkan')}"
            )

    # 5. Kata Kunci
    doc.add_heading("4. Kata Kunci & Istilah Penting", level=1)
    keywords = ", ".join(str(k) for k in notes.get("kata_kunci", [])) or "-"
    doc.add_paragraph(keywords)

    # 6. Lampiran Transkrip Mentah
    doc.add_heading("5. Lampiran Transkrip Mentah", level=1)
    trans_para = doc.add_paragraph(transcript)
    trans_para.runs[0].font.size = Pt(10)
    trans_para.runs[0].font.color.rgb = RGBColor(75, 75, 75)

    # Simpan ke buffer memori tanpa menulis file fisik ke disk
    buffer = io.BytesIO()
    doc.save(buffer)
    buffer.seek(0)
    return buffer.getvalue()
