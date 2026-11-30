import rclpy
from rclpy.node import Node
from rclpy.qos import QoSProfile, ReliabilityPolicy, HistoryPolicy, DurabilityPolicy
from px4_msgs.msg import VehicleCommand, VehicleStatus


class TakeoffNode(Node):
    def __init__(self):
        super().__init__('takeoff_node')

        qos_sub = QoSProfile(
            reliability=ReliabilityPolicy.BEST_EFFORT,
            durability=DurabilityPolicy.TRANSIENT_LOCAL,
            history=HistoryPolicy.KEEP_LAST,
            depth=1,
        )

        # Publisher: PX4'e komut gönder
        self.command_pub = self.create_publisher(
            VehicleCommand, '/fmu/in/vehicle_command', 10)

        # Subscriber: PX4'ün durumunu dinle
        self.create_subscription(
            VehicleStatus, '/fmu/out/vehicle_status', self.status_callback, qos_sub)

        self.status = None
        self.step = 'MOD_DEGISTIR'
        self.create_timer(0.5, self.loop)

    def status_callback(self, msg):
        self.status = msg

    def send_command(self, command, param1=0.0, param2=0.0, param3=0.0):
        msg = VehicleCommand()
        msg.timestamp = int(self.get_clock().now().nanoseconds / 1000)
        msg.command = command
        msg.param1 = param1
        msg.param2 = param2
        msg.param3 = param3
        msg.target_system = 1
        msg.target_component = 1
        msg.source_system = 1
        msg.source_component = 1
        msg.from_external = True
        self.command_pub.publish(msg)

    def loop(self):
        if self.status is None:
            self.get_logger().info('vehicle_status bekleniyor...')
            return

        nav = self.status.nav_state
        arming = self.status.arming_state

        if self.step == 'MOD_DEGISTIR':
            if arming == VehicleStatus.ARMING_STATE_ARMED:
                self.get_logger().warn('Ucak zaten arm edilmis (havada olabilir). Islem yapilmiyor.')
                self.step = 'BITTI'
            elif nav == VehicleStatus.NAVIGATION_STATE_AUTO_TAKEOFF:
                self.get_logger().info('Takeoff modunda. Arm ediliyor...')
                self.step = 'ARM'
            else:
                self.get_logger().info(f'Takeoff moduna geciliyor (simdiki nav_state={nav})')
                self.send_command(VehicleCommand.VEHICLE_CMD_DO_SET_MODE, 1.0, 4.0, 2.0)

        elif self.step == 'ARM':
            if arming == VehicleStatus.ARMING_STATE_ARMED:
                self.get_logger().info('Arm edildi. Kalkis basladi.')
                self.step = 'BITTI'
            else:
                self.send_command(VehicleCommand.VEHICLE_CMD_COMPONENT_ARM_DISARM, 1.0)

        elif self.step == 'BITTI':
            self.get_logger().info(f'Izleniyor: nav_state={nav} arming_state={arming}')


def main(args=None):
    rclpy.init(args=args)
    node = TakeoffNode()
    rclpy.spin(node)
    node.destroy_node()
    rclpy.shutdown()


if __name__ == '__main__':
    main()
