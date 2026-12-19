# Otomasi konfigurasi

Komponen otomasi yang tersedia:

- [Inventori dan variabel perangkat](../../inventory/)
- [Template Jinja2](../../templates/)
- [Playbook render IOS-style lokal](../../playbooks/generate_config.yml)
- [Playbook render FRR lokal](../../playbooks/render_frr_configs.yml)
- [Contoh konfigurasi IOS-style](../../output/)
- [Snapshot konfigurasi FRR](../lab/configs/)
- [Tes inventori, render, backup, dan drift](../../tests/)

## Backup dan drift detection

Tooling backup FRR mengambil `show running-config` melalui Docker tanpa mengubah router. Snapshot disimpan lokal dengan izin terbatas, diverifikasi dengan manifest SHA-256, dan tidak boleh di-commit. Drift checker membandingkan snapshot aktual dengan baseline hasil render Ansible.

Ikuti [panduan backup dan drift detection](backup-and-drift.md) untuk perintah, verifikasi integritas, dan batas keamanan.

**Status:** script dan unit test tersedia; backup runtime belum diambil karena lab belum di-deploy. Tidak ada restore otomatis atau remediation otomatis.
