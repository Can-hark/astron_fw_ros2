# MAVSDK ve ROS 2 Karşılaştırması — Kısa Teknik Rapor

Hazırlayan: Şevketcan Sezen · 29 Kasım 2026

## Özet

MAVSDK, bir drone'u **tek bir programdan** yüksek seviyeli komutlarla (`arm()`, `takeoff()`) yönetmeyi sağlayan bir **kütüphanedir** ve PX4 ile **MAVLink** protokolü üzerinden konuşur. ROS 2 ise bir kütüphane değil, birçok bağımsız programın (node) **topic'ler** üzerinden haberleştiği bir **robotik ara katmanıdır**. PX4 ile **uXRCE-DDS** üzerinden, PX4'ün kendi iç mesajlarına (uORB) yakın bir seviyede konuşur. Kısacası: MAVSDK **hızlı ve kolay kontrol**, ROS 2 ise **modüler bir otonom sistem kurmak** için uygundur. Bu rapordaki karşılaştırmalar, ASTRON ekibinin iki görevinden gelen deneyime dayanır: MAVSDK ile sabit kanatlı görev uçuşu (1. görev) ve ROS 2 + uXRCE-DDS ile aynı uçağın kontrolü (2. görev).

## Temel farklar

| | MAVSDK | ROS 2 + uXRCE-DDS |
| --- | --- | --- |
| PX4'e bağlantı | MAVLink protokolü (UDP 14540) | Agent üzerinden DDS (UDP 8888), PX4'ün uORB topic'leri birebir |
| Program yapısı | Tek program | Topic'lerle haberleşen bağımsız node'lar |
| Komut | `arm()`, `takeoff()` gibi hazır fonksiyonlar | `VehicleCommand` mesajı alan alan doldurulur |
| Komut sonucu | Fonksiyon kabul/ret döndürür | Onay gelmez, sonuç `vehicle_status`'tan doğrulanır |
| Sürüm ve iletişim | Protokol kararlı, kütüphane halleder | `px4_msgs` PX4 ile aynı sürümde, QoS best effort olmalı |
| Öğrenme eğrisi | Düşük | Yüksek, karşılığında ROS 2 ekosistemi (RViz, rosbag, launch, hazır paketler) |

Arm ve kalkışta bu fark somut olarak görüldü: MAVSDK'da iki satır olan iş, ROS 2'de "Takeoff moduna geç → doğrula → arm et → doğrula" sırasıyla yazılmak zorunda kaldı. Uçak Hold modundayken arm edilince PX4 `No manual control input` failsafe'iyle hemen disarm etti (`COM_RCL_EXCEPT = 0`). MAVSDK'nın `takeoff()` fonksiyonu bu sırayı kullanıcıdan gizler.

## Bu projede fark nasıl göründü?

**Telemetri**

|  | MAVSDK | ROS 2 |
| --- | --- | --- |
| Okuma biçimi | `async for pos in drone.telemetry.position():` | `create_subscription(VehicleLocalPosition, '/fmu/out/vehicle_local_position', callback, qos)` |
| Yaşanan sorun | — | Varsayılan QoS ile hiç mesaj gelmedi (`incompatible QoS ... RELIABILITY`). Best effort QoS ile çözüldü. |
| Kaç program kullanabilir? | Veriyi okuyan tek program | Aynı topic'i `telemetry_node`, `mission_node` ve `ros2 topic echo` aynı anda dinledi. |

**Modüler yapı**

ROS 2 tarafında sistem üç bağımsız node'a bölündü: telemetriyi özetleyen `telemetry_node`, verinin sağlığını kontrol eden `health_node` ve görevi yöneten `mission_node`. Node'lar birbirleriyle kendi topic'lerimiz (`/astron/telemetry`, `/astron/health`) üzerinden konuşur. Testte `telemetry_node` durdurulduğunda `health_node` 2 saniye içinde `telemetri eski` sorununu bildirdi. Görev uçuşunda ise `mission_node` sağlık bilgisine bakarak görevi sürdürdü. Aynı yapıyı MAVSDK ile kurmak, bu haberleşmeyi programlar arasında ayrıca yazmayı gerektirirdi.

## Hangisi ne zaman?

| Durum | Uygun yaklaşım | Neden |
| --- | --- | --- |
| Hızlı prototip, tek araç, hazır görev (mission) uçuşu | MAVSDK | Az kodla çalışır, komut sonuçlarını kendisi döndürür. |
| MAVLink konuşan farklı otopilotlarla çalışmak | MAVSDK | Protokol ortak ve kararlı. |
| Kamera, görüntü işleme, harita gibi birden fazla alt sistemi bir araya getirmek | ROS 2 | Her alt sistem ayrı node olur, topic'ler üzerinden birleşir. ROS 2'nin hazır paketleri kullanılabilir. |
| PX4'ün iç verisine yüksek hızda erişim, kendi kontrol algoritmaları | ROS 2 + uXRCE-DDS | uORB topic'lerine doğrudan erişir (örneğin `vehicle_local_position` yaklaşık 125 Hz). |
| Yarışma için genişletilebilir otonom sistem | ROS 2 + uXRCE-DDS | Yeni yetenekler mevcut node'ları değiştirmeden yeni node olarak eklenebilir. |

## Sonuç

MAVSDK, PX4'ü **ne yapacağını söyleyerek** yönetmeyi kolaylaştırır ve ayrıntıları gizler. ROS 2 + uXRCE-DDS ise PX4'ün kendi mesajlarına yakın çalışır. Bunun bedeli, mod sırası, failsafe kuralları, QoS ve sürüm uyumu gibi ayrıntıları geliştiricinin kendisinin yönetmesidir. Bu proje gösterdi ki bu bedel ödendiğinde karşılığında modüler, birbirini denetleyen ve genişletilebilir bir otonom uçuş sistemi elde ediliyor. İki yaklaşım birbirinin rakibi olmak zorunda değil. MAVSDK ve ROS 2 aynı sistemde birlikte de kullanılabilir, ancak bu görevde MAVSDK kullanılmamıştır.

## Kaynaklar

- [MAVSDK dokümanı](https://mavsdk.mavlink.io/main/en/index.html)
- [PX4 v1.14 – uXRCE-DDS (PX4–ROS 2 ara katmanı)](https://docs.px4.io/v1.14/en/middleware/uxrce_dds.html)
- [ROS 2 Humble dokümanı](https://docs.ros.org/en/humble/index.html)
