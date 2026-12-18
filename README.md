# Enterprise Network Automation & Monitoring Platform

Platform jaringan enterprise **virtual** yang dikonfigurasi secara otomatis dan dipantau secara terus-menerus, termasuk satu segmen IoT yang terisolasi. Dibangun sendiri sebagai proyek portofolio jaringan komputer.

> **Status per 18 Desember 2026.** Prototipe otomasi lokal untuk dua router dan satu switch. Inventori YAML dan template Jinja2 menghasilkan tiga contoh konfigurasi. Pemilihan platform lab, pengujian konektivitas, deployment, pemantauan dan integrasi IoT masih terbuka.

## Tujuan

1. Membangun topologi enterprise kecil (edge, core, access) dengan VLAN, routing antar-VLAN, dan segmentasi.
2. Mengganti konfigurasi manual dengan **otomasi berbasis kode**: satu sumber kebenaran (YAML), template konfigurasi, dan deployment yang dapat diulang.
3. Memantau kesehatan jaringan (interface, trafik, ketersediaan) dengan dashboard dan alert.
4. Menambahkan **segmen IoT** (broker MQTT dan sensor simulasi) yang terisolasi dengan kebijakan akses yang jelas.
5. Mendokumentasikan semuanya sehingga orang lain dapat mereproduksi lab ini.

## Batasan (dinyatakan sejak awal)

- Seluruh lab berjalan di **lingkungan virtual** pada satu laptop; tidak ada perangkat fisik.
- Ini bukan sistem produksi. Skala dan kinerja yang dilaporkan hanya berlaku untuk lab ini.
- Pilihan platform lab (GNS3, EVE-NG, Containerlab, dan lainnya) belum diputuskan; lihat [ADR-0001](netauto/docs/decisions/ADR-0001-platform-lab.md).

## Dokumen

| Dokumen | Isi |
|---|---|
| [docs/00-ringkasan-proyek.md](netauto/docs/00-ringkasan-proyek.md) | Garis besar proyek untuk mentor: masalah, ruang lingkup, ukuran keberhasilan |
| [docs/01-arsitektur-dan-ip-plan.md](netauto/docs/01-arsitektur-dan-ip-plan.md) | Topologi logis, VLAN, dan rencana alamat IP |
| [docs/02-roadmap.md](netauto/docs/02-roadmap.md) | Fase kerja dan daftar periksa |
| [docs/decisions/](netauto/docs/decisions/) | Catatan keputusan teknis (ADR) |

## Uji tanpa perangkat

Jalankan dari direktori utama proyek dengan Python 3.10 atau lebih baru. Gunakan lingkungan virtual jika perlu.

```sh
python -m pip install -r requirements-test.txt
python -m unittest discover -s tests -v
```

Tes membaca [inventori](inventory/hosts.yml) dan [variabel tiap perangkat](inventory/host_vars/), memeriksa konflik alamat IP dan VLAN manajemen, lalu merender [template](templates/) di memori. Hasilnya harus sesuai dengan ketiga file di [output/](output/). Tes ini tidak menjalankan Ansible dan tidak menghubungi perangkat.

### Hasil uji otomatis

Pada [pengujian 18 Desember 2026](https://github.com/Aldy0125/enterprise-network-automation-monitoring/actions/runs/50265671136), ketujuh tes Python lulus. Ansible Core 2.20.12 berjalan di Linux dengan salinan proyek tanpa folder output awal.

| Skenario | Hasil |
|---|---|
| Hanya switch | Folder output dan konfigurasi switch dibuat |
| Semua perangkat | Hasil dua router dan satu switch identik dengan file yang disimpan di Git |
| Semua perangkat dijalankan ulang | Ketiga host mencatat `changed=0` dan `failed=0` |

[Workflow pemeriksaan](.github/workflows/check-configs.yml) berjalan pada push ke `main` dan pull request. Hasil ini memverifikasi pembuatan file secara lokal. Konektivitas, penerapan konfigurasi ke perangkat, dan status jaringan belum diuji.

## Buat ulang konfigurasi

Gunakan Linux atau WSL dengan Ansible Core terpasang. Dari direktori utama proyek, jalankan perintah berikut.

```sh
ansible-playbook -i inventory/hosts.yml playbooks/generate_config.yml --syntax-check
ansible-playbook -i inventory/hosts.yml playbooks/generate_config.yml
git diff -- output/
```

Playbook menulis file konfigurasi lokal. Untuk memperbarui switch saja, tambahkan `--limit switches` pada perintah kedua. Tinjau perubahan file sebelum menyimpannya di Git. Jika mengubah IP atau nama perangkat, perbarui data YAML terlebih dahulu, buat ulang konfigurasi, lalu jalankan tes kembali.

| Perangkat | Alamat inventori | Alamat di konfigurasi |
|---|---|---|
| router-core-01 | 192.168.1.1 | Gi0/1 192.168.1.254/24, Loopback0 10.255.255.1/32 |
| router-core-02 | 192.168.2.1 | Gi0/1 192.168.2.254/24, Loopback0 10.255.255.2/32 |
| switch-access-01 | 192.168.1.10 | VLAN 10 192.168.1.10/24 |

Alamat inventori router berbeda dari alamat Gi0/1. Prototipe lokal tidak menguji apakah alamat tersebut dapat dijangkau. [Rancangan IP lab](netauto/docs/01-arsitektur-dan-ip-plan.md) menggunakan subnet lain. Selaraskan keduanya sebelum menghubungkan perangkat virtual.

## Teknologi yang direncanakan

Belum final; setiap pilihan dicatat sebagai keputusan di `netauto/docs/decisions/`.

- **Jaringan:** VLAN, routing antar-VLAN, OSPF, ACL
- **Otomasi:** Ansible, template Jinja2, Python (Netmiko/NAPALM jika perlu)
- **Pemantauan:** SNMP, Prometheus, Grafana (alternatif: LibreNMS atau Zabbix)
- **IoT:** MQTT (Mosquitto), sensor simulasi dengan Python
- **Kualitas:** linting dan pengujian render template di CI

## Roadmap singkat

- [ ] Fase 0: repositori, dokumen, keputusan platform lab
- [ ] Fase 1: topologi dan konfigurasi dasar manual yang terdokumentasi
- [ ] Fase 2: sumber kebenaran dan otomasi konfigurasi
- [ ] Fase 3: pemantauan dan alert
- [ ] Fase 4: segmen IoT
- [ ] Fase 5: pengerasan, deteksi penyimpangan konfigurasi, CI
- [ ] Fase 6: dokumentasi akhir dan demo

Rincian ada di [docs/02-roadmap.md](netauto/docs/02-roadmap.md).

## Lisensi

MIT. Lihat [LICENSE](netauto/LICENSE).

