# Otomasi konfigurasi

Mulai dari [inventori dan variabel perangkat](../../inventory/) serta [templat Jinja2](../../templates/). Pilih alur yang sesuai dengan perangkat tujuan.

- [Pembuatan konfigurasi bergaya IOS](../../playbooks/generate_config.yml) menghasilkan [contoh konfigurasi lokal](../../output/).
- [Pembuatan konfigurasi FRR](../../playbooks/render_frr_configs.yml) menghasilkan [konfigurasi awal lab](../lab/configs/).
- [Pengujian](../../tests/) memeriksa inventori, hasil pembuatan konfigurasi, cadangan, dan perbedaan dari acuan.

## Pencadangan dan pemeriksaan perubahan

Skrip membaca konfigurasi FRR dengan `show running-config` melalui Docker tanpa mengubah router. Salinan disimpan secara lokal dengan izin terbatas dan diperiksa menggunakan daftar nilai SHA-256. Jangan masukkan salinan tersebut ke Git.

Skrip membandingkan konfigurasi aktif dengan acuan yang dibuat Ansible. Jika ada perbedaan, operator dapat memeriksanya melalui [panduan pencadangan dan pemeriksaan perubahan](backup-and-drift.md). Pemulihan dan perbaikan tidak berjalan otomatis.

Skrip dan uji unit tersedia. Cadangan dari router aktif belum diambil karena lab belum dijalankan.
