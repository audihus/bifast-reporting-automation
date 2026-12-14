# BI-FAST Weekly Reporting Automation (Local-First & Compliance-Ready)

Sistem otomasi end-to-end untuk pengolahan, validasi, persetujuan (Human-in-the-Loop), dan pengarsipan laporan mingguan Availability dan Success Rate BI-FAST. Sistem ini dirancang dengan arsitektur **100% lokal (on-premise)** untuk mematuhi kebijakan keamanan dan kerahasiaan data perbankan tanpa bergantung pada layanan cloud pihak ketiga.

## Latar Belakang Masalah

Setiap minggunya dari Pihak Bank perlu melaporkan ketersediaan BI-FAST untuk periode hari Rabu sampai Selasa. Penyusunan laporan mingguan BI-FAST membutuhkan penggabungan data dari dua sumber terpisah (laporan Availability dari ITO dan laporan Success Rate dari BOS), pengisian metadata pelapor, pengecekan status gangguan, serta persetujuan berjenjang sebelum dikirimkan. Proses manual mulai dari pengunduhan hingga pengiriman memakan waktu sekitar 5 menit berulang setiap minggu dan berisiko menimbulkan kesalahan penulisan periode maupun kelalaian pengarsipan bukti audit.

## Arsitektur Sistem

Sistem memisahkan lapisan orkestrasi (n8n di dalam Docker) dengan lapisan pemrosesan file dan tata kelola dokumen (Python & Flask di host lokal) melalui jaringan loopback yang terisolasi (`127.0.0.1`).

```mermaid
flowchart TD
    A[Email Laporan Masuk] --> B[n8n Workflow 1: Gmail Trigger]
    B --> C[Simpan Lampiran ke Folder incoming/]
    C --> D[HTTP POST ke Flask Bridge :5055/proses]
    D --> E{Cek Kelengkapan 2 File}
    E -- Kurang dari 2 --> F[Tunggu File Berikutnya]
    E -- Lengkap 2 File --> G[Python: Merge Excel & Validasi FORM 2/4]
    G --> H[Arsipkan File Mentah ke archive/raw_input/]
    G --> I[Catat Proses ke logs/audit_log.csv]
    G --> J[Kirim Hasil Merge ke Webhook Workflow 2]
    J --> K[n8n Workflow 2: Simpan ke pending_review/]
    K --> L[Kirim Email Review & Tunggu Keputusan HITL]
    L --> M{Keputusan Reviewer}
    M -- Approve --> N[Kirim Laporan Resmi via Email]
    N --> O[POST /finalisasi -> Pindah ke archive/approved/]
    M -- Reject --> P[POST /finalisasi -> Pindah ke archive/rejected/]
    O --> Q[Catat Keputusan Akhir ke logs/audit_log.csv]
    P --> Q
```
## Keputusan Teknis dan Tata Kelola (IT Governance)

* **Pemrosesan Lokal (Local-First Compliance):** Semua file Excel diproses langsung di komputer lokal. Sistem tidak mengirim data bank ke layanan cloud atau pihak ketiga agar kerahasiaan data tetap terjaga.
* **Jembatan Penghubung Lokal (Docker-to-Host Bridge):** Sistem memakai layanan kecil Flask sebagai penghubung antara n8n dan skrip Python. Koneksi ini dibatasi hanya untuk komputer sendiri (`127.0.0.1`) sehingga tidak bisa diakses dari jaringan luar.
* **Persetujuan Manusia (Human-in-the-Loop Approval):** Sistem menahan pengiriman laporan resmi sebelum disetujui. Reviewer wajib memeriksa hasil penggabungan file dan menekan tombol Approve atau Reject terlebih dahulu.
* **Pengaturan Penyimpanan Dokumen (Document Lifecycle Management):** Sistem memindahkan file secara otomatis sesuai tahap prosesnya. File dipisahkan ke folder masuk (`incoming/`), menunggu pengecekan (`pending_review/`), arsip file mentah (`archive/raw_input/`), disetujui (`archive/approved/`), dan ditolak (`archive/rejected/`).
* **Pencatatan Riwayat Aktivitas (Audit Trail Logging):** Sistem mencatat setiap proses secara berurutan ke dalam file `logs/audit_log.csv`. Catatan ini berisi waktu proses, status gangguan sistem, dan keputusan persetujuan akhir sebagai bukti audit.
* **Peringatan Otomatis Saat Gagal (Resilience & Error Alerting):** Sistem mengirim sinyal gagal (kode HTTP `500`) jika terjadi kesalahan saat memproses atau mengirim file. Sinyal ini memicu n8n untuk langsung mengirim email peringatan ke admin.

## Struktur Proyek

```text
gsabifast-app/
├── workflows/
│   ├── workflow_1_ingestion.json   # Alur n8n penangkap email & pemicu proses
│   └── workflow_2_approval.json    # Alur n8n approval HITL & finalisasi arsip
├── config_loader.py                # Modul pembaca konfigurasi environment
├── generate_dummy_data.py          # Generator data Excel buatan untuk simulasi demo
├── otomasi_laporan.py              # Logika utama merge Excel, validasi, & audit log
├── service_otomasi.py              # REST API jembatan (Flask) untuk n8n
├── requirements.txt                # Daftar dependensi Python
├── .env.example                    # Template konfigurasi environment
├── .gitignore                      # Daftar pengecualian file sensitif dan log
└── README.md                       # Dokumentasi proyek
```

## Cara Menjalankan Simulasi Demo

1. **Siapkan Environment Python**
   ```bash
   pip install -r requirements.txt
   ```

2. **Konfigurasi Variabel Lokal**
   Salin file `.env.example` menjadi `.env`, lalu sesuaikan nilai `ROOT_DIR` dengan folder kerja lokal kamu.
   ```bash
   cp .env.example .env
   ```

3. **Jalankan Layanan Jembatan Flask**
   ```bash
   python service_otomasi.py
   ```

4. **Impor Workflow ke n8n**
   Impor file `workflows/workflow_1_ingestion.json` dan `workflows/workflow_2_approval.json` ke instance n8n lokal kamu, lalu sesuaikan kredensial Gmail.

5. **Buat Data Contoh Buatan (Synthetic Data)**
   Jalankan skrip generator untuk membuat dua file Excel contoh di dalam folder `incoming/`:
   ```bash
   python generate_dummy_data.py
   ```
   Setelah file terbuat, picu endpoint `http://127.0.0.1:5055/proses` atau jalankan Workflow 1 untuk melihat alur penggabungan, email approval, hingga pengarsipan otomatis.