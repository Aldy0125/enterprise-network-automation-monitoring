# Runtime preflight dan verifikasi FRR

Panduan ini hanya dijalankan setelah operator siap menggunakan Docker/Containerlab pada host lab. Perintah preflight dan verifikasi tidak mengubah konfigurasi router. Deployment dan teardown tetap merupakan tindakan manual yang terpisah.

## 1. Preflight read-only

Dari root repository:

```sh
python scripts/preflight_lab.py
```

Pemeriksaan:
- Docker CLI tersedia.
- Containerlab CLI tersedia.
- Docker daemon merespons.
- Image FRR dan image switch lokal tersedia.

Image yang belum ada dilaporkan sebagai warning. Script tidak otomatis menjalankan `docker pull`, `docker build`, atau `containerlab deploy`.

Jika image FRR belum tersedia, tinjau tag yang ditetapkan pada topology lalu tarik secara manual:

```sh
docker pull quay.io/frrouting/frr:containerlab-10.7.1
```

Bangun image switch lokal:

```sh
./netauto/lab/build-switch.sh
```

## 2. Render ulang dan validasi baseline

```sh
python scripts/validate_topology.py
ansible-playbook -i inventory/lab_hosts.yml playbooks/render_frr_configs.yml --syntax-check
ansible-playbook -i inventory/lab_hosts.yml playbooks/render_frr_configs.yml
git diff -- netauto/lab/configs/
```

Tinjau setiap perubahan sebelum melanjutkan.

## 3. Deployment manual

Deployment hanya dilakukan oleh operator setelah memastikan target yang benar:

```sh
containerlab deploy -t netauto/lab/enterprise.clab.yml
containerlab inspect -t netauto/lab/enterprise.clab.yml
```

Perintah deployment tidak dipanggil oleh script preflight, unit test, atau GitHub Actions. Jangan menjalankannya pada host yang Docker daemon-nya digunakan bersama untuk layanan yang tidak terkait.

## 4. Verifikasi runtime read-only

Jalankan:

```sh
python scripts/verify_frr_lab.py
```

Script memeriksa enam kondisi:
1. Router 01 melihat router ID router 02 dalam state OSPF `Full`.
2. Router 01 memiliki route OSPF menuju loopback router 02.
3. Router 01 dapat ping loopback router 02 tanpa packet loss.
4. Router 02 melihat router ID router 01 dalam state OSPF `Full`.
5. Router 02 memiliki route OSPF menuju loopback router 01.
6. Router 02 dapat ping loopback router 01 tanpa packet loss.

Pemeriksaan ping hanya lulus jika satu ringkasan lengkap menunjukkan tiga paket dikirim, tiga balasan diterima, dan kehilangan 0%. Ringkasan tidak lengkap, bertentangan, atau ganda dianggap gagal meskipun proses ping mengembalikan kode 0.

Hasil yang diharapkan setelah lab benar-benar siap adalah `6/6 checks passed`. Jika ada kegagalan, simpan output dan lakukan troubleshooting sebelum mengubah konfigurasi. Unit test hanya menggunakan mock; hasil runtime harus berasal dari eksekusi pada lab aktif.

Untuk memeriksa kehilangan paket selama beberapa putaran setelah verifikasi awal, ikuti [panduan Network Health Monitor](../monitoring/network-health.md).

## 5. Backup dan drift

Setelah verifikasi runtime, ambil backup privat:

```sh
python scripts/backup_frr_configs.py
```

Bandingkan masing-masing backup dengan baseline:

```sh
python scripts/check_config_drift.py \
  --expected netauto/lab/configs/router-core-01/frr.conf \
  --actual netauto/automation/backups/<TIMESTAMP>/router-core-01.conf

python scripts/check_config_drift.py \
  --expected netauto/lab/configs/router-core-02/frr.conf \
  --actual netauto/automation/backups/<TIMESTAMP>/router-core-02.conf
```

Lihat [panduan backup dan drift](../automation/backup-and-drift.md) untuk batas keamanan, hash, dan interpretasi hasil.

## 6. Teardown manual

Setelah bukti runtime disimpan:

```sh
containerlab destroy -t netauto/lab/enterprise.clab.yml
```

Pastikan hanya topologi ini yang dihentikan. Jangan menggunakan perintah Docker global seperti `docker system prune` untuk membersihkan lab karena dapat menghapus resource proyek lain.
