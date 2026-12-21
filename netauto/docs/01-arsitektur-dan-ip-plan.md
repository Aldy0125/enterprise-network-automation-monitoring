# Arsitektur Logis dan Rencana IP

> Dokumen ini memisahkan lab bootstrap yang sudah didefinisikan dari arsitektur enterprise target. Definisi file bukan bukti bahwa lab sudah dijalankan.

## Lab bootstrap Containerlab (belum di-deploy)

Lab awal menggunakan dua router FRR dan sebuah Linux bridge yang berada di network namespace container switch. Tujuannya adalah memvalidasi alur konfigurasi dan adjacency routing secara terisolasi sebelum menambahkan VLAN, layanan, dan monitoring.

| Perangkat | Interface | Alamat | Fungsi |
|---|---|---|---|
| router-core-01 | Management | 172.31.240.11/24 | Akses manajemen Containerlab |
| router-core-02 | Management | 172.31.240.12/24 | Akses manajemen Containerlab |
| router-core-01 | eth1 | 10.254.0.1/29 | Segmen data Layer 2 awal |
| router-core-02 | eth1 | 10.254.0.2/29 | Segmen data Layer 2 awal |
| router-core-01 | lo | 10.255.0.1/32 | Router ID / loopback |
| router-core-02 | lo | 10.255.0.2/32 | Router ID / loopback |
| switch-access-01 | br0 | Tidak ada IP | Linux bridge privat yang menghubungkan kedua router |

- Management network Containerlab: `enam-mgmt`, `172.31.240.0/24`.
- Data plane: `10.254.0.0/29`, OSPF Area 0.
- Loopback: `10.255.0.0/24`, menggunakan satu alamat /32 per router.
- Switch awal adalah Linux bridge Layer 2, bukan perangkat Cisco IOS dan belum memiliki SVI/VLAN.
- Konfigurasi FRR dihasilkan oleh playbook lokal. Belum ada deployment atau hasil pengujian OSPF/ping yang dicatat.

## Topologi logis target

Topologi berikut adalah arah pengembangan enterprise yang lebih lengkap. Node, VLAN, dan layanan di diagram belum seluruhnya diimplementasikan.

```text
                       [ Internet / NAT lab ]
                                 |
                            +----+----+
                            | edge-r1 |  routing keluar, NAT
                            +----+----+
                                 |
                     +-----------+-----------+
                     |                       |
                +----+----+             +----+----+
                | core-sw1|=============| core-sw2|   routing antar-VLAN
                +----+----+             +----+----+
                     |                       |
             +-------+-------+       +-------+-------+
             |               |       |               |
        +----+----+     +----+----+ ... 
        |access-sw1|    |access-sw2|
        +----+----+     +----+----+
             |               |
   segmen USERS, SERVERS, IOT, GUEST (VLAN di bawah)

   Host layanan (Linux): ansible/monitoring (VLAN MGMT), mqtt + sensor simulasi (VLAN IOT)
```

Jumlah node target akan diperluas secara bertahap sesuai kapasitas RAM laptop dan hasil uji lab bootstrap.

## Rencana VLAN dan subnet target

| VLAN | Nama | Subnet | Fungsi |
|---|---|---|---|
| 10 | MGMT | 10.10.10.0/24 | Manajemen perangkat, Ansible, pemantauan |
| 20 | SERVERS | 10.10.20.0/24 | Layanan internal (DNS, NTP, syslog) |
| 30 | USERS | 10.10.30.0/24 | Klien pengguna |
| 40 | IOT | 10.10.40.0/24 | Broker MQTT dan sensor simulasi |
| 50 | GUEST | 10.10.50.0/24 | Tamu, hanya akses keluar (opsional) |
| 99 | UNUSED | - | Port tidak terpakai (dimatikan) |

| Kebutuhan | Rentang |
|---|---|
| Loopback perangkat | 10.255.0.0/24 (/32 per router) |
| Link point-to-point | 10.254.0.0/24 (/31 atau /30) |
| Segmen Layer 2 bootstrap | 10.254.0.0/29 |
| Management Containerlab | 172.31.240.0/24 |

Alamat management Containerlab dipisahkan dari jaringan data dan VLAN target. Jangan menggunakan alamat management Containerlab sebagai alamat interface data-plane.

## Kebijakan akses awal (rencana)

| Dari \\ Ke | MGMT | SERVERS | USERS | IOT | Internet |
|---|---|---|---|---|---|
| MGMT | ya | ya | ya | ya | ya |
| SERVERS | tidak | ya | balasan saja | tidak | ya |
| USERS | tidak | layanan tertentu | ya | tidak | ya |
| IOT | tidak | MQTT/NTP/DNS saja | tidak | ya | tidak |
| GUEST | tidak | tidak | tidak | tidak | ya |

[Simulator kebijakan](../policy/README.md) memeriksa koneksi awal antar-VLAN. Kolom Internet dan trafik balasan masih berupa rencana. Model mengizinkan MGMT mengakses GUEST untuk administrasi. Akses IoT menuju SERVERS dibatasi ke DNS, NTP, dan MQTT melalui port TCP 8883. Hasil simulasi perlu diverifikasi lagi pada perangkat lab.

## Layanan pendukung (rencana)

- **NTP, DNS, syslog:** host Linux di VLAN SERVERS.
- **Pemantauan:** SNMP dari perangkat, dikumpulkan Prometheus, ditampilkan Grafana.
- **Otomasi:** node kontrol Ansible di VLAN MGMT.
- **IoT:** Mosquitto pada VLAN SERVERS dan sensor pada VLAN IOT. [Simulator offline](../iot/README.md) menghasilkan data uji.
