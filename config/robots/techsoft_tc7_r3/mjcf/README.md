# TC7-R3 的 MuJoCo 模型

[完整场景](scene.xml) · [独立机械臂](techsoft_tc7_r3.xml) · [仿真器启动配置](mujoco.yaml) · [型号说明](../README.md)

| MuJoCo 视觉组 2 | 碰撞组 3 的凸包 |
| --- | --- |
| ![展示姿态](../preview/mujoco.png) | ![原始 STL 对应的碰撞凸包](../preview/collision.png) |

## 加载

在仓库根目录执行。直接查看 MJCF 需要 Python MuJoCo 和图形环境。

```bash
python -m mujoco.viewer --mjcf=config/robots/techsoft_tc7_r3/mjcf/scene.xml
```

使用支持分项换算的 [rocos-mujoco v3](https://github.com/rocos-sia/rocos-mujoco/blob/v3/config/talon/mjcf/mujoco.yaml) 时，传入启动配置文件。

```bash
rocos_mujoco_sim --config config/robots/techsoft_tc7_r3/mjcf/mujoco.yaml
```

- [mujoco.yaml](mujoco.yaml) 相对自身引用场景和 [hardware.yaml](../hardware.yaml)。默认显示窗口、连续运行，周期 1000 μs。无头构建需在部署副本中设置 `visualize: false`，可设 `duration_sec: 1.0` 限时验证。
- App 的连接文件为 [master.yaml](../master.yaml)，仅适用于支持 `master_type: mujoco` 的版本。仿真器和 App 的实例与周期要相同，避免与物理主站或其他仿真器共用共享内存。旧版仅识别 `cnt_per_unit` 的程序不适用。
- 默认直立零位。相机 `overview` 对应零位，`display` 相机与同名关键帧用于查看七轴装配。展示姿态仅用于离线检查。

## 模型边界

由 [robot.urdf](../robot.urdf) 生成七个 hinge 和七个顺序对应的位置执行器。显式保留各连杆质心、质量与六项惯量。URDF 的 RPY 按固定轴 XYZ 顺序转换成 MJCF 的 wxyz 四元数。无附加工具、负载或传感器。末端 `flange` 站点位于 `link_7` 局部 +Z 60 mm，取自 Link7.STL 安装端面，仅供几何定位。零位距安装平面 1.0686 m。

- 视觉组的 28 个 MSH 从八个 Z-up GLB 按材质拆分，保留顶点法线。颜色和高光近似 GLB 的七种表面处理，未复刻微法线纹理。视觉几何不参与碰撞。
- 八个原 STL 的凸包用于地面与环境接触。连杆 `contype=2, conaffinity=1`，地面 `1, 2`。关闭连杆自碰撞，凸包会填平凹槽和孔洞。不能据此评估连杆间的最小安全距离。
- 采用 1 ms 步长和 `implicitfast`。位置与控制范围来自关节上下限，执行器 `forcerange` 取 ±effort。J1–2、J3–4、J5–6、J7 的 kp/kv 分别取 12000/250、6000/110、1200/23、500/8，均为仿真初值。模型未强制限制速度、加速度、jerk 或外加广义力，ROCOS 前馈也可影响总力矩。

## 离线验证

1. Python MuJoCo 4.2.0 加载独立模型和场景，回读零位和展示姿态的视觉与碰撞网格。相对 URDF 装配的最近顶点最大距离小于 0.00001 mm。两姿态均无地面接触。
2. 测试 14 个单关节位置边界。其他轴为零，J2 从零位以 0.01 rad 间隔取样，负向在 −1.77 rad、正向在 1.78 rad 首次检测到末端触地。**关节范围内仍可触地**，采样值不作为控制限位。
3. 从零位用五次插值在 3 s 内到达展示姿态，再保持 1 s，无额外前馈。未触地，最大关节速度约 1.211 rad/s，执行器最大力矩约 6.87 N·m，保持结束时最大角度误差约 0.00084 rad。
4. 在 WSL 用 [rocos-mujoco 3.0.4-rc.1](https://github.com/rocos-sia/rocos-mujoco/commit/c6c0f14c0e033a9242aa6692a37bc078e64add12) 与 MuJoCo 3.4.0 加载迁移后的目录副本，仿真 ID 31731、无头运行 1 s。七个驱动和四项换算比例均已读入。模拟器会为省略的可选通道填充模板，报告每轴 30 B 输入、17 B 输出。物理 PDO 为每轴 12 B 输入、13 B 输出，禁止将模拟器内存布局套用到实机。未加载 ROCOS App，未连接 EtherCAT 设备。

更新 GLB 后先执行不带 `--check` 的派生命令，材质分区变化时同步更新独立 XML。复查命令如下。

```bash
python scripts/generate_tc7_visuals.py --check
python -m unittest discover -s tests -p "test_tc7.py" -v
```
