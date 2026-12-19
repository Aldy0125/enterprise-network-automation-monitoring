# FRR startup configuration snapshots

File `router-core-01/frr.conf` dan `router-core-02/frr.conf` adalah snapshot yang dihasilkan oleh:

```sh
ansible-playbook -i inventory/lab_hosts.yml playbooks/render_frr_configs.yml
```

Sumber konfigurasi berada di `inventory/host_vars/` dan `templates/frr_router_base.j2`. Jangan mengedit snapshot secara manual. Perubahan harus dilakukan pada inventori atau template, kemudian dirender ulang dan diperiksa melalui unit test serta GitHub Actions.

File ini dipakai sebagai `startup-config` oleh topologi Containerlab. Menyimpan file di Git tidak berarti konfigurasi sudah diterapkan ke router.
