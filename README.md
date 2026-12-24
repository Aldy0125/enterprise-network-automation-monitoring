# Otomasi dan pemantauan jaringan perusahaan

Saya menggunakan jaringan virtual untuk mempelajari cara membuat konfigurasi router dari inventori, memeriksa konektivitas, serta memisahkan akses perangkat IoT. Dengan menyimpan rancangan dalam kode, saya dapat menelusuri perubahan dan mengulang pengujian.

> **Status pengujian** — Inventori YAML, templat Jinja2, otomasi Ansible, rancangan lab Containerlab, pemeriksaan topologi, pencadangan, dan konfigurasi Prometheus serta Grafana sudah tersedia. Lab dua router FRR dan layanan pemantauan belum dijalankan di perangkat tujuan. Uji otomatis dan simulasi belum membuktikan konektivitas OSPF, ping, VLAN, atau IoT pada jaringan aktif.

## Tujuan

1. Merancang jaringan kecil dengan VLAN dan perutean antar-VLAN.
2. Menghasilkan konfigurasi perangkat dari satu inventori YAML.
3. Memantau ketersediaan perangkat, waktu respons, dan trafik antarmuka melalui dasbor dan peringatan.
4. Memisahkan sensor IoT dan perantara pesan MQTT dengan aturan akses yang jelas.
5. Mendokumentasikan pengujian agar dapat diulang.

## Batasan

- Lab berjalan pada lingkungan virtual di satu laptop; tidak ada perangkat fisik.
- Ini bukan sistem produksi. Skala dan kinerja yang dilaporkan hanya berlaku untuk lab ini.
- Containerlab menggunakan Docker pada Linux/WSL2. Penerapan lab harus diuji pada laptop sebelum status lab dapat dinyatakan aktif.
- Lab awal memakai dua router FRR dan Linux bridge privat. Bridge tersebut bukan switch Cisco dan belum menyediakan VLAN/SVI.
- Pemantauan awal hanya menguji keterjangkauan dan waktu respons alamat pengelolaan melalui ICMP. SNMP/penghitung antarmuka belum tersedia.
- Tidak ada penerapan, perubahan DNS/hosting, atau konfigurasi perangkat aktif yang dilakukan oleh GitHub Actions atau skrip pemeriksaan awal.
- Pencadangan dan verifikasi langsung hanya berjalan setelah lab aktif; uji unit menyimulasikan respons dan tetap perlu dilengkapi pengujian jaringan langsung.

## Dokumen

| Dokumen | Isi |
|---|---|
| [Ringkasan proyek](netauto/docs/00-ringkasan-proyek.md) | Masalah, ruang lingkup, dan ukuran keberhasilan |
| [Arsitektur dan rencana alamat IP](netauto/docs/01-arsitektur-dan-ip-plan.md) | Lab bootstrap, VLAN target, dan rencana alamat IP |
| [Rencana pengembangan](netauto/docs/02-roadmap.md) | Fase kerja dan daftar periksa |
| [Panduan lab Containerlab](netauto/lab/README.md) | Persiapan, penerapan manual, verifikasi, dan penghentian lab |
| [Pemeriksaan awal dan verifikasi](netauto/lab/runtime-verification.md) | Pemeriksaan Docker, Containerlab, OSPF, route, dan ping |
| [Pencadangan dan deteksi perubahan](netauto/automation/backup-and-drift.md) | Cadangan privat, manifest SHA-256, dan perbandingan konfigurasi |
| [Layanan pemantauan](netauto/monitoring/README.md) | Prometheus, Blackbox Exporter, Grafana, dasbor, dan aturan peringatan |
| [ADR-0001](netauto/docs/decisions/ADR-0001-platform-lab.md) | Keputusan platform lab |

## Pengujian lokal tanpa perangkat

Jalankan dari direktori utama proyek dengan Python 3.10 atau lebih baru. Gunakan lingkungan virtual jika perlu.

```sh
python -m pip install -r requirements-test.txt
python -m compileall -q scripts tests
python -m unittest discover -s tests -v
python scripts/validate_topology.py
python scripts/validate_monitoring.py
```

