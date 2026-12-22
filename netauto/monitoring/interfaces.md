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
