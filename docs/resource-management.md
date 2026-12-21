# ROCOS 资源数据管理与型号接入规范

适用于新增机器人型号、维护单机档案、更新工具和发布工程配置。目录依据[仓库方案修订 0.3](机器人模型及数据统一管理方案.pdf)（[飞书原文](https://rocos-sia.feishu.cn/wiki/Wj2IwOm8BiYslfkxImicRpArn6g)），字段依据[配置设计 §9](https://rocos-sia.feishu.cn/wiki/N1QKwpKtEicos3kpt55csqSrnrg)。设计稿描述目标格式。发布前还要核对目标程序的解析器、版本和实际加载结果。

## 1. 先确定资料归属

| 要保存的资料 | 位置 | 更新方式 |
| --- | --- | --- |
| 同型号复用的几何、名义参数、总线拓扑 | `config/robots/<型号>/` | 以 `robot.yaml` 为入口，说明版本、来源和适用拓扑 |
| 一台实机的身份、安装状态、标定和维修 | `config/devices/<名称>_<实际序列号>/` | 保留前导零和历史记录，更新 `device.yaml` 中当前引用 |
| 通用工具模型、名义 TCP 和许可 | `config/tools/<工具名>/` | 提供 `tool.yaml`、README、模型与上游来源 |
| 软件入口、工程选择与用户差量 | `config/*.yaml` | 保留模板，通过 rocos-cfg 配置和导出部署副本 |
| 启动示例与维护工具 | `config/scripts/` 和根目录 `scripts/` | 前者随运行资料分发，后者维护仓库 |

缺少实机编号时只建型号包。已有仿真身份如 `rcm_sim` 独立保留。没有实际文件的引用按消费者约定省略或设为 `null`，不能借用其他机型或设备的数据。

## 2. 建立型号包

以 [GSR](../config/robots/gsr/README.md) 为七轴 EtherCAT 示例。按实际资料选择文件，基础仿真场景可参照 [Talon](../config/robots/talon/mjcf/README.md)，材质分区和碰撞检查可参照 [GSR MJCF](../config/robots/gsr/mjcf/README.md)。

```text
config/robots/<型号>/
  README.md              # 型号、版本、链、单位、来源、使用条件、未决项
  robot.yaml             # 选择 URDF、硬件和一种后端
  robot.urdf             # 运行模型，文件名由入口指定
  meshes/                # 分件视觉与碰撞网格
  hardware.yaml          # 绑定、限位、换算和 PDO 名称
  ecm.yaml               # ECM 型号配置，配套原始 ENI
  igh.yaml               # IgH 型号配置，按消费者版本提供
  source/                # 可选，保留迁移前的原始描述
  mjcf/                  # 可选，仿真模型、场景和说明
```

**保留证据。** 记录模型和 ENI 的版本、导出工具、许可、资料来源。迁移破坏原文件结构时先归档原件，记录派生文件和转换依据。原始测量、第三方声明与上游许可一并保留。现场授权、凭据、日志和运行缓存不入库。

**确定路径。** 新型号优先使用稳定的小写目录名。配置内的相对路径从声明它的文件所在目录解析，命令行路径从启动目录解析。URDF 的 `package://<包名>/meshes/…` 需要查看器显式解析到包根，区分大小写。保留已有包名映射并在 README 写明，不能依赖某台电脑的绝对路径。

### 模型与视觉

1. 在源 URDF 中找出根、末端、分支、活动关节、固定帧和 mimic 关系。复核长度、角度、质量、惯量和安装变换。URDF 使用 m、rad、kg、kg·m²。仅依据明确参数调整单位、轴向、关节类型和限位，写明调整理由。
2. 原始 STL 没有单位声明，先用已知机械尺寸核对。每个视觉网格保留连杆局部原点和姿态。整机展示姿态与单件导出分开，碰撞网格沿用经过核对的几何。固定传感器帧没有独立实体时避免重叠绘制。
3. 制作 GLB 时，按实拍与部件分区赋予漆面、密封件、法兰等 PBR 材质。需要独立控制的指示灯单独命名，说明默认状态。贴图使用 UV 并嵌入文件。导出选中对象和当前场景，排除环境、相机及默认物体。
4. **仓库 GLB 采用 Z-up**，与 URDF 和原始 STL 的局部坐标对齐。Blender 导出 Z-up 场景时关闭 `+Y Up`。已有标准 Y-up 文件仅转换一次，将位置、法线、切线的 XYZ 从 `(x,y,z)` 改为 `(x,-z,y)`，保留切线 W、UV 和索引，更新包围盒。整机节点平移和四元数的 XYZ 同步换轴，四元数 W 不变。分件不额外旋转根节点。
5. 在活动场景写入 `extras.rocosUpAxis = "Z"` 供离线检查。ROCOS 的 URDF 加载器统一按 Z-up 读取 GLB 和 glTF，无需根据标记转轴。RobotsFan 可直接使用这些坐标。部署时同步更新模型与 rocos-viz，避免[旧版加载器](https://github.com/rocos-sia/rocos-viz/blob/c58d8a5094bf37bb616d0a4580204a00085f0948/src/core/UrdfMeshLoader.ts#L95-L105)额外绕 X 轴旋转 90°。glTF 标准仍为 Y-up，按该约定显示的独立查看器可能将整机横向显示。
6. 回读 GLB，检查米制尺寸、局部包围盒、转轴、法线、UV 和贴图。共用几何的 GLB 和 STL 可直接逐面比较。再分别按 URDF 的 visual 和 collision 原点检查零位与弯曲姿态，记录差异。MJCF 派生脚本直接使用 Z-up 顶点和法线。

### 配置与总线

| 文件 | 关键约定 | 对照来源 |
| --- | --- | --- |
| [robot.yaml](../config/robots/gsr/robot.yaml) | `schema_version` 与 `package_version` 分别表示清单格式和型号包版本。声明 `name`、`urdf`、`base_link`、`tip_link`、`ecat_id`、`hardware_config`、`master_type` 和 `master_config` | 目录、URDF 和目标后端 |
| [hardware.yaml](../config/robots/gsr/hardware.yaml) | 根键 `hardware` 为列表。按 `driver.id + joint_name` 绑定，`ft_sensor`、`io` 独立列出 | 机械参数、驱动手册、源硬件扩展、过程映像 |
| [ecm.yaml](../config/robots/gsr/ecm.yaml) | 型号文件用 `master` 包裹参数，`eni` 相对本文件，授权留空 | ENI、网卡与部署版本 |
| [igh.yaml](../config/robots/gsr/igh.yaml) | App v2 采用 `version: 2`、`master`、非空 `slaves`。独立主站可能另用 ENI 或旧版 PDO 格式 | 当前主站解析器、ENI 或经确认的 PDO 清单 |

- **关节绑定**　以模型链核对活动关节覆盖。驱动 ID 和关节名各自唯一，固定关节不占驱动。mimic、被动关节和额外槽位按实际消费者核实，不按列表下标推断关节。URDF 与硬件的上下限、速度和 effort 应逐轴对照，差异需有依据。
- **单位换算**　位置为 `(raw - offset_pos_cnt) / pos_per_unit / ratio`，速度为 `raw / vel_per_unit / ratio`。驱动和负载力矩分别除以 `torque_per_unit`、`load_torque_per_unit`。换算因子有限且非零，核对正负方向及减速比是否已计入。旧 `cnt_per_unit` 对应新版位置比例，速度缺省继承位置比例。默认值与实测值分别注明。
- **通道方向**　从站 RxPDO 对应硬件 outputs，TxPDO 对应 inputs。按 Sm2/Sm3 的实际分配顺序取激活项，排除候选映射。与 ProcessImage 核对名称、大小写、位宽、顺序和数据类型。留意末轴附加项。型号文件保留完整映射，硬件层只绑定消费者支持的字段。
- **同步与初始化**　`ecat_id` 等于所选 `master.id`。主站周期单位 μs，ENI 的 DC CycleTime0 单位 ns。IgH v2 从站 ID 从 0 按拓扑递增，全站 DC 打开时恰有一个 `dc_ref: true`，并核对每站支持。区分映射写入与非映射 SDO，校对字节序、位宽和执行时机。
- **差异处理**　缺失的传感器比例、状态字语义、网卡或其他现场数据在 README 标出。若目标解析器与设计稿不一致，写明验证的程序版本和所需转换，避免在同一份文件混用互斥字段。

## 3. 单机档案与标定

以 [talon_001](../config/devices/talon_001/README.md) 的目录结构为例。每次结果写入 `identification/<类别>/YYYY-MM-DD_NN/`，类别为 `joint_zero`、`kinematics`、`dynamics`、`payload`、`tool_tcp`。保留原始测量、输出文件与说明，记录设备、日期、工具、安装状态、单位、方法和适用范围。更新当前引用，保留上次结果以便回溯。

设备的实际安装、实测 TCP 和零点仅在该设备生效。维护记录放在 `maintenance/`。保留已有 `frames.yaml`，不隐式覆盖启动参数。标定文件入库后，另行核对程序是否读取并应用。

## 4. 部署与交付检查

由 rocos-cfg 选择设备、型号、工具和主站，按需导出同一套 `<部署路径>/config/`。同步切换主站类型和配置文件，复核硬件与 PDO。用户差量放入 `user.yaml`，对象按键合并、数组整体替换。按目标版本核对最终展开的快照。现有入口按具体 YAML 文件传给 `--config`，不假设目录参数可用。

- [ ] 在区分大小写的路径规则下核查所有引用，迁移整套目录后复查。确保 App 与主站选择相同设备、实例和周期。
- [ ] 检查模型回读、绑定、限位、单位、PDO 和来源。分别记录静态校验、程序加载、仿真与实机验证结果。缺少证据的阶段标为未验证。
- [ ] 更新型号 README、[型号索引](../config/robots/README.md)、[仓库索引](../README.md) 和相关[来源说明](../THIRD_PARTY_NOTICES.md)。保留其他设备的历史档案。
- [ ] 在仓库根目录用 Python 3.10+ 执行以下命令，提交生成的索引与对应资料。详见[索引维护说明](manifest.md)。

```bash
python3 scripts/generate_manifest.py
python3 scripts/generate_manifest.py --check
python3 -m unittest discover -s tests -v
git diff --check
```

索引覆盖 Git 已跟踪和未忽略的新资源。检查未跟踪文件清单，避免把临时预览、备份或其他项目构建产物混入资源。
