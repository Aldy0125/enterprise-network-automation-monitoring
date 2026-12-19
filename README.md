# Enterprise Network Automation & Monitoring Platform

Platform jaringan enterprise **virtual** yang dikonfigurasi secara otomatis dan dipantau secara bertahap, termasuk segmen IoT yang terisolasi. Proyek ini dibangun sebagai portofolio jaringan komputer dengan fokus pada Infrastructure as Code, otomasi konfigurasi, dan bukti pengujian yang dapat direproduksi.

> **Status per 19 Desember 2026.** Inventori YAML, template Jinja2, dan playbook Ansible lokal sudah menghasilkan contoh konfigurasi. Platform lab telah dipilih: Containerlab + FRRouting 10.7.1. Definisi lab dua router dan Linux bridge privat, template FRR, validator topologi, dan pemeriksaan CI sudah ditambahkan. **Lab belum di-deploy**; konektivitas, OSPF adjacency, VLAN, monitoring, dan IoT belum diklaim berhasil.

## Tujuan

1. Membangun topologi enterprise kecil dengan VLAN, routing antar-VLAN, dan segmentasi.
2. Mengganti konfigurasi manual dengan **otomasi berbasis kode**: satu sumber kebenaran (YAML), template konfigurasi, dan deployment yang dapat diulang.
3. Memantau kesehatan jaringan (interface, trafik, ketersediaan) dengan dashboard dan alert.
4. Menambahkan **segmen IoT** (broker MQTT dan sensor simulasi) yang terisolasi dengan kebijakan akses yang jelas.
5. Mendokumentasikan semuanya sehingga orang lain dapat mereproduksi lab ini.

## Batasan

- Lab berjalan pada lingkungan virtual di satu laptop; tidak ada perangkat fisik.
- Ini bukan sistem produksi. Skala dan kinerja yang dilaporkan hanya berlaku untuk lab ini.
- Containerlab menggunakan Docker pada Linux/WSL2. Deployment runtime harus diuji pada laptop sebelum status lab dapat dinyatakan aktif.
- Lab awal memakai dua router FRR dan Linux bridge privat. Bridge tersebut bukan switch Cisco dan belum menyediakan VLAN/SVI.
- Tidak ada deployment, perubahan DNS/hosting, atau konfigurasi perangkat aktif yang dilakukan melalui perubahan repository ini.

## Dokumen

| Dokumen | Isi |
|---|---|
| [Ringkasan proyek](netauto/docs/00-ringkasan-proyek.md) | Masalah, ruang lingkup, dan ukuran keberhasilan |
| [Arsitektur dan IP plan](netauto/docs/01-arsitektur-dan-ip-plan.md) | Lab bootstrap, VLAN target, dan rencana alamat IP |
| [Roadmap](netauto/docs/02-roadmap.md) | Fase kerja dan daftar periksa |
| [Panduan lab Containerlab](netauto/lab/README.md) | Persiapan, verifikasi, deployment manual, dan teardown |
| [ADR-0001](netauto/docs/decisions/ADR-0001-platform-lab.md) | Keputusan platform lab |

## Uji tanpa perangkat

Jalankan dari direktori utama proyek dengan Python 3.10 atau lebih baru. Gunakan lingkungan virtual jika perlu.

```sh
python -m pip install -r requirements-test.txt
python -m unittest discover -s tests -v
python scripts/validate_topology.py
```

Tes memeriksa inventori, konflik alamat IP/VLAN, hasil render Jinja2, struktur topologi Containerlab, isolasi bridge, alamat manajemen, OSPF router ID, dan konfigurasi FRR. Pengujian ini bersifat statis; tidak membuat container dan tidak menghubungi perangkat.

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

## Hasil uji otomatis historis

Pada [pengujian 18 Desember 2026](https://github.com/Aldy0125/enterprise-network-automation-monitoring/actions/runs/50265671136), tujuh tes Python awal lulus. Ansible Core 2.20.12 berjalan di Linux dengan salinan proyek tanpa folder output awal.

| Skenario | Hasil |
|---|---|
| Hanya switch | Folder output dan konfigurasi switch dibuat |
| Semua perangkat | Hasil dua router dan satu switch identik dengan file yang disimpan di Git |
| Semua perangkat dijalankan ulang | Ketiga host mencatat `changed=0` dan `failed=0` |

Workflow [GitHub Actions](.github/workflows/check-configs.yml) juga memeriksa topology validator dan render FRR pada pull request. Pemeriksaan CI tidak menjalankan Containerlab, tidak menguji OSPF adjacency, dan tidak menyentuh jaringan host.

## Lab virtual Containerlab

Keputusan platform menggunakan Containerlab 0.80+ dan image FRRouting `quay.io/frrouting/frr:containerlab-10.7.1`. Node switch adalah Alpine container dengan Linux bridge pada network namespace sendiri; tidak memerlukan bridge yang dibuat di host.

Panduan lengkap, persyaratan, dan perintah runtime ada di [netauto/lab/README.md](netauto/lab/README.md). Perintah deployment pada panduan belum dijalankan dalam perubahan ini.

Alamat awal lab:

| Perangkat | Management | Data plane | Loopback |
|---|---|---|---|
| router-core-01 | 172.31.240.11/24 | 10.254.0.1/29 | 10.255.0.1/32 |
| router-core-02 | 172.31.240.12/24 | 10.254.0.2/29 | 10.255.0.2/32 |

Segmen data menggunakan OSPF Area 0 pada konfigurasi startup. Ini adalah rancangan konfigurasi, bukan hasil pengujian runtime.

## Teknologi

- **Jaringan:** Containerlab, FRRouting, Linux bridge; VLAN, OSPF, dan ACL sebagai tahap lanjutan.
- **Otomasi:** Ansible, Jinja2, Python.
- **Pemantauan (rencana):** SNMP, Prometheus, Grafana.
- **IoT (rencana):** MQTT (Mosquitto), sensor simulasi Python.
- **Kualitas:** PyYAML/Jinja2 tests, Ansible syntax/render/idempotence, GitHub Actions.

## Roadmap singkat

- [x] Fondasi repository, dokumen, dan keputusan platform lab
- [x] Inventori dan render konfigurasi lokal
- [x] Definisi topologi Containerlab dan startup config FRR
- [ ] Deployment lab serta verifikasi OSPF dan konektivitas
- [ ] VLAN, trunk, routing antar-VLAN, dan routing keluar
- [ ] Backup otomatis dan monitoring
- [ ] Segmen IoT dan ACL
- [ ] Dokumentasi akhir, demo, dan hasil ukur

Rincian ada di [netauto/docs/02-roadmap.md](netauto/docs/02-roadmap.md).

## Lisensi

MIT. Lihat [netauto/LICENSE](netauto/LICENSE).
