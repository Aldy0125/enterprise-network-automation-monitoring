# ADR-0001: Platform lab virtual

- **Status:** Diterima
- **Tanggal keputusan:** 19 Desember 2026

## Konteks

Proyek berjalan pada satu laptop Windows dengan Ubuntu/WSL2 dan RAM 16 GB. Lab harus ringan, dapat direproduksi dari Git, mendukung otomasi, serta tidak bergantung pada image vendor yang tidak tersedia atau tidak berlisensi. Tahap pertama dibatasi pada dua router dan satu segmen Layer 2 virtual.

## Kriteria keputusan

1. Pemakaian RAM/CPU yang masuk akal untuk laptop 16 GB.
2. Image dapat diperoleh secara sah dan versinya dapat dipatok.
3. Topologi dan konfigurasi dapat disimpan sebagai kode.
4. Mendukung akses CLI/SSH untuk otomasi berikutnya.
5. Dapat diuji tanpa menyentuh perangkat jaringan fisik atau jaringan produksi.

## Opsi yang dievaluasi

| Opsi | Kelebihan | Batasan untuk proyek ini |
|---|---|---|
| Cisco Packet Tracer | Mudah dipakai dan sudah dikenal | Tidak cocok sebagai sumber topologi yang sepenuhnya dapat dijalankan dari kode dan otomasi SSH |
| GNS3 | Fleksibel dan mendukung banyak image | Memerlukan image perangkat yang harus diperoleh dan dilisensikan secara sah |
| EVE-NG Community | Antarmuka lab berbasis web | Memerlukan image perangkat dan overhead VM |
| Cisco CML | Image resmi Cisco dan workflow lab terstruktur | Ketentuan edisi gratis, batas node, dan kebutuhan resource perlu diverifikasi |
| Containerlab + FRRouting | Topologi YAML, image FRR open-source, integrasi Docker, serta konfigurasi yang mudah disimpan di Git | Membutuhkan Linux/WSL2 dan Docker; verifikasi runtime tetap harus dilakukan pada laptop |

## Keputusan

Gunakan **Containerlab 0.80 atau lebih baru dengan FRRouting 10.7.1** sebagai platform dasar lab virtual.

- Router menggunakan image `quay.io/frrouting/frr:containerlab-10.7.1` dan native `frr` kind Containerlab.
- Segmen switch awal menggunakan Linux bridge di dalam network namespace container khusus. Dengan demikian, bridge tidak dibuat pada host Windows/WSL dan tidak memerlukan perubahan firewall host.
- Image switch dibangun lokal dari Alpine 3.22 dan hanya diberi kapabilitas `NET_ADMIN`.
- Dua router menggunakan OSPF Area 0 pada segmen data `10.254.0.0/29`; alamat loopback berada di `10.255.0.0/24`.
- Jaringan manajemen Containerlab dipisahkan pada `172.31.240.0/24`.
- Konfigurasi FRR dihasilkan secara lokal oleh Ansible. Playbook render tidak membuka koneksi SSH dan tidak mengubah perangkat.

## Konsekuensi

- Template FRR disimpan terpisah dari contoh konfigurasi Cisco IOS-like yang sudah ada.
- File topologi dan konfigurasi dapat ditinjau serta diuji di CI sebelum lab dijalankan.
- Deployment Containerlab, OSPF adjacency, dan ping belum diklaim berhasil. Semua itu masih memerlukan preflight dan pengujian runtime pada WSL2.
- VLAN, trunk, routing antar-VLAN, monitoring, dan IoT tetap menjadi fase lanjutan.

## Referensi teknis

- [Containerlab topology definition](https://containerlab.dev/manual/topo-def-file/)
- [Containerlab FRRouting kind](https://containerlab.dev/manual/kinds/frr/)
- [Containerlab Linux bridge kind](https://containerlab.dev/manual/kinds/bridge/)
- [FRRouting releases and image tags](https://www.frrouting.org/release/)
