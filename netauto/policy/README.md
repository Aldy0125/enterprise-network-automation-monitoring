# Simulasi segmentasi kampus

Jalankan dari root proyek dengan Python 3.10 atau lebih baru. Semua perintah membaca berkas lokal. Tidak perlu Docker atau akses perangkat.

    python scripts/segmentation.py
    python scripts/segmentation.py --show capacity
    python scripts/segmentation.py --show markdown

Setiap subnet /24 menyediakan 253 alamat klien setelah alamat jaringan, broadcast, dan gateway disisihkan. VLAN 99 menampung port nonaktif dan tidak memiliki SVI.

## Matriks koneksi awal

| Source | MGMT | SERVERS | USERS | IOT | GUEST |
|---|---|---|---|---|---|
| MGMT | local | any | any | any | any |
| SERVERS | deny | local | deny | deny | deny |
| USERS | deny | dns-tcp, dns-udp, https | local | deny | deny |
| IOT | deny | dns-tcp, dns-udp, mqtt-tls, ntp | deny | local | deny |
| GUEST | deny | deny | deny | deny | local |

## Penelusuran koneksi

    python scripts/segmentation.py --trace 10.10.40.7 10.10.20.9 tcp 8883
    python scripts/segmentation.py --trace 10.10.50.7 10.10.20.9 tcp 443

Perintah pertama menghasilkan permit mqtt-tls (kode 0). Perintah kedua menghasilkan deny (kode 1). Kode 2 menunjukkan input tidak valid. Hanya pasangan host di dua VLAN berbeda yang didukung. Keputusan hanya berdasarkan alamat, protokol, dan port. Nama mqtt-tls tidak membuktikan penggunaan TLS.

## Review perubahan

Salin campus.json ke candidate.json dan ubah grant pada salinan. Bandingkan dengan baseline berikut.

    python scripts/segmentation.py --plan candidate.json --baseline netauto/policy/campus.json

Periksa added dan removed untuk perubahan akses, lalu changed_zones untuk penomoran VLAN dan alamat. Membandingkan dua kebijakan valid selalu menghasilkan kode 0 meskipun ada perbedaan.
