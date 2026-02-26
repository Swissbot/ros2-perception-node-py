from __future__ import annotations

from dataclasses import dataclass
from typing import List, Tuple

import cv2
import numpy as np

import rclpy
from rclpy.node import Node

from cv_bridge import CvBridge
from sensor_msgs.msg import Image
from vision_msgs.msg import Detection2DArray, Detection2D, ObjectHypothesisWithPose, BoundingBox2D


@dataclass
class Det:
    x: float
    y: float
    w: float
    h: float
    score: float
    label: str


class PerceptionNode(Node):
    def __init__(self):
        super().__init__("perception_node")

        # Params
        self.declare_parameter("image_topic", "/image")
        self.declare_parameter("publish_debug", True)
        self.declare_parameter("min_area", 250)
        self.declare_parameter("min_score", 0.30)

        # Debug / encoding robustness
        self.declare_parameter("log_encoding_once", True)
        self.declare_parameter("swap_rb", False)                # force swap R<->B regardless of encoding labels
        self.declare_parameter("debug_encoding", "bgr8")        # "bgr8" or "rgb8"
        self.declare_parameter("force_input_as", "")            # "", "bgr8", "rgb8", "mono8"

        image_topic = self.get_parameter("image_topic").value
        self.publish_debug = bool(self.get_parameter("publish_debug").value)
        self.log_encoding_once = bool(self.get_parameter("log_encoding_once").value)
        self.swap_rb = bool(self.get_parameter("swap_rb").value)
        self.debug_encoding = str(self.get_parameter("debug_encoding").value).lower()
        self.force_input_as = str(self.get_parameter("force_input_as").value).lower().strip()

        self._did_log_encoding = False
        self.bridge = CvBridge()

        self.sub = self.create_subscription(Image, image_topic, self.on_image, 10)
        self.pub_det = self.create_publisher(Detection2DArray, "/detections", 10)
        self.pub_dbg = self.create_publisher(Image, "/debug_image", 10) if self.publish_debug else None

        self.get_logger().info(
            f"PerceptionNode started. Subscribing: {image_topic} | "
            f"swap_rb={self.swap_rb} debug_encoding={self.debug_encoding} force_input_as={self.force_input_as or 'auto'}"
        )

    def on_image(self, msg: Image):
        if self.log_encoding_once and not self._did_log_encoding:
            self.get_logger().info(f"Incoming image encoding: '{msg.encoding}'")
            self._did_log_encoding = True

        frame_bgr = self._to_bgr(msg)

        dets, debug_bgr = self.detect_baseline(frame_bgr)

        # publish detections
        out = Detection2DArray()
        out.header = msg.header
        out.detections = [self.to_detection2d(d) for d in dets]
        self.pub_det.publish(out)

        # publish debug image
        if self.pub_dbg is not None:
            if self.debug_encoding == "rgb8":
                debug_rgb = cv2.cvtColor(debug_bgr, cv2.COLOR_BGR2RGB)
                dbg = self.bridge.cv2_to_imgmsg(debug_rgb, encoding="rgb8")
            else:
                dbg = self.bridge.cv2_to_imgmsg(debug_bgr, encoding="bgr8")
            dbg.header = msg.header
            self.pub_dbg.publish(dbg)

    def _to_bgr(self, msg: Image) -> np.ndarray:
        """
        Convert incoming ROS Image to OpenCV BGR.
        Handles cases where encoding labels are unreliable via params:
          - force_input_as: treat input as bgr8/rgb8/mono8 regardless of msg.encoding
          - swap_rb: always swap R<->B after conversion
        """
        # Always fetch raw pixels first
        frame = self.bridge.imgmsg_to_cv2(msg, desired_encoding="passthrough")

        # Forced interpretation (overrides msg.encoding)
        if self.force_input_as == "rgb8":
            frame_bgr = cv2.cvtColor(frame, cv2.COLOR_RGB2BGR)
        elif self.force_input_as == "bgr8":
            frame_bgr = frame
        elif self.force_input_as == "mono8":
            frame_bgr = cv2.cvtColor(frame, cv2.COLOR_GRAY2BGR)
        else:
            # Auto based on msg.encoding
            enc = (msg.encoding or "").lower()
            if enc.startswith("rgb"):
                frame_bgr = cv2.cvtColor(frame, cv2.COLOR_RGB2BGR)
            elif enc.startswith("bgr"):
                frame_bgr = frame
            elif enc.startswith("mono"):
                frame_bgr = cv2.cvtColor(frame, cv2.COLOR_GRAY2BGR)
            else:
                # fallback: let cv_bridge do its best
                frame_bgr = self.bridge.imgmsg_to_cv2(msg, desired_encoding="bgr8")

        if self.swap_rb:
            frame_bgr = frame_bgr[..., ::-1].copy()  # swap channels

        return frame_bgr

    def detect_baseline(self, frame_bgr: np.ndarray) -> Tuple[List[Det], np.ndarray]:
        min_area = int(self.get_parameter("min_area").value)
        min_score = float(self.get_parameter("min_score").value)

        h, w = frame_bgr.shape[:2]
        gray = cv2.cvtColor(frame_bgr, cv2.COLOR_BGR2GRAY)
        blur = cv2.GaussianBlur(gray, (5, 5), 0)
        edges = cv2.Canny(blur, 60, 140)

        contours, _ = cv2.findContours(edges, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)

        dets: List[Det] = []
        debug = frame_bgr.copy()

        for c in contours:
            area = cv2.contourArea(c)
            if area < min_area:
                continue
            x, y, bw, bh = cv2.boundingRect(c)

            score = float(min(1.0, area / (0.05 * w * h)))
            if score < min_score:
                continue

            dets.append(Det(x=x, y=y, w=bw, h=bh, score=score, label="object"))

            cv2.rectangle(debug, (x, y), (x + bw, y + bh), (0, 255, 0), 2)
            cv2.putText(
                debug,
                f"{score:.2f}",
                (x, max(0, y - 5)),
                cv2.FONT_HERSHEY_SIMPLEX,
                0.5,
                (0, 255, 0),
                1,
                cv2.LINE_AA,
            )

        return dets, debug

    def to_detection2d(self, d: Det) -> Detection2D:
        det = Detection2D()
        det.bbox = BoundingBox2D()
        det.bbox.center.position.x = float(d.x + d.w / 2.0)
        det.bbox.center.position.y = float(d.y + d.h / 2.0)
        det.bbox.size_x = float(d.w)
        det.bbox.size_y = float(d.h)

        hyp = ObjectHypothesisWithPose()
        hyp.hypothesis.class_id = d.label
        hyp.hypothesis.score = float(d.score)
        det.results.append(hyp)
        return det


def main():
    rclpy.init()
    node = PerceptionNode()
    try:
        rclpy.spin(node)
    finally:
        node.destroy_node()
        rclpy.shutdown()


if __name__ == "__main__":
    main()