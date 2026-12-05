# ROS 2 基础练习

配合 RT 视觉组 《ROS 2 基础》 使用。四题共用一个工作空间，各自从下列起点复跑。实验产物放在 `runs/`，提交的配置、代码和验收摘要按题号整理。

## 从干净工作空间开始

使用 WSL Ubuntu 24.04、ROS 2 Jazzy 和系统 Python。先退出上一课的 Python 虚拟环境。在个人 Fork 中建立工作分支，以下命令均从仓库根目录开始。

```bash
source /opt/ros/jazzy/setup.bash
rosdep install --from-paths ros2_ws/src --ignore-src -r -y
cd ros2_ws
colcon build --symlink-install
cd ..
source ros2_ws/install/setup.bash

ros2 launch ball_vision ball_pipeline.launch.py video:="$PWD/assets/clip_a.mp4"
```

缺少工具时可用 APT 安装 `python3-rosdep` 和 `python3-colcon-common-extensions`。首次使用 rosdep 时先运行 `sudo rosdep init`，再运行 `rosdep update --rosdistro jazzy`。图形巡检可用 `ros-jazzy-rqt-graph` 和 `ros-jazzy-rqt-image-view`。每个新终端先加载本工作空间的 `install/setup.bash`。如果与别的实验互相发现，给本实验所有终端使用相同、独立的 `ROS_DOMAIN_ID`，结束一题后停止本题节点再开下一题。

## 任务一　替换视觉链路的输入源

上面的启动入口已经提供视频模式。预置录包为 `assets/reference_bag`，其中包含片段 A 的原图和参考检测结果。用 `ros2 bag info assets/reference_bag` 查看话题。回放只提供原图，重新生成的检测结果另录成一个 MCAP 包，可用下列脚本核对。

```bash
python3 ros2_ws/scripts/compare_replay.py assets/reference_bag runs/replay_results
```

接口约定为 `/camera/image_raw` 的 `sensor_msgs/msg/Image` 和 `/ball/detection` 的 `vision_msgs/msg/Detection2DArray`，供图和检测结果使用同一份源图时间戳与坐标系名。回放的历史时间戳仍用于配对，回放模式可通过预览节点的 `use_live_age` 参数关闭实时年龄判定。

片段 A 从 0 数帧，验收帧为 80、94、104。三帧分别对应球可见、完全出画、重新入画。视频顺序播放时可降低 `fps` 观察，录包可降低回放倍率。第 94 帧仍应有对应检测消息，且 `detections` 为空。实际证据以检测消息为准。

## 任务二　参数配置错误的检测与诊断

基线阈值为 `minimum_fill: 0.58`，使用包内 `config/debug.yaml`。从以下入口加载指定文件：

```bash
ros2 launch ball_vision ball_pipeline.launch.py video:="$PWD/assets/clip_a.mp4" config:="$PWD/cases/params/explicit_default.yaml"
```

`cases/params/` 提供显式合法值、节点名错配、类型错误三份验收输入。比赛与调试配置的区分、校验与入口由你实现。运行时验证用片段 A 第 80 帧，把调试阈值从 `0.58` 改成浮点数 `1.0`，核对改动前后该帧的检测行为。

## 任务三　保存训练快照与复查录像

启动时暂停供图，可先验证没有图像的情况。预览节点已接好标注图像缓存，预期服务为 `/preview/save_snapshot`，类型为 `std_srvs/srv/Trigger`。

```bash
ros2 launch ball_vision ball_pipeline.launch.py video:="$PWD/assets/clip_a.mp4" paused:=true snapshot_input:=true review:=true
```

需要生成画面时将 `/video_source` 的 `paused` 改为 `false`。快照放在 `runs/snapshots/`，成功应答应报告保存路径。动作的两个起始用例：

```bash
ros2 run ball_vision review_client "$PWD/assets/reference_bag" --start-frame 75 --frame-count 30
ros2 run ball_vision review_client "$PWD/assets/reference_bag" --start-frame 15 --frame-count 90 --cancel-after 0.5
```

动作帧号从 0 开始。两次终态分别应为 `SUCCEEDED` 和 `CANCELED`，取消时的统计只覆盖已经处理的帧。

## 任务四　验证预览实时性与复盘完整性

运行基线前停止其他视觉链路。基线为图像订阅深度 1、Best Effort，节点内部按到达顺序保留最多 10 个待处理帧。输入为 30 FPS，实际处理不足 50 ms 时补足到 50 ms。

```bash
python3 ros2_ws/scripts/benchmark.py assets/clip_a.mp4 runs/task04_a_fifo --policy fifo --valid-age-ms 100
```

