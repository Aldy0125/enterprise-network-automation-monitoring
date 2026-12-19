# Lab virtual Containerlab

Lab awal ini berisi dua router FRRouting dan satu segmen Layer 2 virtual. Segmen switch dibuat sebagai Linux bridge di dalam network namespace container khusus, bukan sebagai bridge pada host WSL/Windows.

**Status:** definisi topologi, image switch, dan konfigurasi startup sudah disimpan di Git. Lab belum di-deploy. OSPF adjacency, ping, routing, dan penggunaan resource belum diverifikasi pada laptop.

## Komponen

| Komponen | Implementasi | Alamat / fungsi |
|---|---|---|
| router-core-01 | FRRouting 10.7.1, Containerlab `frr` kind | Management `172.31.240.11`, data `10.254.0.1/29`, loopback `10.255.0.1/32` |
| router-core-02 | FRRouting 10.7.1, Containerlab `frr` kind | Management `172.31.240.12`, data `10.254.0.2/29`, loopback `10.255.0.2/32` |
| switch-access-01 | Alpine 3.22 + iproute2 | Linux bridge `br0` di network namespace privat |
| br0 | Containerlab `bridge` kind | Menghubungkan kedua router pada satu segmen Layer 2 |

OSPF Area 0 dikonfigurasi pada kedua router. Ini adalah konfigurasi yang diharapkan, bukan bukti bahwa adjacency sudah terbentuk. Lab awal ini belum mengimplementasikan VLAN, trunk, routing antar-VLAN, atau koneksi Internet.

## Persyaratan

- Ubuntu 24.04/WSL2 dengan Docker Engine atau integrasi Docker Desktop WSL yang aktif.
- Containerlab 0.80 atau lebih baru.
- Python 3.10 atau lebih baru.
- Ansible Core 2.18 sampai 2.20.
- Image FRR `quay.io/frrouting/frr:containerlab-10.7.1`.
- Docker dapat mengakses registry Quay dan Alpine saat image belum tersedia secara lokal.

Tidak ada image vendor Cisco yang disimpan atau diperlukan untuk lab FRR ini.

## Pemeriksaan sebelum deployment

Jalankan dari root repository:

```sh
python -m pip install -r requirements-test.txt
python -m unittest discover -s tests -v
python scripts/validate_topology.py
python scripts/preflight_lab.py
ansible-playbook -i inventory/lab_hosts.yml playbooks/render_frr_configs.yml --syntax-check
ansible-playbook -i inventory/lab_hosts.yml playbooks/render_frr_configs.yml
./netauto/lab/build-switch.sh
```

Preflight hanya membaca versi executable, status Docker daemon, dan keberadaan image lokal. Playbook menggunakan `connection: local`; tidak ada koneksi SSH ke router. Script build tidak menjalankan Containerlab.

## Deployment runtime (manual)

Setelah memeriksa Docker/WSL, target lab, resource laptop, dan persetujuan operator, deployment manual dilakukan dengan:

```sh
containerlab deploy -t netauto/lab/enterprise.clab.yml
containerlab inspect -t netauto/lab/enterprise.clab.yml
```

Perintah deployment tidak dijalankan oleh CI atau script preflight.

## Verifikasi runtime setelah deployment

Jalankan pemeriksaan enam arah secara read-only:

```sh
python scripts/verify_frr_lab.py
```

Script memeriksa OSPF neighbor Full, route OSPF ke loopback peer, dan ping peer dari masing-masing router. Hasil yang diharapkan adalah `6/6 checks passed`. Unit test memakai mock dan tidak menggantikan verifikasi runtime di WSL2.

Panduan rinci ada di [runtime preflight dan verifikasi](runtime-verification.md).

## Backup dan drift

Setelah lab aktif, ambil backup running-config:

```sh
python scripts/backup_frr_configs.py
```

Folder backup bersifat privat dan dikecualikan dari Git. Bandingkan backup dengan baseline menggunakan `scripts/check_config_drift.py`. Lihat [panduan backup dan drift](../automation/backup-and-drift.md).

## Menghentikan lab

Setelah menyimpan bukti yang diperlukan, hentikan hanya topologi ini:

```sh
containerlab destroy -t netauto/lab/enterprise.clab.yml
```

Bridge berada di namespace container switch sehingga akan ikut hilang bersama container. Jangan menghapus container atau network milik proyek lain.

## File utama

- `enterprise.clab.yml`: deklarasi node, resource limit, management network, dan link.
- `switch/Dockerfile` dan `switch/bridge-init.sh`: image bridge lokal.
- `configs/`: snapshot konfigurasi FRR yang dihasilkan oleh Ansible.
- `build-switch.sh`: build image switch saja.
- `validate-lab.sh`: validasi statis dan syntax check, tanpa deployment.
- `runtime-verification.md`: prosedur preflight, deployment manual, verifikasi, backup, dan teardown.
