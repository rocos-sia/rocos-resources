# 泰科 TC7-R3 七轴协作机械臂

[型号入口](robot.yaml) · [URDF](robot.urdf) · [整机 GLB](techsoft_tc7_r3.glb) · [分件网格](meshes/) · [MuJoCo 仿真](mjcf/README.md)

| 整机展示 | 末端法兰与侧接口 |
| --- | --- |
| ![TC7-R3 七轴装配](preview/tc7-r3.png) | ![法兰端面、孔壁、接头及环带](preview/wrist.png) |

型号包 `techsoft_tc7_r3`，版本 `1.0.0`。适用范围为调试记录中七个驱动的裸臂。默认 IgH v2，目标状态 PREOP。未提供可核实的实机序列号，未建立设备档案，也未引入单机辨识数据。

## 选择配置

以 [ROCOS-APP 配置文件规范设计](https://rocos-sia.feishu.cn/wiki/N1QKwpKtEicos3kpt55csqSrnrg) 修订 263 的 §9.3–9.5 为准。型号清单 `schema_version: 1` 与 IgH 文件 `version: 2` 含义不同。路径相对各自声明文件。通过 rocos-cfg 选择工程，切换时同时设置下表三项，保持 `ecat_id = master.id = 0`、周期 1000 μs。

| 用途 | `master_type` | `master_config` | `hardware_config` |
| --- | --- | --- | --- |
| 调试记录的七站拓扑，默认 | `igh` | [igh.yaml](igh.yaml) | [hardware.yaml](hardware.yaml) |
| 七站备用 ENI | `ecm` | [ecm.yaml](ecm.yaml) | [ecm/hardware.yaml](ecm/hardware.yaml) |
| 支持 MuJoCo 后端的 App 连接已运行的仿真器 | `mujoco` | [master.yaml](master.yaml) | [hardware.yaml](hardware.yaml) |

- **IgH** 从 [v1 原件](source/tc7_pdo.yaml) 迁移 `master_id → id`、`period_us → cycle`、`cpu → cpuidx`、`op_timeout_ms → state_timeout_ms`。七站原始 PDO、空 `init_commands`、DC 和第 0 站参考时钟保持不变。独立主站须支持 v2 和状态选择。原件只用于追溯。
- **ECM** 使用 [TK7_eni.xml](TK7_eni.xml) 中物理地址 1001–1007 的 RDM。每站 DC CycleTime0 为 1,000,000 ns，PS 阶段写入 `0x6060:00 = 8`（CSP）。配置按 §9.5.2 的 18 项字段组织，支持 `command_timeout_ms` 的程序沿用其默认值。网卡、实例和 CPU 是部署占位，授权留空。另一个 [TK7io_eni.xml](source/TK7io_eni.xml) 多出第八站 AX58200 GPIO/AIO，缺少该站 DC 周期，仅归档。
- **映射区别** 两套物理配置的 Sm2/RxPDO `0x1600` 均为 104 bit，Sm3/TxPDO `0x1A00` 均为 96 bit。Rx 对应硬件 outputs，Tx 对应 inputs。下表用十六进制对象索引表示，子索引均为 0。名称按各自原件逐字保留，包含大小写。

| 通道 | IgH 顺序 | ECM 顺序 |
| --- | --- | --- |
| Rx | 6040、6060、607A、60FF、6071 | 6040、6060、6071、607A、60FF |
| Tx | 6041、6064、606C、6077 | 6041、6064、606C、6077 |
| 位置反馈名 | `Position Actual Value` | `Actual motor position` |
| 位置指令名 | `Target Position` | `Profile target position` |

**复核范围。** 使用 [rocos-app v3 的配置校验函数](https://github.com/rocos-sia/rocos-app/blob/3c850caa06f81084ef965968bf88837610fb1f9b/src/app_config.cpp) 独立读取上述三套组合，均通过字段、路径、主站 ID 及硬件参数检查。ECM 的 `command_timeout_ms` 由该版本补为 1000 ms。MuJoCo 连接属于 App v3 的扩展，仿真器自身使用 [mjcf/mujoco.yaml](mjcf/mujoco.yaml)。未启动完整 App。

**ECM 偏移。** 七站 ENI 的输入和输出均按每站 104 bit 跨距排列，输入每站只有 96 bit 有效数据。按 ProcessImage 的 `BitOffs` 定位，不能将输入按每站 12 字节连续拼接。[回归测试](../../../tests/test_tc7.py) 按对象索引核对硬件通道，并逐项检查偏移与位宽。

## 关节与单位

将 `package://techsoft_tc7_r3/` 映射到本目录。七个 revolute 关节按 `base_link → link_1 → … → link_7` 排列。由 `driver.id` 和 `joint_name` 绑定。保留源文件的局部原点、RPY、轴向、质量、质心、惯量与位置上下限。总质量 9 kg。长度、角度、质量和惯量单位分别为 m、rad、kg 和 kg·m²。

| 关节 | ID | 局部轴 | 位置范围 rad | 速度 rad/s | effort N·m | 模组 / 减速比 |
| --- | --- | --- | --- | --- | --- | --- |
| joint_1 | 0 | −Z | ±3.1415 | 2.617993 | 48 | MJB-17 / 120 |
| joint_2 | 1 | −Z | ±2.3911 | 2.617993 | 48 | MJB-17 / 120 |
| joint_3 | 2 | −Z | ±3.1415 | 3.141592 | 40 | MJB-17 / 100 |
| joint_4 | 3 | +Z | ±2.5656 | 3.141592 | 40 | MJB-17 / 100 |
| joint_5 | 4 | −Z | ±3.1415 | 3.351032 | 7 | MJB-14 / 100 |
| joint_6 | 5 | −Z | ±2.2166 | 3.351032 | 7 | MJB-14 / 100 |
| joint_7 | 6 | −Z | ±3.1415 | 3.351032 | 7 | MJB-14 / 100 |

**限位依据。** [原 URDF](source/robot.urdf) 的七轴速度均为 10 rad/s，effort 均为 100 N·m。运行版速度按[官网 TC7-R3 参数](https://techsoft-robots.com/product/co-robot/tc7)的 150、180、192 °/s 分组换算，向下截取六位小数。effort 暂以[调试记录](https://rocos-sia.feishu.cn/wiki/JejGwOV4OiEm5YklHM2cor06nAf)的模组平均负载转矩作为配置上限，未按瞬时峰值设置。acc 10 rad/s² 和 jerk 150 rad/s³ 沿用源硬件标签。这些值未经现场安全验证。

**换算依据。** 位置比例从原 `cnt_per_unit` 迁移为 `pos_per_unit = 20860.757` count/rad，与 17 bit 单圈码值相符。速度比例沿用源值，J1–J2 为 6111549.90、J3–J7 为 5092958.30 码/(rad/s)，已体现 120 与 100 的比例差异。保留 `ratio = 1` 与名义 `offset_pos_cnt = 0`，避免再次乘减速比。模组表与现行官网的产品代次标注有差异，机械参数按现场记录。

**上机前待核实。** 两后端只有驱动器力矩反馈 0x6077，无独立负载力矩、辅助编码器或六维力传感器。保留 `torque_source: load_torque` 的默认选择，不绑定缺失通道。驱动力矩比例沿用 1.0，负载力矩比例取缺省值 1.0。须确认力矩码值、符号、零点、速度单位、限位、固件和实际拓扑后再用于实机。未启动物理主站或下发运动指令。

## 视觉与来源

- 项目方交付的 8 个 STL 和带硬件标签的 URDF 与调试记录“准备材料”中的 `TC7.zip` 逐字节一致。归档使用 [source/robot.urdf](source/robot.urdf)，原包名为 `TC7-robot`。未采用早期横置模型或 R3B、DR688 资料。原 STL 保持大小写和局部坐标，继续供 collision 使用。
- 参考现场照片 1、2、[泰科客户帮助中心](https://y1gn78f5lfi.feishu.cn/wiki/DvXCwyUkxidk9ckFdh4cjNiinNh) 七轴产品图及[官网图片](https://techsoft-robots.com/upimg/2025101314534692.webp)。使用 Blender 5.3.1 和 Blender MCP，沿 CAD 接缝分出白漆、绿环与端盖、密封件、钢件、缎面铝、车削端面和接口暗部。两张内嵌 UV 法线贴图表现漆面细纹和金属加工纹。外观按照片估计，未测色。参考照片、手册及现场工装未打包，许可见[来源说明](../../../THIRD_PARTY_NOTICES.md)。
- 分件与整机关闭 `+Y Up` 导出，活动场景含 `extras.rocosUpAxis = "Z"`。按 [ROCOS Z-up](../../../docs/resource-management.md#模型与视觉) 加载，无需再次转轴。整机按关节层级展示，角度依次为 `[0, -32, 8, 77, -14, -111, 18]°`。运行时加载 URDF 中各自的分件。
- 回读 GLB 检查法线、UV、嵌入图像和装配。分件及整机的 92,676 个三角面与原 STL 局部坐标及绕序逐面一致。展示姿态下整机顶点与 URDF 正运动学结果的坐标分量差小于 0.00011 mm。仿真验证范围见 [MJCF 说明](mjcf/README.md)。
