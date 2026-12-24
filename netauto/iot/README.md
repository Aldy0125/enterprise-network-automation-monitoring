# Simulasi telemetri IoT

Tiga sensor di VLAN 40 menghasilkan data setiap sepuluh menit. Alamat perantara pesan MQTT pada VLAN SERVERS digunakan untuk simulasi kebijakan. Seluruh perintah berjalan lokal dari folder utama repositori dengan Python 3.10+ dan tidak mengirim pesan ke jaringan.

## Pemeriksaan akses

    python -m scripts.telemetry audit
    python -m scripts.telemetry acl

Audit membaca devices.json dan kebijakan campus.json. Setiap sensor harus dapat memulai koneksi TCP ke port 8883 di broker dan ditolak pada port 1883. ACL Mosquitto yang dicetak membatasi tiap identitas pada topik tulis miliknya. Pengumpul data hanya membaca campus/+/readings. Sebelum sistem dijalankan, autentikasi klien, sertifikat TLS, dan aturan balasan jaringan masih perlu disiapkan dan diuji.

## Satu hari tanpa gangguan

    mkdir -p telemetry-reports
    python -m scripts.telemetry generate --count 144 --output telemetry-reports/day.jsonl
    python -m scripts.telemetry inspect telemetry-reports/day.jsonl --expected 144 --fleet --max-loss 0 --format csv

Terdapat 432 pesan dari tiga sensor. Opsi --fleet turut menghitung sensor yang tidak pernah mengirim. Tanpa --expected, rentang pengukuran berakhir pada nomor urut terbesar yang diterima dari tiap sensor. Gunakan --expected untuk menghitung paket hilang di akhir periode.

Berkas yang sudah ada tidak ditimpa. Folder telemetry-reports dikecualikan dari Git.

## Gangguan dan pengulangan

    python -m scripts.telemetry inspect netauto/iot/example.jsonl --expected 8 --format events
    python -m scripts.telemetry inspect netauto/iot/example.jsonl --expected 8 --max-loss 10 --format csv

Contoh memuat sembilan pesan yang diterima. Dua pesan adalah duplikat, sehingga tujuh dari delapan sampel unik diterima. Sampel nomor 7 hilang. Persentase kehilangan sebesar 12,5% membuat perintah kedua keluar dengan kode 1. Anomali PM2.5 muncul pada sampel 4–5. Ambang 75 hanya dipakai untuk demonstrasi.

Urutan simulasi adalah perubahan nilai sensor, penghilangan setiap sampel ke-N, duplikasi berdasarkan nomor urut, lalu pertukaran pasangan pesan. Paket terlambat masih dihitung jika akhirnya diterima. Dua nilai yang berbeda untuk satu nomor urut menyebabkan penolakan.

Kode 0 berarti analisis berhasil. Kode 1 menandai pelanggaran saat --max-loss dipakai, termasuk jam sensor yang tidak konsisten atau sensor diam. Kode 2 menandai masukan atau berkas yang tidak valid. Format laporan tersedia dalam JSON, CSV, events dan Prometheus.

## Mengirim data ke Enviro AI Dashboard

    python -m scripts.telemetry generate --device lab-east --count 288 --episode 200 6 --output telemetry-reports/lab-east.jsonl

Pilih satu sensor untuk satu deret waktu. Data contoh mencakup dua hari dengan kenaikan PM2.5 dan CO₂ mulai sampel ke-200. Gunakan berkas JSONL ini sebagai masukan modul dataset.telemetry di repositori Enviro AI Dashboard.

| Bidang | Arti |
|---|---|
| version | Bilangan bulat 1 |
| device | Identitas sensor huruf kecil, angka dan tanda hubung |
| sequence | Nomor sampel mulai 1 per sensor |
| timestamp | Waktu UTC berakhiran Z, presisi detik |
| temperature, humidity | Suhu dalam °C dan kelembapan relatif dalam persen |
| pm25, co2 | Konsentrasi simulasi dalam µg/m³ dan ppm |
| light, noise | Nilai simulasi dalam lux dan dB |

Satu baris UTF-8 berisi tepat satu objek JSON. Batas pembaca adalah 4.096 bita per baris termasuk pemisah baris, 65.536 pesan, dan 32 MiB per berkas. Data sintetis hanya untuk pengujian perangkat lunak.