工具等待录包发现原图和检测两个话题后才启动供图。每次运行用一个新目录。选用最新待处理帧方案时，补齐节点内部策略，并用同一工具的 `--policy latest` 测量。两组的输入、负载、QoS 和有效期限一致。片段 B 复验沿用在 A 上选定的设置，按题面保留失败结果。

`summary.csv` 汇总源端发布、处理、跳过、有效结果、年龄 P95、原图入包和缺录数量。`missing_raw.csv` 列出具体缺录源帧；`launch.log` 留有实际队列设置与预览状态。帧龄 P95 仅按预览收到的结果计算。暂停恢复用循环播放的链路单独观察，暂停两个实时时钟秒，并核对 `STALE`、`STREAM_LOST` 和新结果恢复。

## 素材与提交

[素材说明与来源](assets/README.md)列出两段输入、验收帧和录包构成。不要提交 `build/`、`install/`、`log/` 或运行时生成的录包。可用 [测量记录表](submission/task04-metrics.csv)填写 A 的两组和 B 的复验。修改个人 README，列出你提交的四题入口和复跑参数。

节点框架源于 RT 视觉组 [篮球检测 ROS 2 示范](https://github.com/Ecrypted-Data/rt-basketball-output-lab/tree/bf48abf5de2e0d5f32d2bb0fd86c30b7080580d9/ros2_ws)。本仓库使用另两段录像和相应的起始配置。

## 第 8 章验收记录

本次在原生 Ubuntu 26.04、ROS 2 Lyrical 与系统 Python 3.14 实跑。与题面 WSL Ubuntu 24.04／Jazzy 的差异在此登记。两个包均从空构建目录构建成功。验收方可在 Jazzy 按上文安装依赖和构建。以下命令均在仓库根目录执行，建议为本作业选择空闲的 `ROS_DOMAIN_ID`。

### 任务一 · 同一检测节点换源

```bash
ros2 launch ball_vision ball_pipeline.launch.py input:=video video:="$PWD/assets/clip_a.mp4" loop:=false
# 停止上面的视频模式后，启动录包模式。另开终端先启动检测话题录制。
ros2 bag record -s mcap -o runs/replay_results --topics /ball/detection
ros2 launch ball_vision ball_pipeline.launch.py input:=bag bag:="$PWD/assets/reference_bag" bag_rate:=0.5
python3 ros2_ws/scripts/compare_replay.py assets/reference_bag runs/replay_results
# 自动跑两种模式并重做题面三帧证据，使用新的输出目录。
python3 ros2_ws/scripts/verify_exercises.py 1 runs/check-task01
```

两路共用 `/camera/image_raw`、`sensor_msgs/msg/Image` 和 `/ball/detection`、`vision_msgs/msg/Detection2DArray`。实测两路均只有一个图像发布者，分别为 `video_source` 和 `rosbag2_player`。检测数组继承源图 header。在录像模式用供图时刻，在回放模式用 MCAP 中原有的采集时间戳。回放过滤为原图话题，检测结果单独录制。历史时间戳仍用于配对，预览关闭实时帧龄判定。

116 个原图时间戳全部配对，原包和新包各 0 个未配对，无空与非空不一致，框坐标和宽高最大差均为 0 px。指定帧 80、94、104 的检测数是 1、0、1，第 94 帧保留带源时间戳的空数组。见 [换源证据](submission/task01/)。

### 任务二 · 配置预检与动态改参

```bash
ros2 launch ball_vision ball_pipeline.launch.py mode:=competition   config:="$PWD/ros2_ws/src/ball_vision/config/competition.yaml" video:="$PWD/assets/clip_a.mp4"
# 另开一次调试模式。未传 config 时检测参数使用节点默认值。
ros2 launch ball_vision ball_pipeline.launch.py mode:=debug video:="$PWD/assets/clip_a.mp4"
ros2 param get /detector minimum_fill
ros2 param set /detector minimum_fill 1.0
python3 ros2_ws/scripts/verify_exercises.py 2 runs/check-task02
```

比赛模式必须传显式配置，检查节点名和 `minimum_fill` 的浮点类型及范围后才创建节点。错节点名和整数两例都在启动检测链路之前退出，合法浮点 0.58 正常生效。调试模式可用节点默认 0.58，显式文件见 `config/debug.yaml`，有错误的显式文件会报原因，不默默退回默认。循环视频的同一片段帧 80 对应日志帧 80 和 196。通过各次源时间戳关联预览记录，在同一进程把 0.58 改成浮点数 1.0 后，检测数从 1 变为 0。见 [配置和改参证据](submission/task02/)。

### 任务三 · 快照服务和复查动作

```bash
ros2 launch ball_vision ball_pipeline.launch.py video:="$PWD/assets/clip_a.mp4"   paused:=true snapshot_input:=true review:=true
ros2 service call /preview/save_snapshot std_srvs/srv/Trigger '{}'
ros2 param set /video_source paused false
# 有带绿圈的标注画面时调用同一服务
ros2 service call /preview/save_snapshot std_srvs/srv/Trigger '{}'
ros2 run ball_vision review_client "$PWD/assets/reference_bag" --start-frame 75 --frame-count 30
ros2 run ball_vision review_client "$PWD/assets/reference_bag" --start-frame 15 --frame-count 90 --cancel-after 0.5
python3 ros2_ws/scripts/verify_exercises.py 3 runs/check-task03
```

快照是一次短请求，服务立即返回失败原因或实际 PNG 路径。录像复查跨帧耗时，动作用于反馈进度、取消及接收最终统计。实测无帧返回失败，有帧保存带圈 PNG。75 起处理 30 帧，检出 6 帧，终态 `SUCCEEDED`。15 起取消的实测终态 `CANCELED`，返回已处理 24 帧和 0 检出。见 [服务和动作记录](submission/task03/)。

### 任务四 · 实时预览与原图复盘

```bash
python3 ros2_ws/scripts/benchmark.py assets/clip_a.mp4 runs/check-a-fifo --policy fifo --valid-age-ms 100
python3 ros2_ws/scripts/benchmark.py assets/clip_a.mp4 runs/check-a-latest --policy latest --valid-age-ms 100
python3 ros2_ws/scripts/benchmark.py assets/clip_b.mp4 runs/check-b-latest --policy latest --valid-age-ms 100
python3 ros2_ws/scripts/verify_exercises.py 4 runs/check-pause
```

场边队友以 100 ms 内到达的结果判断当前画面是否检出。三组均为 30 FPS，单帧处理至少 50 ms，Best Effort、订阅深度 1。A 的 FIFO 待处理队列上限为 10，latest 在应用队列只保留一个待处理帧，正在处理的帧继续运行。A 的 FIFO 有效 1/86、P95 为 453.28 ms。latest 有效 78/78、P95 为 82.98 ms，选择 latest。B 保持同设置，有效 68/68、P95 为 82.91 ms，支持这一选择。latest 对 A、B 分别跳过 38、33 张，独立录包依然保全原图 116/116 和 101/101，均为 0 缺录。这个结论适用于当前负载、主机与两段素材。暂停约 2 秒时依次出现 `STALE` 和 `STREAM_LOST`，恢复后重新收到 `NO_DETECTION`。结果收到时在有效期内，继续静置超过期限后仍会变为 `STALE`。

[测量汇总](submission/task04-metrics.csv)和[逐帧与暂停证据](submission/task04/)都保留了实际数值。源端与入包原图按 header 时间戳交集统计，缺录列表各组为空。P95 由预览实际收到的结果按最近秩计算。

## 第 9 章 · 感知链路复盘

第 9 章正文以方法和案例为主，课末转入大任务。本笔记把它的时间对齐和降级要求应用到第 8 章的链路。

- **观测契约。** 2D 检测输出保存源图 `stamp` 和 `frame_id`，匹配不到球时交付同一时间戳的空数组。若下游要用米制球位置，需要先用经过标定的几何或深度观测求 3D 点，再用图像采集时刻查 tf2。相机相对车体的外参是静态关系，车体对里程计坐标系的位姿随时间变化。另记录处理延迟，供预览筛除过期结果。
- **质量与降级。** `MEASURED` 表示有有效观测，`PREDICTED` 只在经验证的短缺测范围内使用并附预测年龄，超时、TF查不到或输入中断时标记 `INVALID`。第 8 章帧 94 是已收到一帧但没有球，暂停后的 `STREAM_LOST` 才是结果流中断。颜色和神经网络同用一台相机时，两路都受相机断流和强遮挡影响。要验证冗余，需单独注入这一共因故障。
- **时间偏差小实验。** `python3 submission/chapter09-tf2-check.py` 用 ROS 2 tf2 缓存做可复跑的合成检查，代表车体沿里程计 x 轴以 1.5 m/s 匀速平移，相机外参固定，姿态保持不变。保持同一时刻的相机点，只改变查询的动态位姿时间。0、40、80、120 ms 偏移使位置误差分别为 0、0.06、0.12、0.18 m。240 ms 超出缓存给出 `INVALID`，取最新位姿的误差为 0.30 m。结果见 [tf2 读数](submission/chapter09-tf2-check.txt)，这是受控合成结果，实际机器人仍需独立测量复核。
- **工程取舍。** 先用单路基线保存可复跑的原图、检测、坐标变换与独立参考。新增传感器时按同素材关掉该路做消融，并单独注入延时、假阳性和断流。第 8 章的证据支持把预览可丢帧的队列放在检测执行层，同时直录源图以便离线复盘。未来融合是否改善实际测距，需要在对应工况上另测误差、时效与降级是否可靠。
