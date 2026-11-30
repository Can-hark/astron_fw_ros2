# ASTRON ROS 2 + PX4 — Kurulum Dokümanı

Hazırlayan: Şevketcan Sezen · 29 Kasım 2026

Bu doküman, PX4 SITL + Gazebo üzerinde çalışan sabit kanatlı bir İHA'yı ROS 2 ve uXRCE-DDS ile (MAVSDK olmadan) kontrol eden sistemin sıfırdan kurulumunu anlatır. Adımlar, sistemin çalıştığı bilgisayardaki sürümlerle doğrulanmıştır.

## Ortam ve sürümler

PX4, `px4_msgs` ve `px4_ros_com` **aynı sürüm serisinde** olmalıdır. Bu sistemde üçü de 1.14 serisindedir. Sürümler uyuşmazsa derleme hata verir ya da mesajlar gelmez.

| Bileşen | Sürüm | Görevi |
| --- | --- | --- |
| Ubuntu | 22.04 LTS (jammy) | İşletim sistemi |
| ROS 2 | Humble | Node'ların çalıştığı altyapı (DDS) |
| PX4-Autopilot | v1.14.3 | Otopilot yazılımı (SITL) |
| Gazebo | PX4 1.14 ile gelen `gz` simülatörü | Fizik ve sensör simülasyonu, model `gz_rc_cessna` |
| Micro XRCE-DDS Agent | v2.4.3, kaynaktan derlenmiş, `/usr/local/bin` | PX4 (uORB) ⇄ ROS 2 (DDS) tercümanı |
| px4_msgs | `release/1.14` | PX4 mesaj tiplerinin ROS 2 karşılığı |
| px4_ros_com | `release/v1.14` | PX4'ün ROS 2 örnek kodları (isteğe bağlı) |
| QGroundControl | AppImage | Yer istasyonu. Açık olmazsa PX4 arm'a izin vermez. |
| astron_fw_ros2 | Kendi paketimiz (Python, `ament_python`) | `telemetry_node`, `health_node`, `mission_node` |

**Klasör yapısı**

```
~/PX4-Autopilot/            PX4 kaynak kodu
~/Micro-XRCE-DDS-Agent/     Agent kaynak kodu
~/ros2_ws/                  ROS 2 workspace
  src/px4_msgs/
  src/px4_ros_com/
  src/astron_fw_ros2/       kendi paketimiz
```

## 1. ROS 2 Humble kurulumu

