# GSR 七轴 MuJoCo 仿真

[场景入口](scene.xml) · [机器人模型](gsr.xml) · [ROCOS 启动配置](mujoco.yaml) · [型号参数](../hardware.yaml) · [腕部近景](../preview/mujoco_wrist.png)

| MuJoCo 外观 | 碰撞凸包 |
| --- | --- |
| ![GSR 白色漆面与七轴装配](../preview/mujoco_display.png) | ![GSR 八个连杆的碰撞凸包](../preview/mujoco_collision.png) |

两图均由 MuJoCo 渲染，采用 `display` 关键帧和同名相机。默认启动为直立零位。关键帧仅用于仿真查看，不代表实机推荐姿态。

## 加载方式

在资源仓库根目录运行。直接查看场景只需要 Python 的 `mujoco` 包和图形环境。

```bash
python -m mujoco.viewer --mjcf=config/robots/gsr/mjcf/scene.xml
```

使用 ROCOS 仿真器时，选择支持分项换算的 [rocos-mujoco v3，c6c0f14](https://github.com/rocos-sia/rocos-mujoco/commit/c6c0f14c0e033a9242aa6692a37bc078e64add12) 或兼容版本。旧版 `ac61082` 只读取 `cnt_per_unit`，会把当前配置的位置比例回退到 1。旧二进制需更新或重新构建。

```bash
rocos_mujoco_sim --config config/robots/gsr/mjcf/mujoco.yaml
```

- `mujoco.yaml` 相对自身引用 `scene.xml` 和 `../hardware.yaml`。默认可视化、持续运行、周期 1000 μs、共享内存 ID 0。无头构建需将部署副本的 `visualize` 设为 `false`，可用正数 `duration_sec` 限时运行。
- 确保仿真实例与其他主站分开使用共享内存。App 接入时通过 rocos-cfg 选择 MuJoCo 后端，匹配实例 ID、周期与型号。型号入口 [robot.yaml](../robot.yaml) 保留 ECM 默认值，仿真器启动文件与 App 的主站连接配置用途不同。
- 单独加载 `gsr.xml` 只包含机器人；地面、灯光和相机由 `scene.xml` 添加。`overview` 相机用于零位，`display` 和 `wrist` 用于展示姿态。

## 模型与限位

关节层次、位移、轴向、质量、质心和六项惯性来自 [GSR URDF](../robot.urdf)。模型有七个 hinge，七个位置执行器按关节顺序排列。固定的 `link_8` 与 `link_7` 同位，保留名义末端站点 `tcp`，不添加重复质量或几何。

| 关节 | 关节与目标范围（rad） |
| --- | --- |
| J1、J5、J6、J7 | −2.98 至 2.98 |
| J2 | −1.92 至 1.92 |
| J3 | −2.89 至 2.89 |
| J4 | −2.18 至 2.18 |

沿用 Talon 的 `implicitfast`、1 ms 步长和位置伺服初值 `kp=20000`、`kv=500`，未经 GSR 实机辨识。关节限位采用 MuJoCo 约束，控制输入按 `ctrlrange` 限幅。硬件的速度、加速度、jerk 和力矩上限未作为 MJCF 硬限制实施。

**力矩检查有超限。** 使用 Python MuJoCo 3.2.6 从零位经五次插值用 3 s 到达展示姿态，再保持 1 s，无额外前馈。峰值速度约 1.32 rad/s，J2、J4 的执行器峰值力矩分别约 37.98、31.95 N·m，均高于硬件配置的 30 N·m。展示姿态本身的 J2 静态重力偏置约为 31.10 N·m。此轨迹只用于检查模型，不可据此判断实机可执行性。ROCOS 的 CSP 路径另加前馈，反馈还包含外加广义力。

`ft_site` 位于 `link_7` 原点，`force_sensor` 和 `torque_sensor` 读取第七轴与父体之间的仿真反力和反力矩，包含末端本体作用。实际传感器安装参数和标定未提供。所测 ROCOS 版本识别第八个从站，仍向其力传感器 PDO 写零；查看仿真读数请使用 MuJoCo 的 `sensordata`。

## 碰撞与外观

- **碰撞组 3** 使用八个原 STL 的凸包。连杆掩码为 `contype=2, conaffinity=1`，地面为 `1, 2`。沿用 Talon 的环境接触策略，关闭连杆间自碰撞。凸包会填平局部凹槽。查看碰撞时关闭组 2、打开组 3 并显示凸包。
- **触地检查** 在零位和展示姿态均无接触。仅改变 J2，−1.75 rad 时无接触，−1.76 rad 时末端 `link_7` 触地。正向 1.86 rad 时无接触，1.87 rad 时 `link_5` 和 `link_6` 触地。以上为离散采样，关节限位范围内仍可能碰到环境。
- **视觉组 2** 的 24 个二进制网格按 GLB 材质拆分，保留局部几何、顶点法线及灯带 UV 和扩散纹理，不参与碰撞。MuJoCo 用颜色与高光近似 RAL 9003 哑光白、黑色密封圈、钢和钛色接口，未复刻 GLB 的 PBR 微法线。腕部 `link_6_led` 使用独立 `GSR_Status_LED`，默认 `emission=0`。场景关闭灯光投影以消除窄环上的阴影斑点。

## 复查与维护

已用 Python MuJoCo 3.2.6 回读、渲染、测试全部 14 个位置边界及地面接触。已用 rocos-mujoco 3.0.4-rc.1 和其随附 MuJoCo 3.4.0 运行 1 s 无头仿真，临时使用独立共享内存 ID 31257，确认 7 个驱动和 1 个力传感器加载。未连接实机或 App。

从仓库根目录执行以下检查。完整测试需 Python 3.10+、PyYAML、NumPy 和 MuJoCo。GLB 改动后先用不带 `--check` 的生成命令更新 [visual/](visual/)，若材质分区变化需同步 `gsr.xml` 的引用。

```bash
python scripts/generate_gsr_visuals.py --check
python -m unittest discover -s tests -p "test_gsr*.py" -v
```
