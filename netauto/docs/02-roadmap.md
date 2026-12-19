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
- [ ] Deploy lab Containerlab pada WSL2 dan simpan bukti versi/runtime
- [ ] Verifikasi OSPF adjacency, routing table, dan ping pada lab terisolasi
- [ ] Tambahkan VLAN, trunk, routing antar-VLAN, dan routing keluar
- [ ] Dokumentasikan konfigurasi dasar dan pengujian konektivitas aktual

## Fase 2: Sumber kebenaran dan otomasi

- [x] Inventori dan variabel perangkat dalam YAML
- [x] Template Jinja2 untuk contoh konfigurasi IOS-style
- [x] Template Jinja2 dan playbook render lokal untuk konfigurasi FRR
- [x] Playbook lokal tidak menghubungi perangkat; snapshot dibandingkan melalui unit test
- [x] CI memeriksa inventori, template, topology safety, dan idempotensi render lokal
- [ ] Playbook deployment yang dapat diulang tanpa efek samping setelah target virtual diverifikasi
- [ ] Backup konfigurasi otomatis dan pemeriksaan integritas

## Fase 3: Pemantauan (rencana)

- [ ] SNMP aktif pada perangkat virtual
- [ ] Prometheus dan Grafana berjalan
- [ ] Dashboard status interface dan trafik
- [ ] Alert untuk link down diuji

## Fase 4: Segmen IoT (rencana)

- [ ] Broker MQTT di VLAN IOT
- [ ] Sensor simulasi menerbitkan data
- [ ] ACL isolasi segmen diuji sesuai kebijakan
- [ ] Data IoT dan kesehatan segmen tampil di dashboard

## Fase 5: Pengerasan dan kualitas

- [ ] Deteksi penyimpangan konfigurasi
- [ ] Pengerasan dasar (akses manajemen, port tidak terpakai)
- [x] CI untuk tes inventori, render template, validasi topologi, dan idempotensi lokal
- [ ] Linting playbook di CI

## Fase 6: Penyelesaian (Apr–Mei 2027)

- [ ] README akhir dengan diagram dan hasil ukur
- [ ] Rekaman demo
- [ ] Ringkasan untuk CV

## Catatan

- Fase 1 memanfaatkan keterampilan konfigurasi router/switch dan VLAN; Ansible serta Prometheus dipelajari selama proyek.
- CI hanya memvalidasi struktur YAML, konfigurasi render, dan idempotensi lokal. CI tidak menjalankan Containerlab atau membuktikan konektivitas.
- Jangan mengubah perangkat aktif, jaringan host, DNS, atau layanan produksi sebagai bagian dari lab ini.
