from setuptools import setup

package_name = "perception_node_py"

setup(
    name=package_name,
    version="0.1.0",
    packages=[package_name],
    data_files=[
        ("share/ament_index/resource_index/packages", ["resource/" + package_name]),
        ("share/" + package_name, ["package.xml"]),
        # Optional folders (create them if you want to use them)
        # ("share/" + package_name + "/launch", ["launch/perception.launch.py"]),
        # ("share/" + package_name + "/config", ["config/perception.yaml"]),
    ],
    install_requires=["setuptools"],
    zip_safe=True,
    maintainer="Roger Seeberger",
    maintainer_email="seeberger.robotics@gmail.com",
    description="ROS2 perception node in Python (CV/ML-ready) publishing Detection2DArray + debug image",
    license="Apache-2.0",
    tests_require=["pytest"],
    entry_points={
        "console_scripts": [
            "perception_node = perception_node_py.perception_node:main",
        ],
    },
)