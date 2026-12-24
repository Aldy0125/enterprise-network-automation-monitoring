# Pemantauan jaringan dengan Prometheus dan Grafana

Pemantauan awal menggunakan Prometheus, Prometheus Blackbox Exporter, dan Grafana untuk memantau keterjangkauan antarmuka pengelolaan dua router FRR melalui ICMP.

**Status:** berkas Compose, konfigurasi pengambilan metrik, modul ICMP, aturan peringatan, sumber data, dasbor, dan pemeriksaan statis sudah tersedia. Layanan belum dijalankan sehingga hasil pengukuran langsung belum tersedia.

## Cakupan saat ini

- Keterjangkauan melalui ICMP untuk `router-core-01` (`172.31.240.11`) dan `router-core-02` (`172.31.240.12`).
- Durasi pemeriksaan ICMP.
- Status pengambilan metrik oleh Prometheus.
- Aturan `RouterManagementUnreachable` ketika pemeriksaan gagal terus-menerus selama satu menit.

Ini adalah pemeriksaan keterjangkauan dasar. Belum ada SNMP/penghitung antarmuka, throughput, CPU dan memori perangkat, Alertmanager, atau notifikasi eksternal. Aturan Prometheus hanya dievaluasi. Notifikasi belum dikirim ke kanal mana pun.

## Berkas

- `docker-compose.yml`: Prometheus, Blackbox Exporter, Grafana.
- `prometheus/prometheus.yml`: pengaturan pengambilan metrik dan sasaran dari inventori lab.
- `prometheus/alerts/network.yml`: aturan peringatan ketersediaan.
- `blackbox/config.yml`: modul ICMP IPv4.
- `grafana/provisioning/`: penyiapan sumber data dan dasbor.
- `grafana/dashboards/network-availability.json`: dasbor keterjangkauan, waktu respons, dan status pengambilan metrik.
- `.env.example`: contoh variabel admin Grafana tanpa kredensial nyata.

## Prasyarat

1. Lab Containerlab sudah berjalan dan jaringan Docker `enam-mgmt` tersedia.
2. Alamat pengelolaan router `172.31.240.11` dan `172.31.240.12` dapat dijangkau dari jaringan pengelolaan.
3. Docker Compose v2 tersedia.
4. Komputer hanya membuka akses dasbor dan Prometheus ke loopback lokal.

Periksa jaringan Docker.

```sh
docker network inspect enam-mgmt
```

## Jalankan

Dari direktori ini:

```sh
cp .env.example .env
```

Ubah `.env` dan ganti `GRAFANA_ADMIN_PASSWORD` dengan kata sandi unik yang kuat. Jangan mengunggah berkas `.env` atau membagikan kata sandi.

Validasi konfigurasi sebelum membuat kontainer:

```sh
docker compose config --quiet
```

Jalankan layanan pemantauan.

```sh
docker compose up -d
docker compose ps
```

Akses lokal:
- Grafana: http://127.0.0.1:3000
- Prometheus: http://127.0.0.1:9090
- Sasaran Prometheus: http://127.0.0.1:9090/targets

Dasbor `Enterprise Network Availability` disediakan otomatis pada folder `Network`. Kueri utama:
- `probe_success{job="blackbox-icmp"}`
- `probe_duration_seconds{job="blackbox-icmp"}`
- `up{job="blackbox-icmp"}`

Jika target `DOWN`, periksa apakah Containerlab masih berjalan, apakah router memiliki IP pengelolaan yang sesuai, dan apakah exporter dapat mengirim ICMP.

## Menghentikan layanan

```sh
docker compose down
```

Perintah ini menghentikan kontainer tetapi mempertahankan volume penyimpanan Prometheus dan Grafana. Jangan gunakan `docker compose down -v` kecuali memang ingin menghapus seluruh riwayat metrik dan data Grafana.

## Keamanan

- Port 3000 dan 9090 hanya menerima koneksi melalui `127.0.0.1`.
- Semua layanan memakai versi citra yang ditetapkan secara eksplisit, sistem berkas akar hanya-baca, `no-new-privileges`, dan `cap_drop: ALL`.
- Hanya Blackbox Exporter yang menambahkan `NET_RAW` untuk ICMP.
- Soket Docker tidak dipasang.
- Layanan pemantauan bergabung ke jaringan eksternal `enam-mgmt`. Tidak ada jaringan pengelolaan baru yang dibuat.
- Kata sandi Grafana dibaca dari berkas `.env` lokal yang dikecualikan Git.
- Jangan mengubah target IP tanpa menyelaraskannya dengan inventori dan validator.

## Pemeriksaan lokal

Jalankan dari folder utama repositori.

```sh
python scripts/validate_monitoring.py
python -m unittest discover -s tests -v
```

Validasi ini membaca YAML/JSON dan memeriksa konsistensi konfigurasi. Ia tidak menjalankan Compose atau menguji keterjangkauan aktual.

## Jalur data dan jalur pengelolaan

Blackbox Exporter memeriksa IP pengelolaan dari layanan pemantauan. [Network Health Monitor](network-health.md) mengukur jalur antar-loopback dari kedua router FRR. Jika hanya jalur loopback gagal, periksa hubungan tetangga dan rute OSPF pada lab sebelum menyimpulkan router mati.

    python -m scripts.network_health --demo --format prometheus

Perintah ini menghasilkan teks metrik sekali jalan. Tidak ada endpoint HTTP baru. Gunakan label source="lab" untuk memisahkan seri aktual dari demo. Metrik loss_ratio memakai rentang 0–1. Rata-rata dan persentil ke-95 memakai detik. Seri waktu tempuh tidak diterbitkan ketika seluruh pengukuran tidak memiliki data RTT.
