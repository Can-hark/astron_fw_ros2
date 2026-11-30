import json
import math
import rclpy
from rclpy.node import Node
from rclpy.qos import QoSProfile, ReliabilityPolicy, HistoryPolicy, DurabilityPolicy
from px4_msgs.msg import VehicleCommand, VehicleStatus, VehicleLocalPosition
from std_msgs.msg import String

# Gorev ayarlari
TARGET_NORTH_M = 300.0      # hedef: kalkis noktasinin kac m kuzeyi
TARGET_EAST_M = 0.0         # hedef: kalkis noktasinin kac m dogusu
TARGET_ALT_M = 50.0         # hedef irtifa (kalkis noktasina gore)
ARRIVE_RADIUS_M = 150.0     # hedefe bu mesafeden yakinsa "vardi" say
LOITER_TIME_S = 20.0        # hedefte kac saniye beklesin
TAKEOFF_DONE_ALT_M = 25.0   # kalkis bu irtifada bitmis sayilir
HEALTH_BAD_LIMIT_S = 3.0    # saglik bu kadar sure bozuk kalirsa eve don

M_PER_DEG = 111320.0        # 1 derece enlem yaklasik kac metre


class MissionNode(Node):
    def __init__(self):
        super().__init__('mission_node')

        qos_px4 = QoSProfile(
            reliability=ReliabilityPolicy.BEST_EFFORT,
            durability=DurabilityPolicy.TRANSIENT_LOCAL,
            history=HistoryPolicy.KEEP_LAST,
            depth=1,
        )

        # Publisher: PX4'e komut
        self.command_pub = self.create_publisher(
            VehicleCommand, '/fmu/in/vehicle_command', 10)

        # Subscriber'lar: PX4 durumu, konum, bizim saglik topic'imiz
        self.create_subscription(
            VehicleStatus, '/fmu/out/vehicle_status', self.status_cb, qos_px4)
        self.create_subscription(
            VehicleLocalPosition, '/fmu/out/vehicle_local_position', self.position_cb, qos_px4)
        self.create_subscription(
            String, '/astron/health', self.health_cb, 10)

        self.status = None
        self.position = None
        self.healthy = None
        self.health_bad_since = None
        self.target = None
        self.step = 'HAZIRLIK'
        self.step_time = self.get_clock().now()
        self.sent_count = 0

        self.create_timer(0.5, self.loop)

    # ---------- Callback'ler ----------
    def status_cb(self, msg):
        self.status = msg

    def position_cb(self, msg):
        self.position = msg

    def health_cb(self, msg):
        data = json.loads(msg.data)
        self.healthy = data['healthy']
        if self.healthy:
            self.health_bad_since = None
        elif self.health_bad_since is None:
            self.health_bad_since = self.get_clock().now()
            self.get_logger().warn('Saglik bozuldu: ' + '; '.join(data['problems']))

    # ---------- Yardimci fonksiyonlar ----------
    def set_step(self, step):
        self.get_logger().info(f'ASAMA: {self.step} -> {step}')
        self.step = step
        self.step_time = self.get_clock().now()
        self.sent_count = 0

    def seconds_in_step(self):
        return (self.get_clock().now() - self.step_time).nanoseconds / 1e9

    def health_bad_too_long(self):
        if self.health_bad_since is None:
            return False
        bad_s = (self.get_clock().now() - self.health_bad_since).nanoseconds / 1e9
        return bad_s > HEALTH_BAD_LIMIT_S

    def distance_to_target(self):
        return math.hypot(self.position.x - TARGET_NORTH_M, self.position.y - TARGET_EAST_M)

    def compute_target(self):
        lat0 = self.position.ref_lat
        lon0 = self.position.ref_lon
        alt0 = self.position.ref_alt
        lat = lat0 + TARGET_NORTH_M / M_PER_DEG
        lon = lon0 + TARGET_EAST_M / (M_PER_DEG * math.cos(math.radians(lat0)))
        alt = alt0 + TARGET_ALT_M
        return lat, lon, alt

    def send_command(self, command, p1=0.0, p2=0.0, p3=0.0, p4=0.0, p5=0.0, p6=0.0, p7=0.0):
        msg = VehicleCommand()
        msg.timestamp = int(self.get_clock().now().nanoseconds / 1000)
        msg.command = command
        msg.param1 = float(p1)
        msg.param2 = float(p2)
        msg.param3 = float(p3)
        msg.param4 = float(p4)
        msg.param5 = float(p5)
        msg.param6 = float(p6)
        msg.param7 = float(p7)
        msg.target_system = 1
        msg.target_component = 1
        msg.source_system = 1
        msg.source_component = 1
        msg.from_external = True
        self.command_pub.publish(msg)

    # ---------- Ana dongu (her 0.5 s) ----------
    def loop(self):
        if self.status is None or self.position is None or self.healthy is None:
            self.get_logger().info(
                'Veri bekleniyor (vehicle_status, vehicle_local_position, /astron/health)...',
                throttle_duration_sec=2.0)
            return

        nav = self.status.nav_state
        armed = self.status.arming_state == VehicleStatus.ARMING_STATE_ARMED
        altitude = -self.position.z

        # Guvenlik 1: havadayken saglik uzun sure bozuksa eve don
        if self.step in ('KALKIS', 'HEDEFE_GIT', 'HEDEFTE_BEKLE') and self.health_bad_too_long():
            self.get_logger().error('Saglik bozuk kaldi -> EVE DONULUYOR')
            self.set_step('EVE_DON')

        # Guvenlik 2: PX4 kendisi RTL'ye gecerse haber ver (failsafe olabilir)
        if self.step in ('HEDEFE_GIT', 'HEDEFTE_BEKLE') and nav == VehicleStatus.NAVIGATION_STATE_AUTO_RTL:
            self.get_logger().warn('PX4 kendisi RTL moduna gecti (failsafe olabilir, QGC mesajlarina bak)')
            self.set_step('BITTI')

        if self.step == 'HAZIRLIK':
            if armed:
                self.get_logger().warn('Ucak zaten arm edilmis. Gorev baslatilmiyor.')
                self.set_step('BITTI')
            elif not self.status.pre_flight_checks_pass:
                self.get_logger().info('Ucus oncesi kontrol gecmedi (QGC acik mi?)', throttle_duration_sec=2.0)
            elif not self.healthy:
                self.get_logger().info('Saglik bekleniyor...', throttle_duration_sec=2.0)
            else:
                self.set_step('TAKEOFF_MODU')

        elif self.step == 'TAKEOFF_MODU':
            if nav == VehicleStatus.NAVIGATION_STATE_AUTO_TAKEOFF:
                self.set_step('ARM')
            else:
                self.send_command(VehicleCommand.VEHICLE_CMD_DO_SET_MODE, 1.0, 4.0, 2.0)

        elif self.step == 'ARM':
            if armed:
                self.set_step('KALKIS')
            elif self.seconds_in_step() > 10.0:
                self.get_logger().error('10 saniyede arm edilemedi. Gorev durdu.')
                self.set_step('BITTI')
            else:
                self.send_command(VehicleCommand.VEHICLE_CMD_COMPONENT_ARM_DISARM, 1.0)

        elif self.step == 'KALKIS':
            if not armed:
                self.get_logger().error('Kalkis sirasinda disarm oldu. Gorev durdu.')
                self.set_step('BITTI')
            elif altitude >= TAKEOFF_DONE_ALT_M and nav != VehicleStatus.NAVIGATION_STATE_AUTO_TAKEOFF:
                self.target = self.compute_target()
                lat, lon, alt = self.target
                self.get_logger().info(f'Hedef: enlem={lat:.6f} boylam={lon:.6f} irtifa(AMSL)={alt:.1f} m')
                self.set_step('HEDEFE_GIT')
            else:
                self.get_logger().info(f'Kalkis suruyor: irtifa={altitude:.1f} m', throttle_duration_sec=2.0)

        elif self.step == 'HEDEFE_GIT':
            if self.sent_count < 3:
                lat, lon, alt = self.target
                self.send_command(VehicleCommand.VEHICLE_CMD_DO_REPOSITION,
                                  p1=-1.0, p2=1.0, p4=float('nan'), p5=lat, p6=lon, p7=alt)
                self.sent_count += 1
            d = self.distance_to_target()
            self.get_logger().info(
                f'Hedefe gidiliyor: mesafe={d:.0f} m irtifa={altitude:.1f} m nav_state={nav}',
                throttle_duration_sec=2.0)
            if d < ARRIVE_RADIUS_M:
                self.set_step('HEDEFTE_BEKLE')

        elif self.step == 'HEDEFTE_BEKLE':
            remaining = LOITER_TIME_S - self.seconds_in_step()
            self.get_logger().info(
                f'Hedefte bekleniyor: kalan={remaining:.0f} s mesafe={self.distance_to_target():.0f} m',
                throttle_duration_sec=2.0)
            if remaining <= 0:
                self.set_step('EVE_DON')

        elif self.step == 'EVE_DON':
            if nav == VehicleStatus.NAVIGATION_STATE_AUTO_RTL:
                self.get_logger().info('RTL aktif, ucak eve donuyor.')
                self.set_step('BITTI')
            else:
                self.send_command(VehicleCommand.VEHICLE_CMD_NAV_RETURN_TO_LAUNCH)

        elif self.step == 'BITTI':
            home_d = math.hypot(self.position.x, self.position.y)
            self.get_logger().info(
                f'Izleniyor: nav_state={nav} irtifa={altitude:.1f} m eve_mesafe={home_d:.0f} m',
                throttle_duration_sec=5.0)


def main(args=None):
    rclpy.init(args=args)
    node = MissionNode()
    rclpy.spin(node)
    node.destroy_node()
    rclpy.shutdown()


if __name__ == '__main__':
    main()
