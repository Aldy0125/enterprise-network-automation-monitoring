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
