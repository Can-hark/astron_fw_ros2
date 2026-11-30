import json  # YENI
import rclpy
from rclpy.node import Node
from rclpy.qos import QoSProfile, ReliabilityPolicy, HistoryPolicy, DurabilityPolicy
from px4_msgs.msg import VehicleStatus, VehicleLocalPosition
from std_msgs.msg import String  # YENI


class TelemetryNode(Node):
    def __init__(self):
        super().__init__('telemetry_node')

        qos = QoSProfile(
            reliability=ReliabilityPolicy.BEST_EFFORT,
            durability=DurabilityPolicy.TRANSIENT_LOCAL,
            history=HistoryPolicy.KEEP_LAST,
            depth=1,
        )

        self.status = None
        self.position = None

        self.create_subscription(
            VehicleStatus, '/fmu/out/vehicle_status', self.status_callback, qos)
        self.create_subscription(
            VehicleLocalPosition, '/fmu/out/vehicle_local_position', self.position_callback, qos)

        # Publisher: özeti bizim topic'imize yaz
        self.summary_pub = self.create_publisher(String, '/astron/telemetry', 10)  # YENI

        self.create_timer(1.0, self.print_summary)

    def status_callback(self, msg):
        self.status = msg

    def position_callback(self, msg):
        self.position = msg

    def print_summary(self):
        if self.status is None or self.position is None:
            self.get_logger().info('Telemetri bekleniyor...')
            return

        altitude = -self.position.z
        ground_speed = (self.position.vx ** 2 + self.position.vy ** 2) ** 0.5

        self.get_logger().info(
            f'nav_state={self.status.nav_state} '
            f'arming_state={self.status.arming_state} '
            f'irtifa={altitude:.1f} m '
            f'yer_hizi={ground_speed:.1f} m/s'
        )

        # Özeti JSON metnine çevir ve yayınla
        summary = {                                          # YENI
            'nav_state': int(self.status.nav_state),         # YENI
            'arming_state': int(self.status.arming_state),   # YENI
            'altitude_m': round(float(altitude), 2),         # YENI
            'ground_speed_mps': round(float(ground_speed), 2),  # YENI
            'stamp_us': int(self.position.timestamp),        # YENI
        }                                                    # YENI
        out = String()                                       # YENI
        out.data = json.dumps(summary)                       # YENI
        self.summary_pub.publish(out)                        # YENI


def main(args=None):
    rclpy.init(args=args)
    node = TelemetryNode()
    rclpy.spin(node)
    node.destroy_node()
    rclpy.shutdown()


if __name__ == '__main__':
    main()
