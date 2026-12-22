# Analisis penghitung interface

Jalankan dari root proyek tanpa menghubungi perangkat. Contoh counters.csv memuat dua interface full-duplex 10 Mbps dengan interval sepuluh detik. Keduanya berisi data simulasi.

    python -m scripts.interfaces
    python -m scripts.interfaces --node router-core-01 --port eth1 --format json
    python -m scripts.interfaces --threshold 90 --coverage 80 --check

RX router pertama bertambah 10.000.000 byte selama 10 detik. Laju RX sebesar 8.000.000 bit/detik menggunakan 80% kapasitas. TX memakai 40%. Kedua arah dihitung terpisah. Rata-rata dibobot dengan durasi setiap interval valid.

Pada router kedua epoch berubah sekali. Satu interval 10 detik dari total 50 detik dikeluarkan sehingga cakupan mencapai 80%. Waktu di luar sampel awal dan akhir tidak ikut dihitung. Cakupan tidak mengukur ketersediaan layanan.

## Pemeriksaan otomatis

Gunakan --check untuk mengembalikan kode 1 bila utilisasi salah satu arah mencapai ambang selama beberapa interval berurutan, cakupan terlalu rendah, atau seluruh pengukuran tidak valid. Ambang standar 80%, durasi 30 detik, dan cakupan minimum 95%. Kode 2 menandakan masukan bermasalah.

    python -m scripts.interfaces current.csv --baseline previous.csv
    python -m scripts.interfaces current.csv --format prometheus

Perbandingan menghasilkan selisih nilai saat ini terhadap baseline. Ekspor Prometheus berupa teks satu kali. Tidak ada layanan HTTP yang dijalankan.

## Berkas masukan

Ikuti urutan kolom counters.csv. Waktu menggunakan UTC berakhiran Z. Satu pasangan node dan interface harus memiliki satu baris per waktu. Naikkan epoch jika perangkat atau penghitung dimulai ulang. Setiap baris berisi penghitung kumulatif byte, paket, error dan discard. Gunakan lebar 32 atau 64 bit yang sama untuk seluruh penghitung.

Jika kapasitas interval cukup untuk satu putaran penuh penghitung byte, hasil ambigu dan interval dikecualikan. Penurunan penghitung paket, error atau discard juga membatalkan interval. Sistem tidak menebak waktu reboot. Periksa nilai reason di keluaran CSV.

### Konversi snapshot Linux

Simpan keluaran ip -j -s link sebagai nilai links dalam setiap elemen array JSON. Sertakan node, epoch, timestamp dan speeds berupa objek nama interface ke Mbps. Contoh bentuk satu pengamatan tersedia di [linux-sample.json](linux-sample.json).

    python -m scripts.interfaces netauto/monitoring/linux-sample.json --convert > /tmp/links.csv
    python -m scripts.interfaces /tmp/links.csv

Gunakan shell yang menghasilkan UTF-8. Hanya port yang tercantum di speeds yang dibaca. Kolom errors dan discards menjumlahkan kedua arah. Konverter memerlukan stats64.
