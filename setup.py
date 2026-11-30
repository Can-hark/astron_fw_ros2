from setuptools import find_packages, setup

package_name = 'astron_fw_ros2'

setup(
    name=package_name,
    version='0.0.0',
    packages=find_packages(exclude=['test']),
    data_files=[
        ('share/ament_index/resource_index/packages',
            ['resource/' + package_name]),
        ('share/' + package_name, ['package.xml']),
    ],
    install_requires=['setuptools'],
    zip_safe=True,
    maintainer='can',
    maintainer_email='can@todo.todo',
    description='TODO: Package description',
    license='TODO: License declaration',
    extras_require={
        'test': [
            'pytest',
        ],
    },
    entry_points={
                        'console_scripts': [
            'telemetry_node = astron_fw_ros2.telemetry_node:main',
            'takeoff_node = astron_fw_ros2.takeoff_node:main',
            'health_node = astron_fw_ros2.health_node:main',
            'mission_node = astron_fw_ros2.mission_node:main',
        ],
    },
)
