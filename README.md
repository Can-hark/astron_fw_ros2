# astron_fw_ros2

ASTRON İHA ekibi için **ROS 2 tabanlı sabit kanatlı otonom kontrol** paketi.
PX4 SITL + Gazebo üzerinde çalışan bir Cessna modelini, **MAVSDK kullanmadan**, yalnızca ROS 2 ve PX4'ün uXRCE-DDS altyapısı üzerinden kontrol eder.

Paket üç node'dan oluşan modüler bir sistemdir: telemetriyi okuyup özetleyen bir node, bu verinin sağlığını denetleyen bir node ve görevi yöneten bir node. Görev node'u uçağı kaldırır, belirlenen noktaya götürür, orada bekletir ve eve döndürür. Veri sağlığı bozulursa görevi yarıda bırakıp uçağı eve getirir.

## Teslim dosyaları

| Teslim | Dosya |
| --- | --- |
| ROS 2 Python paketi | Bu depo (`astron_fw_ros2/`, `setup.py`, `package.xml`) |
| Node'lar ve topic'ler | Aşağıdaki "Node'lar ve topic'ler" tablosu |
| Sistem mimarisi diyagramı | [docs/astron_mimari.png](docs/astron_mimari.png) |
| Kurulum dokümanı | [docs/KURULUM.md](docs/KURULUM.md) |
| MAVSDK ve ROS 2 karşılaştırması | [docs/MAVSDK_vs_ROS2.md](docs/MAVSDK_vs_ROS2.md) |
| Simülasyon videosu | Aşağıdaki "Simülasyon videosu" bölümü |

## Sistem mimarisi

![Sistem mimarisi](docs/astron_mimari.png)
Diyagramdaki ROS 2 bağlantıları, çalışan sistemde `rqt_graph` ile doğrulanmıştır. PX4 bir ROS 2 node'u olmadığı için grafikte görünmez; `/fmu/...` topic'leri PX4 adına Agent tarafından yayınlanır.

![rqt_graph](docs/rqt_graph.png)

## Simülasyon videosu



https://github.com/user-attachments/assets/c3484c5d-8776-45e5-833a-def577b0100a


## Ortam

| Bileşen | Sürüm |
| --- | --- |
| Ubuntu | 22.04 |
| ROS 2 | Humble |
| PX4-Autopilot | v1.14.3 (SITL, model `gz_rc_cessna`) |
| Micro XRCE-DDS Agent | v2.4.3 |
| px4_msgs | `release/1.14` |

> **Önemli:** `px4_msgs`, PX4 ile **aynı sürüm serisinde** olmalıdır. Farklı sürümler derleme hatasına ya da mesajların sessizce gelmemesine yol açar.

## Node'lar ve topic'ler

| Node | Görevi | Okuduğu | Yazdığı |
| --- | --- | --- | --- |
| `telemetry_node` | Mod, arm durumu, irtifa ve yer hızını okur, her saniye özetler | `/fmu/out/vehicle_status`, `/fmu/out/vehicle_local_position` | `/astron/telemetry` |
| `health_node` | Telemetrinin tazeliğini, makul aralıkta olup olmadığını ve iki irtifa kaynağının tutarlılığını kontrol eder | `/astron/telemetry`, `/fmu/out/vehicle_global_position` | `/astron/health` |
| `mission_node` | Takeoff modu → arm → kalkış → hedefe git → bekle → eve dön (RTL). Sağlık 3 sn bozuk kalırsa eve döner | `/fmu/out/vehicle_status`, `/fmu/out/vehicle_local_position`, `/astron/health` | `/fmu/in/vehicle_command` |
| `takeoff_node` | İlk sürüm: yalnızca kalkış yapar | `/fmu/out/vehicle_status` | `/fmu/in/vehicle_command` |

Kendi topic'lerimiz (`/astron/telemetry`, `/astron/health`) `std_msgs/msg/String` tipinde JSON metni taşır.

## Kurulum

ROS 2 Humble, PX4-Autopilot v1.14.3 ve Micro XRCE-DDS Agent'ın kurulu olduğu varsayılır.

```bash
mkdir -p ~/ros2_ws/src
cd ~/ros2_ws/src
git clone -b release/1.14 https://github.com/PX4/px4_msgs.git
git clone https://github.com/Can-hark/astron_fw_ros2.git

cd ~/ros2_ws
source /opt/ros/humble/setup.bash
colcon build
source install/setup.bash
```

## Çalıştırma

Her komut ayrı bir terminalde, bu sırayla çalıştırılır:

```bash
# 1. PX4 SITL + Gazebo
cd ~/PX4-Autopilot && make px4_sitl gz_rc_cessna

# 2. PX4 <-> ROS 2 köprüsü
MicroXRCEAgent udp4 -p 8888

# 3. QGroundControl (açık değilse PX4 arm komutunu reddeder)
./QGroundControl.AppImage

# 4-6. Node'lar
ros2 run astron_fw_ros2 telemetry_node
ros2 run astron_fw_ros2 health_node
ros2 run astron_fw_ros2 mission_node
```

`mission_node` uçağın yerde ve disarm durumda olduğunu varsayar. Görev ayarları `mission_node.py` dosyasının başındaki sabitlerdedir:

| Sabit | Varsayılan | Anlamı |
| --- | --- | --- |
| `TARGET_NORTH_M` | 300.0 | Hedefin kalkış noktasına göre kuzey mesafesi (m) |
| `TARGET_EAST_M` | 0.0 | Hedefin kalkış noktasına göre doğu mesafesi (m) |
| `TARGET_ALT_M` | 50.0 | Hedef irtifa, kalkış noktasına göre (m) |
| `LOITER_TIME_S` | 20.0 | Hedefte bekleme süresi (s) |

## Notlar

- PX4'ün `/fmu/out/...` topic'leri **best effort** QoS ile yayınlanır. Bu topic'leri dinleyen subscriber'lar da best effort kullanmalıdır, aksi halde hiç mesaj gelmez.
- Uçak, kumanda gerektiren bir modda (ör. Hold) arm edilirse PX4 `No manual control input` failsafe'iyle hemen disarm eder. Bu yüzden `mission_node` önce Takeoff moduna geçer, sonra arm eder.
- PX4 1.14'te komut onayları ROS 2'ye aktarılmaz. Node'lar her komutun sonucunu `vehicle_status` üzerinden doğrular.

## Lisans

MIT
