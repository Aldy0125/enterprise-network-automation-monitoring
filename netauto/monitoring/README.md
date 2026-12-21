# Monitoring stack

Monitoring awal menggunakan Prometheus, Prometheus Blackbox Exporter, dan Grafana untuk memantau keterjangkauan management interface dua router FRR melalui ICMP.

**Status:** file Compose, konfigurasi scrape, modul ICMP, alert rule, datasource, dashboard, dan validator statis sudah tersedia. Stack belum dijalankan. Tidak ada hasil probe atau dashboard runtime yang diklaim.

## Cakupan saat ini

- ICMP availability untuk `router-core-01` (`172.31.240.11`) dan `router-core-02` (`172.31.240.12`).
- Durasi probe ICMP.
- Status scrape Prometheus.
- Rule `RouterManagementUnreachable` ketika probe gagal terus-menerus selama satu menit.

Ini adalah pemeriksaan reachability dasar. Belum ada SNMP/interface counters, throughput, CPU/memory perangkat, Alertmanager, atau notifikasi eksternal. Rule Prometheus hanya dievaluasi; notifikasi belum dikirim ke kanal mana pun.

## File

- `docker-compose.yml`: Prometheus, Blackbox Exporter, Grafana.
- `prometheus/prometheus.yml`: scrape config dan target dari inventory lab.
- `prometheus/alerts/network.yml`: alert rule availability.
- `blackbox/config.yml`: ICMP IPv4 module.
- `grafana/provisioning/`: datasource dan dashboard provisioning.
- `grafana/dashboards/network-availability.json`: dashboard reachability, latency, dan scrape status.
- `.env.example`: contoh variabel admin Grafana tanpa kredensial nyata.

## Prasyarat

1. Lab Containerlab sudah di-deploy dan Docker network `enam-mgmt` tersedia.
2. Router management address `172.31.240.11` dan `172.31.240.12` dapat dijangkau dari management network.
3. Docker Compose v2 tersedia.
4. Host hanya mengekspos dashboard dan Prometheus ke loopback lokal.

Verifikasi network:

```sh
docker network inspect enam-mgmt
```

## Jalankan

Dari direktori ini:

```sh
cp .env.example .env
```

Edit `.env` dan ganti `GRAFANA_ADMIN_PASSWORD` dengan password unik yang kuat. Jangan commit file `.env` atau membagikan password.

Validasi konfigurasi sebelum membuat container:

```sh
docker compose config --quiet
```

Jalankan stack:

```sh
docker compose up -d
docker compose ps
```

Akses lokal:
- Grafana: http://127.0.0.1:3000
- Prometheus: http://127.0.0.1:9090
- Prometheus targets: http://127.0.0.1:9090/targets

Dashboard `Enterprise Network Availability` disediakan otomatis pada folder `Network`. Query utama:
- `probe_success{job="blackbox-icmp"}`
- `probe_duration_seconds{job="blackbox-icmp"}`
- `up{job="blackbox-icmp"}`

Jika target `DOWN`, periksa apakah Containerlab masih berjalan, apakah router memiliki IP management yang sesuai, dan apakah exporter dapat mengirim ICMP.

## Hentikan stack

```sh
docker compose down
```

Perintah ini menghentikan container tetapi mempertahankan named volume Prometheus dan Grafana. Jangan gunakan `docker compose down -v` kecuali memang ingin menghapus seluruh riwayat metrik dan data Grafana.

## Keamanan

- Port 3000 dan 9090 hanya bind ke `127.0.0.1`; tidak dipublikasikan ke seluruh interface host.
- Semua service menggunakan image tag eksplisit, read-only root filesystem, `no-new-privileges`, dan `cap_drop: ALL`.
- Hanya Blackbox Exporter yang menambahkan `NET_RAW` untuk ICMP.
- Tidak ada Docker socket mount.
- Monitoring bergabung ke external network `enam-mgmt`; stack tidak membuat network management baru.
- Password Grafana disuplai melalui file `.env` lokal yang dikecualikan Git.
- Jangan mengubah target IP tanpa menyelaraskannya dengan inventory dan validator.

## Validasi offline

Dari root repository:

```sh
python scripts/validate_monitoring.py
python -m unittest discover -s tests -v
```

Validasi ini membaca YAML/JSON dan memeriksa konsistensi konfigurasi. Ia tidak menjalankan Compose atau menguji reachability aktual.

## Data plane dan management plane

Blackbox Exporter memeriksa IP management dari stack monitoring. [Network Health Monitor](network-health.md) mengukur jalur antar-loopback dari kedua router FRR. Jika hanya jalur loopback gagal, periksa adjacency dan route OSPF pada lab sebelum menyimpulkan router mati.

    python -m scripts.network_health --demo --format prometheus

Perintah ini menghasilkan teks metrik sekali jalan. Tidak ada endpoint HTTP baru. Gunakan label source="lab" untuk memisahkan seri aktual dari demo. Metrik loss_ratio memakai rentang 0–1. Mean dan P95 memakai detik. Seri waktu tempuh tidak diterbitkan ketika seluruh pengukuran tidak memiliki data RTT.
