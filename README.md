# Enterprise Network Automation & Monitoring Platform

Platform jaringan enterprise **virtual** yang dikonfigurasi secara otomatis dan dipantau secara bertahap, termasuk segmen IoT yang terisolasi. Proyek ini dibangun sebagai portofolio jaringan komputer dengan fokus pada Infrastructure as Code, otomasi konfigurasi, dan bukti pengujian yang dapat direproduksi.

> **Status lab.** Inventori YAML, template Jinja2, playbook render lokal, definisi lab Containerlab dua router FRR, validator topologi, tooling backup/drift, runtime preflight, OSPF verification, dan konfigurasi monitoring Prometheus/Grafana sudah tersedia. **Lab dan monitoring stack belum di-deploy**; tidak ada hasil runtime OSPF, ping, ICMP monitoring, VLAN, atau IoT yang diklaim berhasil.

## Tujuan

1. Membangun topologi enterprise kecil dengan VLAN, routing antar-VLAN, dan segmentasi.
2. Mengganti konfigurasi manual dengan **otomasi berbasis kode**: satu sumber kebenaran (YAML), template konfigurasi, dan deployment yang dapat diulang.
3. Memantau kesehatan jaringan (availability, latency, interface, trafik) dengan dashboard dan alert.
4. Menambahkan **segmen IoT** (broker MQTT dan sensor simulasi) yang terisolasi dengan kebijakan akses yang jelas.
5. Mendokumentasikan semuanya sehingga orang lain dapat mereproduksi lab ini.

## Batasan

- Lab berjalan pada lingkungan virtual di satu laptop; tidak ada perangkat fisik.
- Ini bukan sistem produksi. Skala dan kinerja yang dilaporkan hanya berlaku untuk lab ini.
- Containerlab menggunakan Docker pada Linux/WSL2. Deployment runtime harus diuji pada laptop sebelum status lab dapat dinyatakan aktif.
- Lab awal memakai dua router FRR dan Linux bridge privat. Bridge tersebut bukan switch Cisco dan belum menyediakan VLAN/SVI.
- Monitoring tahap awal hanya menguji ICMP reachability dan latency management IP. SNMP/interface counters belum tersedia.
- Tidak ada deployment, perubahan DNS/hosting, atau konfigurasi perangkat aktif yang dilakukan oleh GitHub Actions atau script preflight.
- Backup dan verifikasi runtime hanya berjalan setelah lab aktif; unit test menggunakan mock dan tidak menggantikan pengujian jaringan sebenarnya.

## Dokumen

| Dokumen | Isi |
|---|---|
| [Ringkasan proyek](netauto/docs/00-ringkasan-proyek.md) | Masalah, ruang lingkup, dan ukuran keberhasilan |
| [Arsitektur dan IP plan](netauto/docs/01-arsitektur-dan-ip-plan.md) | Lab bootstrap, VLAN target, dan rencana alamat IP |
| [Roadmap](netauto/docs/02-roadmap.md) | Fase kerja dan daftar periksa |
| [Panduan lab Containerlab](netauto/lab/README.md) | Persiapan, deployment manual, verifikasi, dan teardown |
| [Runtime preflight dan verifikasi](netauto/lab/runtime-verification.md) | Pemeriksaan Docker, Containerlab, OSPF, route, dan ping |
| [Backup dan drift detection](netauto/automation/backup-and-drift.md) | Backup privat, manifest SHA-256, dan perbandingan konfigurasi |
| [Monitoring stack](netauto/monitoring/README.md) | Prometheus, Blackbox Exporter, Grafana, dashboard, dan alert rule |
| [ADR-0001](netauto/docs/decisions/ADR-0001-platform-lab.md) | Keputusan platform lab |

## Uji offline tanpa perangkat

Jalankan dari direktori utama proyek dengan Python 3.10 atau lebih baru. Gunakan lingkungan virtual jika perlu.

```sh
python -m pip install -r requirements-test.txt
python -m compileall -q scripts tests
python -m unittest discover -s tests -v
python scripts/validate_topology.py
python scripts/validate_monitoring.py
```

Tes memeriksa inventori, konflik alamat IP/VLAN, hasil render Jinja2, struktur topologi Containerlab, isolasi bridge, backup atomik, izin file, normalisasi drift, preflight read-only, logika verifikasi OSPF/ping, serta konsistensi Prometheus/Grafana. Test runtime memakai mock subprocess; tidak membuat container dan tidak menghubungi perangkat.

## Dua alur inventori

