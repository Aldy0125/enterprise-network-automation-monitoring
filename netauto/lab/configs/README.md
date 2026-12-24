# Konfigurasi awal FRRouting

Berkas `router-core-01/frr.conf` dan `router-core-02/frr.conf` dibuat dengan perintah berikut.

```sh
ansible-playbook -i inventory/lab_hosts.yml playbooks/render_frr_configs.yml
```

Sumber konfigurasi berada di `inventory/host_vars/` dan `templates/frr_router_base.j2`. Jangan mengedit salinan konfigurasi secara manual. Perubahan harus dilakukan pada inventori atau templat, kemudian buat ulang berkas dan periksa melalui uji unit serta GitHub Actions.

Berkas ini dipakai sebagai `startup-config` oleh topologi Containerlab. Menyimpan berkas di Git tidak berarti konfigurasi sudah diterapkan ke router.
