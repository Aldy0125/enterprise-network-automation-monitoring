# Roadmap

Mulai: 12 Oktober 2026. Magang dijadwalkan Juni 2027. Pembaruan status terakhir: 19 Desember 2026. Setiap fase dinyatakan selesai berdasarkan bukti, bukan hanya keberadaan kode.

Ritme kerja: **3–4 hari per minggu dengan commit kecil dan rutin.** Setiap fase selesai bila dokumentasinya ada, bukan sekadar kodenya.

## Fase 0: Fondasi (minggu 1–2)

- [x] Repositori GitHub dibuat dan README awal ada
- [x] Ringkasan proyek untuk mentor ditulis
- [x] Rencana VLAN dan IP ditulis
- [x] Keputusan platform lab dicatat: Containerlab + FRRouting 10.7.1

## Fase 1: Topologi dan konfigurasi dasar

- [x] Definisi lab bootstrap dua router FRR dan Linux bridge privat disimpan sebagai YAML
- [x] Konfigurasi startup FRR dirender dari inventori dan template Ansible
- [x] Script preflight Docker, Containerlab, dan image lokal tersedia (read-only)
- [x] Script pemeriksaan OSPF adjacency, route, dan ping tersedia serta diuji dengan mock
- [ ] Deploy lab Containerlab pada WSL2 dan simpan bukti versi/runtime
- [ ] Verifikasi OSPF adjacency, routing table, dan ping pada lab terisolasi secara aktual
- [x] Model VLAN, pratinjau trunk dan ACL, serta pengujian kebijakan offline
- [ ] Tambahkan VLAN, trunk, routing antar-VLAN, dan routing keluar
- [ ] Dokumentasikan konfigurasi dasar dan pengujian konektivitas aktual

## Fase 2: Sumber kebenaran dan otomasi

- [x] Inventori dan variabel perangkat dalam YAML
- [x] Template Jinja2 untuk contoh konfigurasi IOS-style
- [x] Template Jinja2 dan playbook render lokal untuk konfigurasi FRR
- [x] Playbook lokal tidak menghubungi perangkat; snapshot dibandingkan melalui unit test
- [x] CI memeriksa inventori, template, topology safety, dan idempotensi render lokal
- [x] Script backup konfigurasi FRR read-only dengan snapshot atomik dan manifest SHA-256
- [x] Direktori backup privat dan dikecualikan dari Git
- [x] Verifier manifest SHA-256, allowlist file, symlink, dan permission snapshot
- [ ] Jalankan backup pertama pada lab aktif dan simpan bukti privat
- [ ] Prosedur restore diuji terpisah dengan review dan persetujuan operator
- [ ] Playbook deployment yang dapat diulang tanpa efek samping setelah target virtual diverifikasi

## Fase 3: Pemantauan

- [x] Compose stack Prometheus, Blackbox Exporter, dan Grafana dengan image tag eksplisit
- [x] ICMP probe untuk management IP kedua router yang bersumber dari inventory
- [x] Grafana datasource dan dashboard provisioning
- [x] Rule Prometheus untuk router management yang tidak terjangkau
- [x] Validator statis untuk keamanan Compose, target inventory, dashboard, dan alert
- [x] Monitor ICMP antar-loopback, replay JSON, dan laporan HTML offline dengan tes simulasi
- [ ] Deploy stack setelah lab aktif dan verifikasi Prometheus targets
- [ ] Pastikan dashboard Grafana menampilkan probe aktual
- [x] Analisis offline penghitung interface dan metrik trafik\n- [ ] Tambahkan pengambilan SNMP langsung di lab
- [ ] Integrasikan Alertmanager dan notifikasi setelah kanal disetujui

## Fase 4: Segmen IoT

- [x] Simulator lokal, format telemetri, inspeksi paket dan pratinjau ACL MQTT
- [ ] Broker MQTT di VLAN SERVERS untuk sensor pada VLAN IOT
- [ ] Sensor simulasi menerbitkan data
- [ ] ACL isolasi segmen diuji sesuai kebijakan
- [ ] Data IoT dan kesehatan segmen tampil di dashboard

## Fase 5: Pengerasan dan kualitas

- [x] Deteksi configuration drift berbasis baseline dan snapshot (offline comparison)
- [x] Preflight dan runtime verification memiliki unit test dengan mock subprocess
- [x] CI untuk tes inventori, render template, validasi topologi, backup, drift, monitoring, dan runtime-check logic
- [ ] Validasi drift terhadap konfigurasi aktual pada lab aktif
- [ ] Pengerasan dasar (akses manajemen, port tidak terpakai)
- [ ] Linting playbook di CI
- [ ] Alert untuk drift dan prosedur remediation yang memerlukan persetujuan operator

## Fase 6: Penyelesaian (Apr–Mei 2027)

- [ ] README akhir dengan diagram dan hasil ukur
- [ ] Rekaman demo
- [ ] Ringkasan untuk CV

## Catatan

- Fase 1 memanfaatkan keterampilan konfigurasi router/switch dan VLAN; Ansible serta Prometheus dipelajari selama proyek.
- CI hanya memvalidasi struktur YAML, konfigurasi render, dan logika script secara offline. CI tidak menjalankan Containerlab atau membuktikan konektivitas.
- Backup dapat berisi data sensitif. Jangan commit backup mentah atau mengunggahnya ke issue publik.
- Monitoring menggunakan external Docker network `enam-mgmt`; jalankan setelah Containerlab membuat network tersebut.
- Jangan mengubah perangkat aktif, jaringan host, DNS, atau layanan produksi sebagai bagian dari lab ini.
