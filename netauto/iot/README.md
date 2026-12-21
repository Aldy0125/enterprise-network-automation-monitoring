# Simulasi telemetri IoT

Tiga sensor di VLAN 40 menghasilkan data setiap sepuluh menit. Alamat broker pada VLAN SERVERS digunakan untuk simulasi kebijakan. Seluruh perintah berjalan lokal dari root repo dengan Python 3.10+ dan tidak mengirim pesan ke jaringan.

## Pemeriksaan akses

    python -m scripts.telemetry audit
    python -m scripts.telemetry acl

Audit membaca devices.json dan kebijakan campus.json. Setiap sensor harus dapat memulai koneksi TCP ke port 8883 di broker dan ditolak pada port 1883. ACL Mosquitto yang dicetak membatasi tiap identitas pada topik tulis miliknya. Collector hanya membaca campus/+/readings. Sebelum deployment, autentikasi klien, sertifikat TLS, dan aturan balasan jaringan masih perlu disiapkan dan diuji.

## Satu hari tanpa gangguan

    mkdir -p telemetry-reports
    python -m scripts.telemetry generate --count 144 --output telemetry-reports/day.jsonl
    python -m scripts.telemetry inspect telemetry-reports/day.jsonl --expected 144 --fleet --max-loss 0 --format csv

Terdapat 432 pesan dari tiga sensor. Opsi --fleet turut menghitung sensor yang tidak pernah mengirim. Tanpa --expected, rentang pengukuran berakhir pada nomor urut terbesar yang diterima dari tiap sensor. Gunakan --expected untuk menghitung paket hilang di akhir periode.

File yang sudah ada tidak ditimpa. Folder telemetry-reports dikecualikan dari Git.

## Gangguan dan pengulangan

    python -m scripts.telemetry inspect netauto/iot/example.jsonl --expected 8 --format events
    python -m scripts.telemetry inspect netauto/iot/example.jsonl --expected 8 --max-loss 10 --format csv

Contoh memuat sembilan pesan yang diterima. Dua pesan adalah duplikat, sehingga tujuh dari delapan sampel unik diterima. Sampel nomor 7 hilang. Persentase kehilangan sebesar 12,5% membuat perintah kedua keluar dengan kode 1. Anomali PM2.5 muncul pada sampel 4–5. Ambang 75 hanya dipakai untuk demonstrasi.

Urutan simulasi adalah perubahan nilai sensor, penghilangan setiap sampel ke-N, duplikasi berdasarkan nomor urut, lalu pertukaran pasangan pesan. Paket terlambat masih dihitung jika akhirnya diterima. Dua nilai yang berbeda untuk satu nomor urut menyebabkan penolakan.

Kode 0 berarti analisis berhasil. Kode 1 menandai pelanggaran saat --max-loss dipakai, termasuk jam sensor yang tidak konsisten atau sensor diam. Kode 2 menandai masukan atau file yang tidak valid. Format laporan tersedia dalam JSON, CSV, events dan Prometheus.
