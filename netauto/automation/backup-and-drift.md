# Configuration backup dan drift detection

Tooling ini menambahkan backup konfigurasi FRR yang bersifat read-only, verifikasi integritas snapshot, dan pemeriksaan perbedaan terhadap baseline hasil render Ansible.

> **Batas status:** script dan unit test sudah tersedia. Belum ada backup runtime yang diambil dari router karena lab Containerlab belum di-deploy. Jangan menganggap direktori backup berisi bukti konfigurasi aktual sampai perintah backup berhasil dijalankan pada lab aktif.

## 1. Prasyarat

- Lab Containerlab sudah di-deploy dan kedua container FRR berjalan.
- Docker CLI dapat mengakses Docker daemon.
- Jalankan perintah dari root repository.
- Python 3.10 atau lebih baru.

Periksa prasyarat tanpa mengubah host:

```sh
python scripts/preflight_lab.py
```

Script preflight hanya membaca versi executable, status Docker daemon, dan keberadaan image lokal. Script tidak melakukan pull image, build image, membuat container, atau deploy lab.

## 2. Ambil backup konfigurasi

Backup semua router:

```sh
python scripts/backup_frr_configs.py
```

Backup satu router:

```sh
python scripts/backup_frr_configs.py --node router-core-01
```

Lokasi default:

```text
netauto/automation/backups/YYYYMMDDTHHMMSSZ/
├── router-core-01.conf
├── router-core-02.conf
└── manifest.json
```

Setiap backup diambil melalui perintah read-only:

```sh
docker exec <container> vtysh -c "show running-config"
```

Script menggunakan direktori sementara dan baru mempublikasikan snapshot setelah seluruh router yang dipilih berhasil dibaca. Jika satu router gagal, direktori sementara dibersihkan dan tidak ada snapshot parsial yang diterbitkan. Snapshot yang sudah ada tidak ditimpa.

### Keamanan backup

- File konfigurasi dapat mengandung alamat internal, nama perangkat, atau kredensial jika kelak ditambahkan.
- Direktori dibuat dengan izin `0700`; file konfigurasi dan manifest dengan izin `0600` pada sistem POSIX.
- Folder backup dikecualikan oleh `netauto/.gitignore`.
- **Jangan commit, upload ke issue publik, atau membagikan backup mentah.**
- Simpan salinan terenkripsi di lokasi privat sesuai kebijakan organisasi jika diperlukan.

## 3. Verifikasi integritas backup

Periksa hash, daftar file, dan permission snapshot:

```sh
python scripts/verify_backup_manifest.py \
  --backup-dir netauto/automation/backups/<TIMESTAMP>
```

Verifier memeriksa:
- Struktur JSON manifest tanpa nama field duplikat, termasuk pada entri router.
- SHA-256 setiap file konfigurasi terhadap manifest.
- Nama node dan nama file sesuai allowlist lab.
- Tidak ada path traversal, symlink konfigurasi, atau file konfigurasi tambahan yang tidak tercatat.
- Permission direktori `0700` dan file `0600` pada sistem POSIX.

Exit code `0` berarti integritas dan pemeriksaan permission lulus. Exit code `1` berarti snapshot tidak valid atau ada file yang tidak sesuai. Verifier bersifat read-only dan tidak memperbaiki atau mengubah backup.

## 4. Periksa configuration drift

Bandingkan snapshot baseline FRR yang dihasilkan dari inventori/template dengan konfigurasi aktual hasil backup:

```sh
python scripts/check_config_drift.py \
  --expected netauto/lab/configs/router-core-01/frr.conf \
  --actual netauto/automation/backups/<TIMESTAMP>/router-core-01.conf
```

Hasil:
- Exit code `0`: tidak ada perbedaan directive setelah normalisasi.
- Exit code `2`: ada directive baseline yang hilang atau directive aktual yang tidak diharapkan.
- Exit code `1`: file tidak dapat dibaca.

Pemeriksaan mengabaikan komentar, baris kosong, pembungkus output FRR, dan urutan directive dalam konteks yang sama. Indentasi relatif menentukan konteks (misalnya `interface eth1 > ip address ...`), sehingga pertukaran alamat antarinterface atau pemindahan directive ke address-family lain terdeteksi. Duplikasi tetap dihitung per konteks. Baris versi FRR diabaikan karena merupakan metadata runtime.

Perbedaan adalah sinyal untuk ditinjau, bukan instruksi untuk langsung menimpa konfigurasi. Periksa konteks perubahan sebelum membuat playbook remediasi. Jangan menerapkan konfigurasi otomatis berdasarkan hasil drift tanpa review dan persetujuan.

## 5. Batasan

- Backup mengambil output `show running-config`, bukan image perangkat atau database Docker.
- Tidak ada restore otomatis. Restore memerlukan prosedur terpisah, review konfigurasi, dan persetujuan operator.
- Perbandingan baseline dan running config bersifat directive-based dan bergantung pada struktur indentasi FRR. Ini bukan parser semantik lengkap: perubahan urutan yang bermakna atau hierarki yang tidak tercermin pada indentasi belum tentu terdeteksi, dan default yang diserialisasi FRR dapat muncul sebagai drift. Tinjau perbedaan secara manual.
- Pengujian CI memakai mock subprocess dan file fixture. Pengujian tersebut tidak membuktikan bahwa container FRR sungguhan tersedia atau dapat diakses.