| Inventori | Tujuan | Eksekusi |
|---|---|---|
| `inventory/hosts.yml` | Contoh render konfigurasi IOS-style untuk dua router dan satu switch | Lokal, tanpa koneksi perangkat |
| `inventory/lab_hosts.yml` | Render startup config FRR untuk dua router Containerlab | Lokal, tanpa koneksi SSH |

Contoh konfigurasi IOS-style tetap disimpan untuk demonstrasi template umum. Lab virtual yang baru menggunakan FRR dan Linux bridge. Keduanya merupakan alur terpisah dan tidak boleh dianggap sebagai konfigurasi yang sudah diterapkan ke perangkat.

### Render konfigurasi FRR

```sh
ansible-playbook -i inventory/lab_hosts.yml playbooks/render_frr_configs.yml --syntax-check
ansible-playbook -i inventory/lab_hosts.yml playbooks/render_frr_configs.yml
git diff -- netauto/lab/configs/
```

Playbook menggunakan `connection: local`. File hasil render berada di [netauto/lab/configs](netauto/lab/configs/), dan menjadi startup config untuk topologi Containerlab.

## Preflight dan verifikasi runtime

Sebelum deployment manual, jalankan:

```sh
python scripts/preflight_lab.py
```

Perintah tersebut memeriksa executable Docker/Containerlab, status daemon, dan image lokal. Image yang hilang dilaporkan sebagai warning; tidak ada pull/build/deploy otomatis.

Setelah operator meninjau prasyarat dan melakukan deployment manual, verifikasi enam kondisi OSPF adjacency, OSPF route, dan ping loopback:

```sh
python scripts/verify_frr_lab.py
```

Hasil yang diharapkan adalah `6/6 checks passed`. Sampai lab dijalankan, status runtime tetap **belum diverifikasi**. Lihat [runtime runbook](netauto/lab/runtime-verification.md).

## Backup dan configuration drift

Setelah lab aktif, ambil snapshot konfigurasi:

```sh
python scripts/backup_frr_configs.py
python scripts/verify_backup_manifest.py --backup-dir netauto/automation/backups/<TIMESTAMP>
```

Backup disimpan lokal di `netauto/automation/backups/`, dengan manifest SHA-256, izin direktori `0700`, dan izin file `0600` pada sistem POSIX. Verifikasi snapshot dengan `scripts/verify_backup_manifest.py`. Folder ini dikecualikan dari Git; konfigurasi mentah jangan di-commit.

Bandingkan snapshot dengan baseline hasil render:

```sh
python scripts/check_config_drift.py \
  --expected netauto/lab/configs/router-core-01/frr.conf \
  --actual netauto/automation/backups/<TIMESTAMP>/router-core-01.conf
```

Drift adalah sinyal untuk review, bukan perintah remediation. Tidak ada restore atau perubahan konfigurasi otomatis. Baca [panduan backup dan drift](netauto/automation/backup-and-drift.md).

## Monitoring Prometheus dan Grafana

Monitoring tahap awal menggunakan Prometheus, Blackbox Exporter, dan Grafana untuk ICMP availability serta latency kedua router. Dashboard dan alert rule diprovisikan dari file Git. Container monitoring bergabung ke external Docker network `enam-mgmt`; dashboard dan Prometheus hanya bind ke `127.0.0.1`.

Stack belum dijalankan. Deployment hanya setelah lab aktif, file `.env` lokal dibuat dengan password Grafana yang kuat, dan `docker compose config --quiet` lulus.

```sh
python scripts/validate_monitoring.py
cd netauto/monitoring
cp .env.example .env
# Ganti password contoh sebelum menjalankan stack.
docker compose config --quiet
docker compose up -d
```

Lihat [monitoring runbook](netauto/monitoring/README.md). Saat ini belum ada SNMP, interface counters, Alertmanager, atau notifikasi eksternal.

## Hasil uji otomatis historis

