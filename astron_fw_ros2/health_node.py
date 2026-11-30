import json
import math
import rclpy
from rclpy.node import Node
from rclpy.qos import QoSProfile, ReliabilityPolicy, HistoryPolicy, DurabilityPolicy
from px4_msgs.msg import VehicleGlobalPosition
from std_msgs.msg import String

# Sinir degerleri
MAX_AGE_S = 2.0          # telemetri en fazla kac saniye eski olabilir
ALT_MIN_M = -10.0        # irtifa alt siniri
ALT_MAX_M = 500.0        # irtifa ust siniri
SPEED_MAX_MPS = 40.0     # yer hizi ust siniri
CROSS_TOL_M = 5.0        # iki irtifa kaynagi arasindaki farkin izin verilen kaymasi


class HealthNode(Node):
    def __init__(self):
        super().__init__('health_node')

        qos_px4 = QoSProfile(
            reliability=ReliabilityPolicy.BEST_EFFORT,
            durability=DurabilityPolicy.TRANSIENT_LOCAL,
            history=HistoryPolicy.KEEP_LAST,
            depth=1,
        )

        self.telemetry = None
        self.telemetry_time = None
        self.global_alt = None
        self.alt_offset = None

        # Subscriber'lar: bizim topic'imiz + PX4'ten bagimsiz bir kaynak
        self.create_subscription(
            String, '/astron/telemetry', self.telemetry_callback, 10)
        self.create_subscription(
            VehicleGlobalPosition, '/fmu/out/vehicle_global_position',
            self.global_callback, qos_px4)

        # Publisher: saglik sonucunu yayinla
        self.health_pub = self.create_publisher(String, '/astron/health', 10)

        self.create_timer(1.0, self.check)

    def telemetry_callback(self, msg):
        self.telemetry = json.loads(msg.data)
        self.telemetry_time = self.get_clock().now()

    def global_callback(self, msg):
        self.global_alt = float(msg.alt)

    def check(self):
        problems = []

        # 1) Tazelik
        if self.telemetry_time is None:
            problems.append('telemetri hic gelmedi')
        else:
            age = (self.get_clock().now() - self.telemetry_time).nanoseconds / 1e9
            if age > MAX_AGE_S:
                problems.append(f'telemetri eski ({age:.1f} s)')

        if self.telemetry is not None:
            alt = self.telemetry['altitude_m']
            speed = self.telemetry['ground_speed_mps']

            # 2) Makul aralik
            if math.isnan(alt) or not (ALT_MIN_M <= alt <= ALT_MAX_M):
                problems.append(f'irtifa aralik disi ({alt})')
            if math.isnan(speed) or not (0.0 <= speed <= SPEED_MAX_MPS):
                problems.append(f'hiz aralik disi ({speed})')

            # 3) Capraz kontrol: (deniz seviyesi irtifasi - kalkis noktasi irtifasi) sabit kalmali
            if self.global_alt is not None and not math.isnan(alt):
                offset = self.global_alt - alt
                if self.alt_offset is None:
                    self.alt_offset = offset
                    self.get_logger().info(f'Capraz kontrol referansi: {offset:.1f} m')
                elif abs(offset - self.alt_offset) > CROSS_TOL_M:
                    problems.append(
                        f'irtifa kaynaklari uyusmuyor (kayma {offset - self.alt_offset:.1f} m)')

        healthy = len(problems) == 0
        out = String()
        out.data = json.dumps({'healthy': healthy, 'problems': problems})
        self.health_pub.publish(out)

        if healthy:
            self.get_logger().info('Saglikli')
        else:
            self.get_logger().warn('SORUN: ' + '; '.join(problems))


def main(args=None):
    rclpy.init(args=args)
    node = HealthNode()
    rclpy.spin(node)
    node.destroy_node()
    rclpy.shutdown()


if __name__ == '__main__':
    main()