Tes memeriksa inventori, konflik alamat IP/VLAN, keluaran Jinja2, struktur topologi Containerlab, isolasi bridge, cadangan atomik, izin file, normalisasi drift, pemeriksaan awal tanpa perubahan, logika verifikasi OSPF/ping, serta konsistensi Prometheus/Grafana. Pengujian menyimulasikan proses eksternal tanpa membuat kontainer atau menghubungi perangkat.

## Dua alur inventori

| Inventori | Tujuan | Eksekusi |
|---|---|---|
| `inventory/hosts.yml` | Contoh render konfigurasi IOS-style untuk dua router dan satu switch | Lokal, tanpa koneksi perangkat |
| `inventory/lab_hosts.yml` | Pembuatan konfigurasi awal FRR untuk dua router Containerlab | Lokal, tanpa koneksi SSH |

Contoh konfigurasi IOS-style tetap disimpan untuk demonstrasi template umum. Lab virtual yang baru menggunakan FRR dan Linux bridge. Keduanya merupakan alur terpisah dan tidak boleh dianggap sebagai konfigurasi yang sudah diterapkan ke perangkat.

### Membuat konfigurasi FRR

```sh
ansible-playbook -i inventory/lab_hosts.yml playbooks/render_frr_configs.yml --syntax-check
ansible-playbook -i inventory/lab_hosts.yml playbooks/render_frr_configs.yml
git diff -- netauto/lab/configs/
```

Playbook menggunakan `connection: local`. Berkas keluaran berada di [netauto/lab/configs](netauto/lab/configs/), dan menjadi konfigurasi awal untuk topologi Containerlab.

## Pemeriksaan awal dan verifikasi saat lab aktif

Jalankan pemeriksaan ini sebelum menyiapkan lab secara manual.

```sh
python scripts/preflight_lab.py
```

Perintah tersebut memeriksa executable Docker/Containerlab, status daemon, dan image lokal. Image yang hilang dilaporkan sebagai warning; tidak ada pull/build/deploy otomatis.

Setelah operator meninjau prasyarat dan melakukan penerapan manual, verifikasi enam kondisi terkait hubungan tetangga OSPF, rute OSPF, dan ping loopback:

```sh
python scripts/verify_frr_lab.py
```

Hasil yang diharapkan adalah `6/6 checks passed`. Sampai lab dijalankan, status pengujian langsung tetap **belum diverifikasi**. Lihat [panduan verifikasi lab](netauto/lab/runtime-verification.md).

## Pencadangan dan pemeriksaan perubahan konfigurasi

Setelah lab aktif, ambil salinan konfigurasi:

```sh
python scripts/backup_frr_configs.py
python scripts/verify_backup_manifest.py --backup-dir netauto/automation/backups/<TIMESTAMP>
```

Cadangan disimpan lokal di `netauto/automation/backups/`, dengan manifest SHA-256, izin direktori `0700`, dan izin file `0600` pada sistem POSIX. Verifikasi salinan dengan `scripts/verify_backup_manifest.py`. Folder ini dikecualikan dari Git; konfigurasi mentah jangan di-commit.

Bandingkan salinan dengan acuan yang dihasilkan Ansible.

```sh
python scripts/check_config_drift.py \
  --expected netauto/lab/configs/router-core-01/frr.conf \
  --actual netauto/automation/backups/<TIMESTAMP>/router-core-01.conf
```

Jika konfigurasi berbeda dari acuan, periksa penyebabnya terlebih dahulu. Program tidak memulihkan atau mengubah konfigurasi secara otomatis. Baca [panduan pencadangan dan perbandingan konfigurasi](netauto/automation/backup-and-drift.md).

## Pemantauan dengan Prometheus dan Grafana

Pemantauan awal menggunakan Prometheus, Blackbox Exporter, dan Grafana untuk ketersediaan dan waktu respons ICMP kedua router. Dasbor dan aturan peringatan dibuat dari berkas di Git. Kontainer pemantauan bergabung ke jaringan eksternal Docker `enam-mgmt`. Dasbor dan Prometheus hanya menerima koneksi melalui `127.0.0.1`.

Jalankan layanan hanya setelah lab aktif, file `.env` lokal dibuat dengan kata sandi Grafana yang kuat, dan `docker compose config --quiet` lulus.

```sh
python scripts/validate_monitoring.py
cd netauto/monitoring
cp .env.example .env
# Ganti password contoh sebelum menjalankan stack.
docker compose config --quiet
docker compose up -d
```

