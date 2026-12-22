# Simulasi ketahanan ring lima router

Jalankan dari root dengan Python 3.10+. Berkas netauto/lab/ring.json mendefinisikan lima LAN /24 dan lima link dua arah. Model ini terpisah dari lab Containerlab dua router. Semua hasil merupakan perhitungan graf.

    python -m scripts.resilience route --pair 10.10.4.10 10.10.5.10 --metric hops
    python -m scripts.resilience route --pair R4 R5 --metric cost
    python -m scripts.resilience compare

R4 terhubung langsung ke R5 dengan biaya 8. Kriteria hop memilih satu link. Kriteria biaya memilih R4 → R3 → R2 → R1 → R5 dengan biaya total 4. Jika terdapat pilihan setara, tabel memakai urutan leksikografis. Laporan route juga menyajikan semua next hop setara dan mencari cadangan yang menghindari setiap link jalur utama.

## Gangguan

    python -m scripts.resilience changes --cut R4 R5
    python -m scripts.resilience changes --down R4
    python -m scripts.resilience links
    python -m scripts.resilience double
    python -m scripts.resilience tables --weight R4 R5 1

Satu link putus masih menyisakan jalur alternatif pada ring. Dua link putus dapat memisahkan pasangan LAN. Kode keluar changes bernilai 1 jika ada pasangan yang kehilangan rute, 0 bila tetap terjangkau, dan 2 bila input salah. Urutan evaluasi adalah perubahan biaya lalu penghapusan link dan router.

## Batas model

Perintah rip menghitung putaran pertukaran sinkron dari kondisi awal dengan jarak 16 sebagai tak terjangkau. Nilai putaran tidak menyatakan detik konvergensi. Mode cost menghitung jalur terpendek dengan bobot positif. Timer, paket kontrol, redistribusi dan perbedaan implementasi perangkat tidak dimodelkan. Mode loads menggunakan satu unit permintaan per pasangan LAN, tanpa pembagian trafik multipath.

Gunakan --plan untuk graf lain dengan 2–32 router dan maksimal 64 link. Analisis dua kegagalan sekaligus dibatasi 24 link. Mode dot menghasilkan masukan Graphviz.
