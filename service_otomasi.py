import csv
import os
import subprocess
import sys
import threading
from datetime import datetime

from flask import Flask, jsonify, request

from config_loader import load_env

CFG = load_env()

ROOT_DIR = CFG["ROOT_DIR"]
APP_DIR = os.path.dirname(os.path.abspath(__file__))
SCRIPT = os.path.join(APP_DIR, "otomasi_laporan.py")
DIR_PENDING = os.path.join(ROOT_DIR, "pending_review")
DIR_ARCHIVE_APPROVED = os.path.join(ROOT_DIR, "archive", "approved")
DIR_ARCHIVE_REJECTED = os.path.join(ROOT_DIR, "archive", "rejected")
FILE_AUDIT_LOG = os.path.join(APP_DIR, "logs", "audit_log.csv")
PIC_NAME = CFG["PIC_NAME"]

app = Flask(__name__)
lock = threading.Lock()


def catat_audit(tahap, status, nama_file="-", periode="-", keterangan="-"):
    os.makedirs(os.path.dirname(FILE_AUDIT_LOG), exist_ok=True)
    file_baru = not os.path.exists(FILE_AUDIT_LOG)
    waktu = datetime.now().strftime("%Y-%m-%d %H:%M:%S")

    with open(FILE_AUDIT_LOG, mode="a", newline="", encoding="utf-8") as f:
        writer = csv.writer(f)
        if file_baru:
            writer.writerow(["waktu", "tahap", "status", "nama_file", "periode", "pic", "keterangan"])
        writer.writerow([waktu, tahap, status, nama_file, periode, PIC_NAME, keterangan])


@app.post("/proses")
def proses():
    if not lock.acquire(blocking=False):
        return jsonify(status="sibuk", output="Proses lain sedang berjalan"), 409
    try:
        hasil = subprocess.run(
            [sys.executable, SCRIPT],
            capture_output=True,
            text=True,
            timeout=300,
        )
        berhasil = hasil.returncode == 0
        status = "selesai" if berhasil else "error"
        http_code = 200 if berhasil else 500
        return jsonify(status=status, output=hasil.stdout, error=hasil.stderr), http_code
    except subprocess.TimeoutExpired:
        return jsonify(status="timeout", output="", error="Proses melebihi batas 300 detik"), 500
    finally:
        lock.release()


@app.post("/finalisasi")
def finalisasi():
    data = request.get_json(silent=True) or {}
    nama_file = os.path.basename(str(data.get("nama_file", "")).strip())
    keputusan = str(data.get("keputusan", "")).strip().lower()
    periode = str(data.get("periode", "-")).strip() or "-"

    if not nama_file or not nama_file.endswith(".xlsx"):
        return jsonify(status="error", message="Nama file tidak valid"), 400

    if keputusan not in ("approve", "reject"):
        return jsonify(status="error", message="Keputusan harus Approve atau Reject"), 400

    sumber_path = os.path.join(DIR_PENDING, nama_file)
    if not os.path.exists(sumber_path):
        return jsonify(status="tidak_ditemukan", file=nama_file), 404

    if keputusan == "approve":
        folder_tujuan = DIR_ARCHIVE_APPROVED
        status_log = "APPROVED"
        keterangan = "Laporan disetujui dan dikirim ke mentor"
    else:
        folder_tujuan = DIR_ARCHIVE_REJECTED
        status_log = "REJECTED"
        keterangan = "Laporan ditolak saat proses review"

    os.makedirs(folder_tujuan, exist_ok=True)
    os.replace(sumber_path, os.path.join(folder_tujuan, nama_file))
    catat_audit("FINAL_APPROVAL", status_log, nama_file, periode, keterangan)

    return jsonify(status=status_log.lower(), file=nama_file), 200


if __name__ == "__main__":
    app.run(host="127.0.0.1", port=5055)