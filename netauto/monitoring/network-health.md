# Network Health Monitor

Monitor membandingkan dua arah ping antar-loopback router FRR. Jalankan dari root repo dengan Python 3.10 atau lebih baru. Mode demo menggunakan data sintetis. Tidak diperlukan Docker untuk menjalankan demo atau membaca hasil yang sudah disimpan.

## Demo tanpa lab

    python -m scripts.network_health
    python -m scripts.network_health --format events
    python -m scripts.network_health --format html --output health-demo.html

Buka health-demo.html di browser. Kedua arah menggunakan skala waktu tempuh yang sama. Tabel All samples menampilkan urutan pengukuran dan jumlah balasan. File keluaran harus baru agar hasil sebelumnya tetap tersimpan.

Dalam contoh, router pertama menerima 27 dari 36 balasan. Sembilan paket hilang sehingga kehilangan paket mencapai 25%. Dua pengukuran berturut-turut gagal total. Status terakhir kembali healthy karena koneksi pulih. Router kedua menerima 36 dari 36 balasan.

## Cara membaca metrik

- Persentase kehilangan paket dihitung dari total paket yang hilang dibagi total paket yang dikirim, dikalikan 100.
- Mean RTT menggunakan rata-rata tiap ping yang dibobot berdasarkan jumlah balasan dengan data waktu. Nilai n/a berarti waktu tidak tersedia.
- P95 memakai metode nearest rank dari kumpulan rata-rata ping. Angka ini tidak mewakili persentil setiap paket individual.
- Variation mengukur rata-rata selisih mutlak RTT dua pengukuran berurutan yang memiliki waktu. Perhitungan melewati pasangan yang datanya terputus.

Status down berarti tidak ada balasan. Degraded menunjukkan kehilangan sebagian paket atau rata-rata RTT mencapai ambang 50 ms. Jika paket lengkap tetapi data waktu kosong, statusnya unknown. Kondisi lainnya healthy. Ambang dapat diatur melalui --threshold.