Pada [pengujian 18 Desember 2026](https://github.com/Aldy0125/enterprise-network-automation-monitoring/actions/runs/50265671136), tujuh tes Python awal lulus. Ansible Core 2.20.12 berjalan di Linux dengan salinan proyek tanpa folder output awal.

| Skenario | Hasil |
|---|---|
| Hanya switch | Folder output dan konfigurasi switch dibuat |
| Semua perangkat | Hasil dua router dan satu switch identik dengan file yang disimpan di Git |
| Semua perangkat dijalankan ulang | Ketiga host mencatat `changed=0` dan `failed=0` |

Workflow [GitHub Actions](.github/workflows/check-configs.yml) mengompilasi script, menjalankan unit test offline, memvalidasi topologi dan konfigurasi monitoring, serta memeriksa syntax dan idempotensi render Ansible. CI tidak menjalankan Containerlab atau membuktikan konektivitas jaringan.

## Lab virtual Containerlab

Keputusan platform menggunakan Containerlab 0.80+ dan image FRRouting `quay.io/frrouting/frr:containerlab-10.7.1`. Node switch adalah Alpine container dengan Linux bridge pada network namespace sendiri; tidak memerlukan bridge yang dibuat di host.

Alamat awal lab:

| Perangkat | Management | Data plane | Loopback |
|---|---|---|---|
| router-core-01 | 172.31.240.11/24 | 10.254.0.1/29 | 10.255.0.1/32 |
| router-core-02 | 172.31.240.12/24 | 10.254.0.2/29 | 10.255.0.2/32 |

Segmen data menggunakan OSPF Area 0 pada konfigurasi startup. Ini adalah rancangan konfigurasi, bukan hasil pengujian runtime.

## Simulasi sensor IoT

Periksa dampak satu paket hilang dan dua duplikat dari sensor lab-east dengan contoh bawaan.

    python -m scripts.telemetry inspect netauto/iot/example.jsonl --expected 8 --format csv

[Panduan telemetri](netauto/iot/README.md) menjelaskan simulasi tiga sensor, pemeriksaan ACL, dan ekspor data untuk Enviro AI Dashboard. Broker MQTT aktif masih dalam rencana.


## Latihan routing lima router

Bandingkan jalur terpendek berdasarkan biaya dan hop, kemudian periksa dampak putusnya satu link.

    python -m scripts.resilience compare
    python -m scripts.resilience changes --cut R4 R5

[Panduan ring lima router](netauto/docs/ring.md) menjelaskan jalur cadangan, tabel forwarding, dan simulasi pertukaran jarak tanpa perangkat.


## Trafik interface

    python -m scripts.interfaces

[Analisis penghitung](netauto/monitoring/interfaces.md) menghitung laju RX/TX, cakupan pengukuran, dan periode utilisasi tinggi dari CSV atau snapshot Linux tersimpan. Pengambilan data SNMP langsung masih dalam rencana.


## Network Health Monitor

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

## Roadmap singkat

- [x] Fondasi repository, dokumen, dan keputusan platform lab
- [x] Inventori dan render konfigurasi lokal
- [x] Definisi topologi Containerlab dan startup config FRR
- [x] Tooling backup privat dan pemeriksaan drift (unit-tested)
- [x] Script preflight dan runtime verification (unit-tested)
- [x] Konfigurasi monitoring ICMP Prometheus/Grafana dan dashboard provisioning (static-tested)
- [ ] Deployment lab serta verifikasi OSPF dan konektivitas aktual
- [ ] Deploy monitoring dan verifikasi Prometheus targets serta Grafana dashboard
- [ ] SNMP/interface counters, Alertmanager, dan notifikasi
- [ ] VLAN, trunk, routing antar-VLAN, dan routing keluar
- [ ] Segmen IoT dan ACL
- [ ] Dokumentasi akhir, demo, dan hasil ukur

Rincian ada di [netauto/docs/02-roadmap.md](netauto/docs/02-roadmap.md).

## Lisensi

MIT. Lihat [netauto/LICENSE](netauto/LICENSE).

### Small topology atlas

Run `python -m scripts.atlas --size 5 --resilient` from the repository root
to list five-router designs that survive any one link failure. Omit both
filters for all 142 connected simple graphs on two through six routers,
one per isomorphism class. Use `python -m scripts.atlas --plan G3-7`
to print a triangle in the JSON format accepted by the resilience lab.

Each CSV row stores an ID, router count and space-separated endpoint pairs.
For example, 12 connects R1 and R2. IDs encode the order and hexadecimal
adjacency mask with edges 12, 13, ... in lexicographic order from the low bit.
All links have unit cost. Diameter counts hops and worst loss counts unordered
router pairs disconnected by one failed link. These offline results assume
independent links and say nothing about shared power, capacity or convergence time.

### Choosing one additional link

Run `python -m scripts.upgrades --plan G6-1f` to study the six-router star.
Its central router failure isolates all five leaves, losing ten pairs.
Adding R2-R3 keeps one pair connected, reducing that loss to nine.
The failed router's own destinations are excluded in every trial.

Omit the flag to regenerate `netauto/lab/upgrades.csv` for all 112
six-router designs. An independent component-merging calculation supplied
the reference counts. The routing simulator checks them in the test suite.
For each plan the tool minimizes worst loss, then the sum across failures,
then favors no change and finally alphabetical link order. In 56 plans a
new link improves at least one of the first two measures. Equal failure
weights are a planning assumption. No installation costs or site constraints
are modeled.
