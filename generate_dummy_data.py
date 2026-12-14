import os
import openpyxl
from config_loader import load_env

CFG = load_env()
ROOT_DIR = CFG["ROOT_DIR"]
DIR_INCOMING = os.path.join(ROOT_DIR, "incoming")


def buat_template_dasar(wb):
    # Sheet 1: FORM1_HEADER
    ws1 = wb.active
    ws1.title = "FORM1_HEADER"
    labels = {
        "B4": "Jenis Pelapor",
        "B5": "Nama Institusi",
        "B8": "Periode Mulai",
        "B9": "Periode Selesai",
        "B12": "Nama PIC",
        "B13": "Jabatan",
        "B14": "Departemen",
        "B15": "Nomor HP",
        "B16": "Email",
    }
    for cell, text in labels.items():
        ws1[cell] = text

    # Sheet 2: FORM2_LOGGANGGUANBIFAST
    ws2 = wb.create_sheet("FORM2_LOGGANGGUANBIFAST")
    ws2["B6"] = "Keterangan Gangguan"

    # Sheet 3: FORM3_AVAILIBILITYBIFAST
    ws3 = wb.create_sheet("FORM3_AVAILIBILITYBIFAST")
    ws3["A6"] = "Layanan"
    ws3["B6"] = "Target SLA"
    ws3["C6"] = "Realisasi Availability"
    ws3["A7"] = "BI-FAST Core System"
    ws3["B7"] = "99.90%"
    ws3["C7"] = "99.99%"

    # Sheet 4: FORM4_SUCCESSRATEBIFAST
    ws4 = wb.create_sheet("FORM4_SUCCESSRATEBIFAST")
    headers_f4 = ["Layanan", "Total Transaksi", "Sukses", "Gagal Sistem", "Gagal Nasabah", "Success Rate", "Status"]
    for idx, text in enumerate(headers_f4, start=1):
        ws4.cell(row=6, column=idx, value=text)


def main():
    os.makedirs(DIR_INCOMING, exist_ok=True)

    # 1. File A: Laporan Availability (FORM4 A7 kosong, punya sheet ekstra)
    wb_a = openpyxl.Workbook()
    buat_template_dasar(wb_a)
    ws_extra = wb_a.create_sheet("PETUNJUK_PENGISIAN")
    ws_extra["A1"] = "Sheet ini akan dihapus otomatis saat proses merge."
    path_a = os.path.join(DIR_INCOMING, "DUMMY_Availability_BIFAST.xlsx")
    wb_a.save(path_a)
    wb_a.close()

    # 2. File B: Laporan Success Rate (FORM4 baris 7 terisi data)
    wb_b = openpyxl.Workbook()
    buat_template_dasar(wb_b)
    ws4_b = wb_b["FORM4_SUCCESSRATEBIFAST"]
    data_row_7 = ["BI-FAST Credit Transfer", 150000, 149970, 5, 25, "99.98%", "Normal"]
    for idx, val in enumerate(data_row_7, start=1):
        ws4_b.cell(row=7, column=idx, value=val)
    path_b = os.path.join(DIR_INCOMING, "DUMMY_SuccessRate_BIFAST.xlsx")
    wb_b.save(path_b)
    wb_b.close()

    print("Berhasil membuat 2 file Excel contoh di folder incoming:")
    print(f"  1. {path_a}")
    print(f"  2. {path_b}")


if __name__ == "__main__":
    main()