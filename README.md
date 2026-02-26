# ROS2 Perception Node (Python) — CV/ML-ready building block

**DE:** Ein ROS2-Perception-Node in Python: subscribed auf ein Kamera-Topic, führt eine einfache CV-Pipeline aus und publiziert standardisierte Detections + ein Debug-Overlay.  
**EN:** A ROS2 perception node in Python: subscribes to a camera topic, runs a simple CV pipeline, and publishes standard detections + a debug overlay.

<p>
  <strong>Author / Autor:</strong> Roger Seeberger (Swissbot)<br>
  <img src="docs/author_icon.png" alt="Author icon" width="64" />
</p>

---
## What this project is meant to show (portfolio scope)

- **ROS2 basics done right:** workspace, build (`colcon`), sourcing, topics, parameters
- **Perception as a reusable robot building block:** `Image -> Detection2DArray + debug image`
- **Debuggability:** reproducible demo with 3 terminals, easy “does nothing?” checks
- **Real-world pragmatism:** camera pipelines differ (RGB/BGR/encoding quirks), node provides safety switches (`swap_rb`, `force_input_as`)

> This repo intentionally uses a lightweight baseline detector (contours on edges).  
> The point is the **ROS integration pattern** — swapping in a real ML model later is straightforward.

---

## Outputs (topics)

- **Subscribes:** `/image` (`sensor_msgs/Image`) — configurable via `image_topic`
- **Publishes:**
  - `/detections` (`vision_msgs/Detection2DArray`)
  - `/debug_image` (`sensor_msgs/Image`) — overlay of bounding boxes (optional)

---

## Requirements

- Ubuntu 24.04
- ROS 2 **Jazzy** (ros-base is enough)
- Packages:
  - `cv_bridge`
  - `vision_msgs`
  - `image_tools` (demo publisher + viewer)

---

## Install ROS dependencies (Ubuntu 24.04 / Jazzy)

If ROS 2 Jazzy is already installed, you can skip to “Build”.

Install the basic tools + deps:

```bash
sudo apt update
sudo apt install -y python3-colcon-common-extensions python3-rosdep
sudo apt install -y ros-jazzy-cv-bridge ros-jazzy-vision-msgs ros-jazzy-image-tools
```

Initialize rosdep (one-time):

```bash
sudo rosdep init 2>/dev/null || true
rosdep update
```

---

## Build (colcon)

```bash
cd ~/Projects/git_roger/ros2-perception-node-py/ros2_ws
source /opt/ros/jazzy/setup.bash

# optional: install missing deps for your workspace
rosdep install --from-paths src -y --ignore-src

colcon build --symlink-install
source install/setup.bash
```

Sanity check:

```bash
ros2 pkg list | grep perception
```

---
---

## Demo (Beginner-friendly, exactly 3 terminals)

Goal:
- Terminal 1 publishes camera frames to `/image`
- Terminal 2 runs the perception node (subscribes `/image`, publishes `/debug_image` + `/detections`)
- Terminal 3 displays `/debug_image`

> **Beginner pitfall:** every terminal is its own environment.  
> Always source ROS (and the workspace for your package) in **each** terminal.

### Step 0 — stop old processes (optional)

If you previously started camera/viewer nodes, stop them first:

```bash
pkill -f cam2image || true
pkill -f showimage || true
pkill -f perception_node || true
sudo fuser -k /dev/video0 || true
```

---

### Terminal 1 — Camera publisher (`/image`)

Open **Terminal 1** and run:

```bash
unset ROS_DOMAIN_ID
unset RMW_IMPLEMENTATION
source /opt/ros/jazzy/setup.bash

ros2 run image_tools cam2image --ros-args -r image:=/image
```

If the camera is busy: re-run the kill line from Step 0.

---

### Terminal 2 — Perception node

Open **Terminal 2** and run:

```bash
unset ROS_DOMAIN_ID
unset RMW_IMPLEMENTATION
source /opt/ros/jazzy/setup.bash

cd ~/Projects/git_roger/ros2-perception-node-py/ros2_ws
source install/setup.bash

ros2 run perception_node_py perception_node
```

---

### Terminal 3 — Viewer (`/debug_image`)

Open **Terminal 3** and run:

```bash
unset ROS_DOMAIN_ID
unset RMW_IMPLEMENTATION
source /opt/ros/jazzy/setup.bash

ros2 run image_tools showimage --ros-args -r image:=/debug_image
```

---

## If colors look wrong (RGB/BGR issue)

Different cameras/drivers/tools sometimes publish images with an encoding that does not match the actual byte order (or viewers interpret it differently).  
This repo provides safety switches to handle that.

Try this in **Terminal 2** (perception node):

```bash
ros2 run perception_node_py perception_node --ros-args -p swap_rb:=true
```

If you want to force a specific interpretation:

```bash
# treat input as RGB regardless of msg.encoding:
ros2 run perception_node_py perception_node --ros-args -p force_input_as:=rgb8

# treat input as BGR regardless of msg.encoding:
ros2 run perception_node_py perception_node --ros-args -p force_input_as:=bgr8
```

> In practice, **camera pipelines differ** (USB UVC vs CSI vs RealSense vs GStreamer).  
> The above parameters exist because this is a real-world issue, not a “toy” bug.

---

## Quick checks (when something “does nothing”)

List relevant topics:

```bash
ros2 topic list | egrep '^/image$|^/debug_image$|^/detections$'
```

Check that `/image` has a publisher and the node is subscribed:

```bash
ros2 topic info /image -v | sed -n '1,60p'
```

Check that `/debug_image` is published by the node and subscribed by the viewer:

```bash
ros2 topic info /debug_image -v | sed -n '1,60p'
```

Check rate:

```bash
ros2 topic hz /image
```

---

## Parameters

- `image_topic` (string, default: `/image`)
- `publish_debug` (bool, default: `true`)
- `min_area` (int, default: `250`)
- `min_score` (float, default: `0.30`)
- `swap_rb` (bool, default: `false`) — swap red/blue channels
- `force_input_as` (string, default: `""`) — `rgb8|bgr8|mono8` (empty = auto)
- `debug_encoding` (string, default: `bgr8`) — `bgr8|rgb8`

Example:

```bash
ros2 run perception_node_py perception_node --ros-args \
  -p image_topic:=/image \
  -p min_area:=400 \
  -p min_score:=0.40 \
  -p swap_rb:=true
```

---

## License

Apache-2.0 (add `LICENSE` file if not present).