Lihat [panduan pemantauan](netauto/monitoring/README.md). Saat ini belum ada SNMP, penghitung antarmuka, Alertmanager, atau notifikasi eksternal.

## Hasil uji otomatis historis

Pada [pengujian 18 Desember 2026](https://github.com/Aldy0125/enterprise-network-automation-monitoring/actions/runs/50265671136), tujuh tes Python awal lulus. Ansible Core 2.20.12 berjalan di Linux dengan salinan proyek tanpa folder output awal.

| Skenario | Hasil |
|---|---|
| Hanya switch | Folder output dan konfigurasi switch dibuat |
| Semua perangkat | Hasil dua router dan satu switch identik dengan file yang disimpan di Git |
| Semua perangkat dijalankan ulang | Ketiga host mencatat `changed=0` dan `failed=0` |

Alur kerja [GitHub Actions](.github/workflows/check-configs.yml) mengompilasi script, menjalankan uji unit lokal, memvalidasi topologi dan konfigurasi pemantauan, serta memeriksa syntax dan idempotensi render Ansible. CI tidak menjalankan Containerlab atau membuktikan konektivitas jaringan.

## Lab virtual Containerlab

Keputusan platform menggunakan Containerlab 0.80+ dan image FRRouting `quay.io/frrouting/frr:containerlab-10.7.1`. Node switch adalah Alpine container dengan Linux bridge pada network namespace sendiri; tidak memerlukan bridge yang dibuat di host.

Alamat awal lab:

| Perangkat | Management | Data plane | Loopback |
|---|---|---|---|
| router-core-01 | 172.31.240.11/24 | 10.254.0.1/29 | 10.255.0.1/32 |
| router-core-02 | 172.31.240.12/24 | 10.254.0.2/29 | 10.255.0.2/32 |

Segmen data menggunakan OSPF Area 0 pada konfigurasi awal. Ini adalah rancangan konfigurasi, bukan hasil pengujian langsung.

## Simulasi sensor IoT

Periksa dampak satu paket hilang dan dua duplikat dari sensor lab-east dengan contoh bawaan.

    python -m scripts.telemetry inspect netauto/iot/example.jsonl --expected 8 --format csv

[Panduan telemetri](netauto/iot/README.md) menjelaskan simulasi tiga sensor, pemeriksaan ACL, dan ekspor data untuk Enviro AI Dashboard. Broker MQTT aktif masih dalam rencana.


## Latihan routing lima router

Bandingkan jalur terpendek berdasarkan biaya dan hop, kemudian periksa dampak putusnya satu link.

    python -m scripts.resilience compare
    python -m scripts.resilience changes --cut R4 R5

[Panduan ring lima router](netauto/docs/ring.md) menjelaskan jalur cadangan, tabel forwarding, dan simulasi pertukaran jarak tanpa perangkat.


## Trafik antarmuka

    python -m scripts.interfaces

[Analisis penghitung](netauto/monitoring/interfaces.md) menghitung laju RX/TX, cakupan pengukuran, dan periode utilisasi tinggi dari CSV atau salinan Linux tersimpan. Pengambilan data SNMP langsung masih dalam rencana.


## Pemantauan kondisi jaringan

Buat laporan HTML dari simulasi gangguan dan pemulihan dua arah tanpa koneksi ke router.

    python -m scripts.network_health --demo --format html --output health-demo.html

Buka health-demo.html untuk meninjau kehilangan paket, tren RTT, dan perubahan status. [Panduan monitor](netauto/monitoring/network-health.md) menjelaskan opsi pengukuran langsung, replay JSON, ekspor CSV dan metrik Prometheus. Hasil demo bersifat sintetis. Pengujian langsung masih menunggu lab aktif.

## Simulasi VLAN dan ACL

Jalankan dua contoh berikut tanpa menyalakan lab. Perintah pertama menampilkan matriks akses. Perintah kedua memeriksa apakah sensor IoT dapat memulai koneksi ke broker pada VLAN SERVERS.

    python scripts/segmentation.py --show markdown
    python scripts/segmentation.py --trace 10.10.40.7 10.10.20.9 tcp 8883

[Panduan segmentasi](netauto/policy/README.md) mencakup rencana port, kapasitas subnet, dan peninjauan ACL. Hasilnya berupa simulasi offline.

## Teknologi

- **Jaringan:** Containerlab, FRRouting, Linux bridge; OSPF Area 0 dalam konfigurasi awal, simulasi VLAN dan ACL secara offline.
- **Otomasi:** Ansible, Jinja2, Python.
- **Pemantauan:** Prometheus, Blackbox Exporter, Grafana (ICMP tahap awal).
- **IoT (rencana):** MQTT (Mosquitto), sensor simulasi Python.
- **Kualitas:** PyYAML/Jinja2, unittest, Ansible syntax/render/idempotence, GitHub Actions.

## Tahap pengembangan

- [x] Fondasi repositori, dokumen, dan keputusan platform lab
- [x] Inventori dan render konfigurasi lokal
- [x] Definisi topologi Containerlab dan konfigurasi awal FRR
- [x] Pencadangan privat dan pemeriksaan penyimpangan konfigurasi (lulus uji unit)
- [x] Skrip pemeriksaan awal dan verifikasi lab (lulus uji unit)
- [x] Konfigurasi pemantauan ICMP dan penyediaan dasbor Prometheus/Grafana (lulus pemeriksaan statis)
- [ ] Penerapan lab serta verifikasi OSPF dan konektivitas aktual
- [ ] Menjalankan pemantauan dan memeriksa sasaran Prometheus serta dasbor Grafana
- [ ] SNMP/penghitung antarmuka, Alertmanager, dan notifikasi
- [ ] VLAN, trunk, routing antar-VLAN, dan routing keluar
- [ ] Segmen IoT dan ACL
- [ ] Dokumentasi akhir, demo, dan hasil ukur

Rincian ada di [netauto/docs/02-roadmap.md](netauto/docs/02-roadmap.md).

## Katalog topologi kecil

Jalankan `python -m scripts.atlas --size 5 --resilient` dari folder utama untuk mencari rancangan lima router yang tetap terhubung saat satu sambungan putus. Tanpa kedua opsi itu, program menampilkan 142 bentuk jaringan terhubung dengan dua sampai enam router. Dua bentuk yang hanya berbeda nama router dihitung sekali.

Perintah `python -m scripts.atlas --plan G3-7` menampilkan topologi segitiga dalam format JSON yang dapat dibaca simulator.

Setiap baris CSV menyimpan pengenal, jumlah router, dan pasangan titik yang terhubung. Misalnya, `12` menghubungkan R1 dan R2. Pengenal memuat jumlah router dan kode heksadesimal untuk sambungan yang ada. Urutan bit dimulai dari bit terendah untuk pasangan 12, 13, dan seterusnya.

Semua sambungan berbobot satu. Diameter adalah jumlah lompatan terbesar di antara rute terpendek semua pasangan. Dampak terburuk dihitung dari banyaknya pasangan yang kehilangan koneksi ketika satu sambungan putus. Setiap pasangan dihitung sekali. Simulasi menganggap gangguan tiap sambungan berdiri sendiri dan belum memperhitungkan sumber listrik bersama, kapasitas, atau waktu penyesuaian rute.

## Memilih satu sambungan tambahan

Jalankan `python -m scripts.upgrades --plan G6-1f` untuk melihat contoh topologi bintang dengan enam router. Ketika router pusat mati, kelima router lainnya terisolasi. Sepuluh pasangan kehilangan koneksi. Sambungan R2–R3 mempertahankan satu pasangan sehingga jumlah yang terputus turun menjadi sembilan. Router yang mati dikeluarkan dari perhitungan.

Tanpa opsi `--plan`, program menghasilkan kembali data `netauto/lab/upgrades.csv` untuk 112 topologi enam router. Perhitungan terpisah dengan menggabungkan kelompok router yang saling terhubung menghasilkan nilai acuan. Tes membandingkannya dengan simulasi rute.

Program mengutamakan sambungan dengan dampak terburuk terkecil, lalu jumlah kehilangan terkecil di seluruh percobaan. Jika hasilnya sama, program mengutamakan rancangan tanpa perubahan, lalu memilih berdasarkan urutan nama sambungan. Pada 56 topologi, penambahan satu jalur memperbaiki sedikitnya satu ukuran. Semua kegagalan diberi bobot sama. Biaya pemasangan dan kondisi lokasi belum dimodelkan.

## Lisensi

MIT. Lihat [netauto/LICENSE](netauto/LICENSE).
