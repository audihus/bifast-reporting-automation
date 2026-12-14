import os
import sys
import csv
import glob
import requests
import openpyxl
from openpyxl.styles import Alignment
from datetime import date, datetime, timedelta

from config_loader import load_env


# Memuat konfigurasi dari .env
CFG = load_env()

ROOT_DIR = CFG["ROOT_DIR"]
APP_DIR = os.path.dirname(os.path.abspath(__file__))
DIR_INCOMING = os.path.join(ROOT_DIR, "incoming")
DIR_ARCHIVE_RAW = os.path.join(ROOT_DIR, "archive", "raw_input")
FILE_AUDIT_LOG = os.path.join(APP_DIR, "logs", "audit_log.csv")
URL_WEBHOOK = CFG["WEBHOOK_URL"]
OUTPUT_BANK_SUFFIX = CFG.get("OUTPUT_BANK_SUFFIX", "Bank_Contoh")

HEADER_DATA = {
    "bank_type": CFG["BANK_TYPE"],
    "bank_name": CFG["BANK_NAME"],
    "pic_name": CFG["PIC_NAME"],
    "jabatan": CFG["JABATAN"],
    "departemen": CFG["DEPARTEMEN"],
    "hp": CFG["HP"],
    "email": CFG["EMAIL"],
}

BULAN_ID = [
    "Januari", "Februari", "Maret", "April", "Mei", "Juni",
    "Juli", "Agustus", "September", "Oktober", "November", "Desember",
]


def format_tanggal(d, dengan_tahun=True):
    teks = f"{d.day:02d} {BULAN_ID[d.month - 1]}"
    return f"{teks} {d.year}" if dengan_tahun else teks


def catat_audit(tahap, status, nama_file="-", periode="-", keterangan="-"):
    os.makedirs(os.path.dirname(FILE_AUDIT_LOG), exist_ok=True)
    file_baru = not os.path.exists(FILE_AUDIT_LOG)
    waktu = datetime.now().strftime("%Y-%m-%d %H:%M:%S")

    with open(FILE_AUDIT_LOG, mode="a", newline="", encoding="utf-8") as f:
        writer = csv.writer(f)
        if file_baru:
            writer.writerow(["waktu", "tahap", "status", "nama_file", "periode", "pic", "keterangan"])
        writer.writerow([waktu, tahap, status, nama_file, periode, HEADER_DATA["pic_name"], keterangan])


