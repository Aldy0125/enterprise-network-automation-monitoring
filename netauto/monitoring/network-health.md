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

## Memeriksa batas kehilangan paket

Gunakan `--max-loss-pct` untuk memeriksa persentase paket yang hilang selama seluruh pengukuran. Monitor menghitung setiap arah secara terpisah dari total paket yang dikirim dan diterima. Nilai yang tepat di batas masih lolos.

    python -m scripts.network_health --demo --max-loss-pct 25
    python -m scripts.network_health --demo --max-loss-pct 24
    python -m scripts.network_health --demo --node router-core-02 --max-loss-pct 0

Perintah pertama menghasilkan kode 0 karena router pertama kehilangan tepat 25% paket. Perintah kedua menghasilkan kode 1 meskipun status terakhir sudah pulih. Perintah ketiga hanya menilai router kedua, yang menerima seluruh balasan, sehingga menghasilkan kode 0.

Opsi ini juga berlaku untuk `--live` dan `--input`. Jika digabung dengan `--fail-on`, kedua pemeriksaan harus lolos agar kode keluar 0. Monitor tetap menulis laporan saat batas terlewati. Batas di luar rentang 0–100 atau angka yang tidak berhingga menghasilkan kode 2 sebelum pengukuran dimulai.

## Pengukuran pada lab aktif

Periksa prasyarat dan konektivitas di [panduan runtime](../lab/runtime-verification.md) terlebih dahulu. Mode live hanya memanggil ping di dalam kedua container router. Tujuannya adalah loopback peer yang ditentukan dalam scripts/verify_frr_lab.py.

    mkdir -p health-reports
    python -m scripts.network_health --live --rounds 5 --count 3 --interval 2 --format json --output health-reports/run01.json
    python -m scripts.network_health --input health-reports/run01.json --format html --output health-reports/run01.html
    python -m scripts.network_health --input health-reports/run01.json --node router-core-01 --format csv

Satu putaran memeriksa kedua arah secara berurutan. Jeda 1–60 detik dimulai setelah setiap putaran selesai, kecuali yang terakhir. Batasnya 60 putaran dan 10 paket per arah per putaran. Opsi --node menyaring keluaran setelah pengukuran. Nomor sampel mengikuti urutan dalam laporan terpilih.

Kode keluar standar 0 menunjukkan laporan berhasil dibuat. Gunakan --fail-on latest untuk memeriksa status terakhir tiap arah atau --fail-on window untuk menilai seluruh sampel. Keduanya menghasilkan kode 1 bila syarat healthy tidak terpenuhi. Kode 2 menunjukkan kesalahan input, eksekusi atau penyimpanan. Periksa nama container dan ketersediaan ping bila perintah gagal.

Berkas JSON maksimal 256 KiB. Saat dibaca ulang, ringkasan dihitung kembali dari sampel. Label asal data mengikuti isi berkas. Simpan hasil aktual di health-reports yang dikecualikan dari Git. Jangan memasukkan hasil demo sebagai bukti runtime.