Ubuntu 22.04'e uygun ROS 2 sürümü Humble'dır. Komutlar resmi ROS 2 Humble kurulum sayfasındaki adımlardır ([ROS 2 Humble – Ubuntu (deb packages)](https://docs.ros.org/en/humble/Installation/Ubuntu-Install-Debs.html)). Resmi sayfa depo ayarını artık `ros2-apt-source` paketiyle yapıyor. Eski anlatımlardaki `curl ... ros.key` yöntemi yerine bunu kullanın.

**1.1 UTF-8 dil ayarı**

```bash
sudo apt update && sudo apt install locales
sudo locale-gen en_US en_US.UTF-8
sudo update-locale LC_ALL=en_US.UTF-8 LANG=en_US.UTF-8
export LANG=en_US.UTF-8
```

**1.2 Universe deposu ve ROS 2 apt kaynağı**

```bash
sudo apt install software-properties-common
sudo add-apt-repository universe

sudo apt update && sudo apt install curl -y
export ROS_APT_SOURCE_VERSION=$(curl -s https://api.github.com/repos/ros-infrastructure/ros-apt-source/releases/latest | grep -F "tag_name" | awk -F\" '{print $4}')
curl -L -o /tmp/ros2-apt-source.deb "https://github.com/ros-infrastructure/ros-apt-source/releases/download/${ROS_APT_SOURCE_VERSION}/ros2-apt-source_${ROS_APT_SOURCE_VERSION}.$(. /etc/os-release && echo ${UBUNTU_CODENAME:-${VERSION_CODENAME}})_all.deb"
sudo dpkg -i /tmp/ros2-apt-source.deb
```

**1.3 ROS 2 ve geliştirme araçları**

```bash
sudo apt update
sudo apt upgrade
sudo apt install ros-humble-desktop
sudo apt install ros-dev-tools
```

| Paket | İçeriği |
| --- | --- |
| `ros-humble-desktop` | ROS 2, RViz, örnek node'lar (`demo_nodes_py`) |
| `ros-dev-tools` | `colcon` (derleme), `rosdep`, `vcstool` |

**1.4 Kontrol**

```bash
source /opt/ros/humble/setup.bash
echo $ROS_DISTRO
```

Beklenen çıktı: `humble`. Bu `source` satırının her terminalde kendiliğinden çalışması için Bölüm 6'ya bakın.

## 2. PX4-Autopilot v1.14.3, Gazebo ve QGroundControl

**2.1 PX4 kaynak kodu (sürüm sabitlenmiş)**

```bash
cd ~
git clone https://github.com/PX4/PX4-Autopilot.git --recursive -b v1.14.3
bash ./PX4-Autopilot/Tools/setup/ubuntu.sh
```

| Satır | Ne yapar |
| --- | --- |
| `git clone ... -b v1.14.3` | PX4'ü **1.14.3 sürümüyle** indirir. Sürüm verilmezse en güncel geliştirme sürümü (`main`) iner ve `px4_msgs` ile uyumsuzluk çıkar. |
| `--recursive` | PX4'ün alt modüllerini de indirir. |
| `ubuntu.sh` | Derleme araçlarını ve Gazebo simülatörünü kurar. Bittikten sonra bilgisayarı yeniden başlatın. |

Sürüm kontrolü:

```bash
cd ~/PX4-Autopilot && git describe --tags
```

Beklenen: `v1.14.3`

**2.2 İlk derleme ve simülasyon**

```bash
cd ~/PX4-Autopilot
make px4_sitl gz_rc_cessna
```

İlk derleme birkaç dakika sürer. Başarılıysa Gazebo penceresinde yerde duran bir Cessna ve terminalde `pxh>` görünür. PX4'ü kapatmak için `pxh>` satırına `shutdown` yazın.

**2.3 QGroundControl**

QGC'yi resmi sayfadan AppImage olarak indirin ([QGroundControl – Ubuntu Linux](https://docs.qgroundcontrol.com/master/en/qgc-user-guide/getting_started/download_and_install.html)). Ardından:

```bash
sudo usermod -a -G dialout $USER
sudo apt-get remove modemmanager -y
sudo apt install gstreamer1.0-plugins-bad gstreamer1.0-libav gstreamer1.0-gl -y
sudo apt install libfuse2 -y
chmod +x ./QGroundControl.AppImage
./QGroundControl.AppImage
```

QGC açık değilken PX4 `Preflight Fail: No connection to the ground control station` uyarısı verir ve arm komutunu reddeder. Bu yüzden simülasyonda QGC'nin açık olması gerekir.

## 3. Micro XRCE-DDS Agent kurulumu

PX4 ile ROS 2 arasındaki iletişim iki parçadan oluşur. PX4'ün içindeki **istemci** (`uxrce_dds_client`) PX4 1.14 ile birlikte gelir, ayrıca kurulmaz. Bilgisayarda çalışan **Agent** ise kaynak koddan derlenir ([PX4 v1.14 – uXRCE-DDS](https://docs.px4.io/v1.14/en/middleware/uxrce_dds.html)).

```bash
cd ~
git clone -b v2.4.3 https://github.com/eProsima/Micro-XRCE-DDS-Agent.git
cd Micro-XRCE-DDS-Agent
mkdir build && cd build
cmake ..
make
sudo make install
sudo ldconfig /usr/local/lib/
```

| Satır | Ne yapar |
| --- | --- |
| `git clone -b v2.4.3` | Agent'ın kaynak kodunu sabit bir sürümle indirir. |
| `cmake ..` / `make` | Derler. |
| `sudo make install` | Programı `/usr/local/bin/MicroXRCEAgent` olarak kurar. |
| `sudo ldconfig /usr/local/lib/` | Yeni kurulan kütüphaneleri sisteme tanıtır. |

Kontrol:

```bash
which MicroXRCEAgent
```

Beklenen: `/usr/local/bin/MicroXRCEAgent`

**Bağlantı (SITL):** Agent UDP 8888 portunu dinler. PX4'ün istemcisi SITL'de bu porta kendiliğinden bağlanır, PX4 tarafında ayar gerekmez.

```bash
MicroXRCEAgent udp4 -p 8888
```

PX4 1.13 ve öncesinde bu iş **microRTPS** köprüsüyle yapılıyordu. 1.14 ile kullanılmaz, eski anlatımları takip etmeyin.

## 4. ROS 2 workspace: px4_msgs ve px4_ros_com

`px4_msgs`, PX4'ün uORB mesaj tanımlarının ROS 2 kopyasıdır ve **PX4 ile aynı sürümden** indirilmelidir. `px4_ros_com` yalnızca örnek kodlar içerir. Kullanılacaksa o da aynı sürümde olmalıdır.

```bash
mkdir -p ~/ros2_ws/src
cd ~/ros2_ws/src
git clone -b release/1.14 https://github.com/PX4/px4_msgs.git
git clone -b release/v1.14 https://github.com/PX4/px4_ros_com.git

cd ~/ros2_ws
source /opt/ros/humble/setup.bash
colcon build
source install/setup.bash
```

| Klasör | İçeriği |
| --- | --- |
| `src` | Paketlerin kaynak kodu |
| `build` | Derleme ara dosyaları (`colcon` oluşturur) |
| `install` | Çalışmaya hazır sonuç (`colcon` oluşturur) |
| `log` | Derleme kayıtları |

**Beklenen sonuç:** `Summary: 2 packages finished`. `px4_msgs` ilk derlemede 5–15 dakika sürebilir.

**Sürüm kontrolü (üçü aynı seride olmalı):**

```bash
cd ~/PX4-Autopilot && git describe --tags                  # v1.14.3
cd ~/ros2_ws/src/px4_msgs && git branch --show-current     # release/1.14
cd ~/ros2_ws/src/px4_ros_com && git branch --show-current  # release/v1.14
```

Bu projede `px4_ros_com` ilk başta `main` dalında indirilmiş ve derleme `'SensorGps' has no member named 'altitude_ellipsoid_m'` hatası vermiştir. Çözümü Bölüm 9'da.

## 5. astron_fw_ros2 paketi

**5.1 Paketi oluşturma**

```bash
cd ~/ros2_ws/src
ros2 pkg create --build-type ament_python astron_fw_ros2 --dependencies rclpy px4_msgs
```

Node dosyaları içteki `astron_fw_ros2/astron_fw_ros2/` klasörüne konur:

| Dosya | Node | Okuduğu topic'ler | Yazdığı topic'ler |
| --- | --- | --- | --- |
| `telemetry_node.py` | `/telemetry_node` | `/fmu/out/vehicle_status`, `/fmu/out/vehicle_local_position` | `/astron/telemetry` |
| `health_node.py` | `/health_node` | `/astron/telemetry`, `/fmu/out/vehicle_global_position` | `/astron/health` |
| `mission_node.py` | `/mission_node` | `/fmu/out/vehicle_status`, `/fmu/out/vehicle_local_position`, `/astron/health` | `/fmu/in/vehicle_command` |
| `takeoff_node.py` | `/takeoff_node` | `/fmu/out/vehicle_status` | `/fmu/in/vehicle_command` |

`takeoff_node` ilk denemelerde kullanılan, sadece kalkış yapan node'dur. Görevde yerini `mission_node` almıştır.

**5.2 Node'ları setup.py'ye tanıtma**

`~/ros2_ws/src/astron_fw_ros2/setup.py` dosyasında `entry_points` bölümü:

```python
    entry_points={
        'console_scripts': [
            'telemetry_node = astron_fw_ros2.telemetry_node:main',
            'takeoff_node = astron_fw_ros2.takeoff_node:main',
            'health_node = astron_fw_ros2.health_node:main',
            'mission_node = astron_fw_ros2.mission_node:main',
        ],
    },
```

**5.3 Derleme**

```bash
cd ~/ros2_ws
colcon build --packages-select astron_fw_ros2
source install/setup.bash
```

Beklenen: `Summary: 1 package finished`. Kodda her değişiklikten sonra bu üç satır tekrarlanır.

**5.4 Bağımlılıklar ve QoS notu**

- Kendi topic'lerimiz (`/astron/...`) ROS 2'nin hazır `std_msgs/msg/String` tipini JSON metniyle kullanır.
- PX4'ten gelen `/fmu/out/...` topic'leri **best effort** QoS ile yayınlanır. Bu topic'leri dinleyen subscriber'lar da best effort kullanmalıdır. Varsayılan (reliable) QoS ile hiç mesaj gelmez ve `incompatible QoS ... RELIABILITY` uyarısı çıkar.

## 6. Terminal ayarları (.bashrc)

Her yeni terminalin ROS 2'yi ve workspace'i kendiliğinden tanıması için iki satır `~/.bashrc` dosyasının sonuna eklenir. Sıra önemlidir: önce ROS 2 (underlay), sonra workspace (overlay).

```bash
echo "source /opt/ros/humble/setup.bash" >> ~/.bashrc
echo "source ~/ros2_ws/install/setup.bash" >> ~/.bashrc
```

Kontrol: `tail -n 5 ~/.bashrc` çıktısında bu iki satır görünmelidir. Yeni bir terminal açıldığında hata satırı çıkmamalıdır.

Bu satırlar `.bashrc`'ye eklenmeden önce workspace en az bir kez derlenmiş olmalıdır. Aksi halde her terminal açılışında `not found: .../install/setup.bash` uyarısı çıkar.

## 7. Sistemi çalıştırma sırası

Her biri ayrı terminalde, bu sırayla:

| Sıra | Komut | Başarı göstergesi |
| --- | --- | --- |
| 1 | `cd ~/PX4-Autopilot && make px4_sitl gz_rc_cessna` | Gazebo'da uçak, terminalde `pxh>` |
| 2 | `MicroXRCEAgent udp4 -p 8888` | PX4 terminalinde `successfully created rt/fmu/out/...` |
| 3 | `./QGroundControl.AppImage` | QGC'de `Ready To Fly`, PX4'te `Ready for takeoff!` |
| 4 | `ros2 run astron_fw_ros2 telemetry_node` | Her saniye `nav_state=... irtifa=...` |
| 5 | `ros2 run astron_fw_ros2 health_node` | `Capraz kontrol referansi: ~488 m`, ardından `Saglikli` |
| 6 | `ros2 run astron_fw_ros2 mission_node` | `HAZIRLIK -> TAKEOFF_MODU -> ARM -> KALKIS -> HEDEFE_GIT -> HEDEFTE_BEKLE -> EVE_DON -> BITTI` |

`mission_node` uçağın yerde ve disarm durumda olduğunu varsayar. Uçak havadaysa görevi başlatmaz. Simülasyonu sıfırlamak için PX4 terminalinde `shutdown`, ardından 1. adım yeniden çalıştırılır. Agent ve QGC açık kalabilir.

Görev ayarları `mission_node.py` dosyasının başındaki sabitlerdedir: `TARGET_NORTH_M = 300.0`, `TARGET_ALT_M = 50.0`, `LOITER_TIME_S = 20.0`.

## 8. Kurulumun doğrulanması

PX4 ve Agent çalışırken yeni bir terminalde:

| Kontrol | Komut | Beklenen |
| --- | --- | --- |
| ROS 2 etkin | `echo $ROS_DISTRO` | `humble` |
| Agent kurulu | `which MicroXRCEAgent` | `/usr/local/bin/MicroXRCEAgent` |
| PX4 topic'leri ROS 2'de | `ros2 topic list` | `/fmu/in/...` ve `/fmu/out/...` adları |
| Mesajlar akıyor (sürüm uyumu) | `ros2 topic echo /fmu/out/vehicle_status` | Alanları okunabilen mesajlar |
| Mesaj tipi doğru | `ros2 topic info /fmu/out/vehicle_status` | `Type: px4_msgs/msg/VehicleStatus`, `Publisher count: 1` |
| Kendi node'larımız | `ros2 node list` | `/telemetry_node`, `/health_node`, `/mission_node` |
| Kendi topic'lerimiz | `ros2 topic echo /astron/health` | `data: '{"healthy": true, "problems": []}'` |
| Bir node'un bağlantıları | `ros2 node info /mission_node` | `Subscribers` ve `Publishers` listeleri Bölüm 5.1'deki tabloyla aynı |

## 9. Sık karşılaşılan sorunlar

Aşağıdaki sorunların hepsi bu kurulum sırasında gerçekten yaşanmıştır.

| Belirti | Sebep | Çözüm |
| --- | --- | --- |
| Derlemede `'SensorGps' has no member named 'altitude_ellipsoid_m'` | `px4_ros_com` `main` dalında, PX4 ve `px4_msgs` ise 1.14 | `cd ~/ros2_ws/src/px4_ros_com && git fetch && git checkout release/v1.14`, ardından `cd ~/ros2_ws && colcon build` |
| Yeni terminalde `not found: .../local_setup.bash` | Workspace'teki bir paketin derlemesi yarım kalmış | `cd ~/ros2_ws && colcon build` |
| `ros2 topic list`'te `/fmu/...` yok | Agent çalışmıyor ya da PX4 bağlanmamış | Agent terminalinde `session established`, PX4 terminalinde `successfully created` satırlarını kontrol et |
| Subscriber hiç mesaj almıyor, `incompatible QoS ... RELIABILITY` uyarısı | PX4 best effort gönderiyor, subscriber reliable istiyor | Subscriber'da `ReliabilityPolicy.BEST_EFFORT` kullan |
| `pre_flight_checks_pass: false`, arm reddediliyor (`notify negative`) | QGC açık değil (`No connection to the ground control station`) | QGC'yi aç |
| `Armed by external command` ardından hemen `Disarmed by failsafe` (`No manual control input`) | Uçak Hold gibi bir modda arm edildi; `COM_RCL_EXCEPT = 0` olduğu için kumanda kaybı kuralı uygulanıyor | Önce Takeoff moduna geç (`command 176`, `param2 4`, `param3 2`), sonra arm et (`command 400`) |
| Komut gönderildi ama hiçbir şey olmadı | PX4 yeni başladığı için bağlantı ya da kontroller hazır değildi; komut onayı ROS 2'ye aktarılmadığı için fark edilmedi | `Ready To Fly` görüldükten sonra çalıştır; sonucu her zaman `vehicle_status`'tan doğrula |
| Gazebo kapanmıyor ya da yeni `make` hata veriyor | Eski PX4 veya Gazebo arkada açık kalmış | `pkill -f px4` ve `pkill -f "gz sim"`, sonra yeniden `make` |

## Kaynaklar

- [ROS 2 Humble – Ubuntu kurulumu](https://docs.ros.org/en/humble/Installation/Ubuntu-Install-Debs.html)
- [PX4 v1.14 – ROS 2 kullanıcı rehberi](https://docs.px4.io/v1.14/en/ros/ros2_comm.html)
- [PX4 v1.14 – uXRCE-DDS (PX4–ROS 2 ara katmanı)](https://docs.px4.io/v1.14/en/middleware/uxrce_dds.html)
- [QGroundControl – indirme ve kurulum](https://docs.qgroundcontrol.com/master/en/qgc-user-guide/getting_started/download_and_install.html)