def process_and_send():
    print("Memantau folder incoming...")
    files = glob.glob(os.path.join(DIR_INCOMING, "*.xlsx"))

    # Kondisi normal jika baru 1 file yang masuk
    if len(files) < 2:
        print("Menunggu file lengkap. Butuh 2 file Excel.")
        return

    # Kondisi gagal jika ada file sisa menumpuk
    if len(files) > 2:
        pesan = f"Ditemukan {len(files)} file di folder incoming, seharusnya 2 file"
        print(f"PERINGATAN {pesan}")
        for f in files:
            print(f"  - {os.path.basename(f)}")
        catat_audit("MERGE_EXCEL", "GAGAL", keterangan=pesan)
        sys.exit(1)

    # Logika deteksi File A dan File B
    file_a, file_b = None, None
    for f in files:
        try:
            wb_check = openpyxl.load_workbook(f, data_only=True)
            ws4 = wb_check["FORM4_SUCCESSRATEBIFAST"]
            nilai_a7 = ws4["A7"].value
            mtime = os.path.getmtime(f)
            wb_check.close()

            print(f"{os.path.basename(f)} -> FORM4 A7 {repr(nilai_a7)}, modified {mtime}")

            if nilai_a7 is None or str(nilai_a7).strip() == "":
                file_a = f
            else:
                file_b = f
        except Exception as e:
            print(f"Gagal baca {os.path.basename(f)} {e}")

    if not file_a or not file_b:
        pesan = "Gagal mengenali pasangan File A dan File B berdasarkan isi FORM4 A7"
        print(pesan)
        catat_audit("MERGE_EXCEL", "GAGAL", keterangan=pesan)
        sys.exit(1)

    print("Mulai proses merge data...")
    wb_dst = openpyxl.load_workbook(file_a, data_only=False)
    wb_src = openpyxl.load_workbook(file_b, data_only=False)

    # 1. Merge Row 7 FORM 4 (File B -> File A)
    ws_src = wb_src["FORM4_SUCCESSRATEBIFAST"]
    ws_dst_form4 = wb_dst["FORM4_SUCCESSRATEBIFAST"]
    for col in ("A", "B", "C", "D", "E", "F", "G"):
        ws_dst_form4[f"{col}7"].value = ws_src[f"{col}7"].value

    # 2. Cek dan Isi NIHIL di FORM 2
    ws_dst_form2 = wb_dst["FORM2_LOGGANGGUANBIFAST"]
    is_empty = all(
        ws_dst_form2[f"{col}7"].value is None or str(ws_dst_form2[f"{col}7"].value).strip() == ""
        for col in ("B", "C", "D", "E", "F", "G", "H", "I", "J", "K", "L", "M", "N", "O")
    )
    if is_empty:
        ws_dst_form2["B7"].value = "NIHIL"
        ws_dst_form2["B7"].alignment = Alignment(horizontal="center", vertical="center")
        status_gangguan = "Status gangguan NIHIL"
    else:
        status_gangguan = "Terdapat catatan gangguan di FORM2"

    # 3. Hitung Periode Tanggal
    today = date.today()
    days_since_tuesday = (today.weekday() - 1) % 7
    periode_selesai = today - timedelta(days=days_since_tuesday)
    periode_mulai = periode_selesai - timedelta(days=6)

    # 4. Isi Header FORM 1
    ws_header = wb_dst["FORM1_HEADER"]
    ws_header["C4"] = HEADER_DATA["bank_type"]
    ws_header["C5"] = HEADER_DATA["bank_name"]
    ws_header["C8"] = int(periode_mulai.strftime("%Y%m%d"))
    ws_header["C9"] = int(periode_selesai.strftime("%Y%m%d"))
    ws_header["C12"] = HEADER_DATA["pic_name"]
    ws_header["C13"] = HEADER_DATA["jabatan"]
    ws_header["C14"] = HEADER_DATA["departemen"]
    ws_header["C15"] = HEADER_DATA["hp"]
    ws_header["C16"] = HEADER_DATA["email"]

    # 5. Hapus Sheet Ekstra
    keep_sheets = ("FORM1_HEADER", "FORM2_LOGGANGGUANBIFAST", "FORM3_AVAILIBILITYBIFAST", "FORM4_SUCCESSRATEBIFAST")
    for name in wb_dst.sheetnames:
        if name not in keep_sheets:
            del wb_dst[name]

    # 6. Simpan File Laporan Sementara
    nama_file_final = f"GSABIFAST_{periode_mulai.strftime('%Y%m%d')}_{OUTPUT_BANK_SUFFIX}.xlsx"
    output_path = os.path.join(APP_DIR, nama_file_final)
    wb_dst.save(output_path)
    wb_dst.close()
    wb_src.close()

    # 7. Pengiriman ke n8n
    terkirim = False
    beda_tahun = periode_mulai.year != periode_selesai.year
    teks_periode = (
        f"{format_tanggal(periode_mulai, dengan_tahun=beda_tahun)} "
        f"sampai dengan {format_tanggal(periode_selesai)}"
    )
    try:
        with open(output_path, "rb") as f:
            paket_file = {
                "data": (
                    nama_file_final,
                    f,
                    "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                )
            }
            kirim = requests.post(
                URL_WEBHOOK,
                data={"teks_periode": teks_periode},
                files=paket_file,
                timeout=60,
            )

        if kirim.status_code == 200:
            terkirim = True
            print("File berhasil dikirim ke n8n.")
        else:
            print(f"Gagal, n8n membalas status {kirim.status_code}.")
    except requests.RequestException as e:
        print(f"Gagal mengirim ke n8n {e}")

    # Kalau gagal kirim, hentikan dengan kode error agar n8n mengirim peringatan
    if not terkirim:
        catat_audit("KIRIM_WEBHOOK", "GAGAL", nama_file_final, teks_periode, "Gagal mengirim file ke webhook n8n")
        print("File input dan hasil merge dibiarkan di tempat untuk retry.")
        sys.exit(1)

    # 8. Arsipkan file mentah ke raw_input, hapus file temp, dan catat audit trail
    os.makedirs(DIR_ARCHIVE_RAW, exist_ok=True)
    prefix = periode_mulai.strftime("%Y%m%d")
    os.replace(file_a, os.path.join(DIR_ARCHIVE_RAW, f"{prefix}_{os.path.basename(file_a)}"))
    os.replace(file_b, os.path.join(DIR_ARCHIVE_RAW, f"{prefix}_{os.path.basename(file_b)}"))
    os.remove(output_path)

    catat_audit("MERGE_DAN_KIRIM_REVIEW", "BERHASIL", nama_file_final, teks_periode, status_gangguan)
    print(f"Selesai. File mentah diarsipkan di {DIR_ARCHIVE_RAW}.")


if __name__ == "__main__":
    process_and_send()