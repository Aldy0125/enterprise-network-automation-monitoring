# Laboratorium virtual dengan Containerlab

Lab awal ini berisi dua router FRRouting dan satu segmen Layer 2 virtual. Segmen switch dibuat sebagai Linux bridge di dalam ruang jaringan kontainer khusus, bukan sebagai bridge pada host WSL/Windows.

**Status:** definisi topologi, citra switch, dan konfigurasi awal sudah disimpan di Git. Lab belum dijalankan. Hubungan tetangga OSPF, ping, rute, dan penggunaan sumber daya belum diverifikasi pada laptop.

## Komponen

| Komponen | Implementasi | Alamat / fungsi |
|---|---|---|
| router-core-01 | FRRouting 10.7.1, Containerlab `frr` | Pengelolaan `172.31.240.11`, data `10.254.0.1/29`, loopback `10.255.0.1/32` |
| router-core-02 | FRRouting 10.7.1, Containerlab `frr` | Pengelolaan `172.31.240.12`, data `10.254.0.2/29`, loopback `10.255.0.2/32` |
| switch-access-01 | Alpine 3.22 + iproute2 | Linux bridge `br0` di ruang jaringan privat |
| br0 | Containerlab `bridge` | Menghubungkan kedua router pada satu segmen Layer 2 |

OSPF Area 0 dikonfigurasi pada kedua router. Ini adalah konfigurasi yang diharapkan, bukan bukti bahwa hubungan tetangga sudah terbentuk. Lab awal ini belum mengimplementasikan VLAN, trunk, perutean antar-VLAN, atau koneksi Internet.

## Persyaratan

- Ubuntu 24.04/WSL2 dengan Docker Engine atau integrasi Docker Desktop WSL yang aktif.
- Containerlab 0.80 atau lebih baru.
- Python 3.10 atau lebih baru.
- Ansible Core 2.18 sampai 2.20.
- Citra FRR `quay.io/frrouting/frr:containerlab-10.7.1`.
- Docker dapat mengakses registry Quay dan Alpine saat citra belum tersedia secara lokal.

Tidak ada citra vendor Cisco yang disimpan atau diperlukan untuk lab FRR ini.

## Pemeriksaan sebelum menjalankan lab

Jalankan dari folder utama repositori.

```sh
python -m pip install -r requirements-test.txt
python -m unittest discover -s tests -v
python scripts/validate_topology.py
python scripts/preflight_lab.py
ansible-playbook -i inventory/lab_hosts.yml playbooks/render_frr_configs.yml --syntax-check
ansible-playbook -i inventory/lab_hosts.yml playbooks/render_frr_configs.yml
./netauto/lab/build-switch.sh
```

Pemeriksaan awal hanya membaca versi program, status layanan Docker, dan keberadaan citra lokal. Playbook menggunakan `connection: local`. Tidak ada koneksi SSH ke router. Skrip pembuatan citra tidak menjalankan Containerlab.

## Menjalankan lab secara manual

Setelah memeriksa Docker/WSL, target lab, kapasitas laptop, dan persetujuan operator, jalankan perintah berikut.

```sh
containerlab deploy -t netauto/lab/enterprise.clab.yml
containerlab inspect -t netauto/lab/enterprise.clab.yml
```

CI dan skrip pemeriksaan awal tidak menjalankan perintah ini.

## Pemeriksaan setelah lab aktif

Periksa enam kondisi berikut tanpa mengubah konfigurasi.

```sh
python scripts/verify_frr_lab.py
```

Dari setiap router, skrip memeriksa status tetangga OSPF Full, rute menuju alamat loopback router lain, serta respons ping dari router tersebut. Hasil yang diharapkan adalah `6/6 checks passed`. Uji unit memakai respons simulasi dan tetap perlu dilengkapi pengujian langsung di WSL2.

Panduan rinci ada di [pemeriksaan awal dan verifikasi](runtime-verification.md).

## Pencadangan dan pemeriksaan perubahan

Setelah lab aktif, buat cadangan konfigurasi yang sedang digunakan.

```sh
python scripts/backup_frr_configs.py
```

Folder cadangan bersifat privat dan dikecualikan dari Git. Bandingkan cadangan dengan acuan menggunakan `scripts/check_config_drift.py`. Lihat [panduan pencadangan dan pemeriksaan perubahan](../automation/backup-and-drift.md).

## Menghentikan lab

Setelah menyimpan bukti yang diperlukan, hentikan hanya topologi ini:

```sh
containerlab destroy -t netauto/lab/enterprise.clab.yml
```

Bridge berada di namespace kontainer switch sehingga akan ikut hilang bersama kontainer. Jangan menghapus kontainer atau network milik proyek lain.

## Berkas utama

- `enterprise.clab.yml`: daftar perangkat, batas sumber daya, jaringan pengelolaan, dan sambungan.
- `switch/Dockerfile` dan `switch/bridge-init.sh`: citra bridge lokal.
- `configs/`: salinan konfigurasi FRR yang dihasilkan oleh Ansible.
- `build-switch.sh`: membuat citra switch saja.
- `validate-lab.sh`: validasi statis dan pemeriksaan sintaks tanpa menjalankan lab.
- `runtime-verification.md`: prosedur pemeriksaan awal, penerapan manual, verifikasi, pencadangan, dan penghentian lab.
