# GSR 七轴医疗协作机械臂

[整机 GLB](gsr.glb) · [型号入口](robot.yaml) · [URDF](robot.urdf) · [硬件](hardware.yaml) · [ECM](ecm.yaml) · [IgH v2](igh.yaml) · [ENI](eni7s.xml) · [MuJoCo 仿真](mjcf/README.md)

| 整机展示 | 腕部灯带熄灭 |
| --- | --- |
| ![GSR 七轴机械臂](preview/gsr.jpg) | ![端盖下方的灰白色扩散环和下方两道黑色密封环](preview/wrist.jpg) |

## 模型与材质

- 型号包 `gsr`，初版 `1.0.0`。运动链从 `base_link` 经 `joint_1…7` 到 `link_7`，`joint_8` 将传感器帧 `link_8` 固定在同一位置。末端没有重复加载第七轴网格。
- [原始 URDF](source/robot.urdf) 保留 SolidWorks 导出注释及旧硬件扩展，供追溯。运行版使用 `package://gsr/meshes/…`，包根为本目录。原文件的七个 `continuous` 关节都有明确硬件限位，故改为 `revolute`，其余安装变换、轴、质量、质心和惯量沿用原值。
- [分件](meshes/) 用米作单位。visual 读取同名 GLB，collision 保留原 STL。分件与整机均已按 [Z-up 约定](../../../docs/resource-management.md#模型与视觉) 写入坐标。将 `robot.urdf` 和 `meshes/` 一起导入 RobotsFan，无需转轴。整机 GLB 按父子节点装配，展示角度为 `[0, 4, 0, 121, 0, 55, 0]°`，节点附有 `joint` 与 `display_angle_deg`。该姿态仅用于展示，不作控制零位或运动指令。
- Blender 导入时合并了 `link_3.STL` 的 308 个、`link_5.STL` 的 1,718 个重复三角面。整机共 132,403 个三角面。[离线测试](../../../tests/test_gsr.py) 直接比较 GLB 与 STL 去重后的逐面顶点集合，并核对整机节点变换。完整配置测试需要 PyYAML。
- 依据项目方实拍，在 Blender 3.3 中将原 STL 分区，制作微纹理、密封环、金属法兰和接口。白漆材质 `GSR_RAL9003_Matte` 采用近似 sRGB `#F4F4F2`、金属度 0、粗糙度 0.53。渲染色仅作外观参考，未做实物色差测量。
- **LED 在 [link_6.glb](meshes/link_6.glb) 的腕部端盖下方**。按源几何分件，端盖随 `link_6` 运动，输出法兰随 `link_7` 旋转。整机和分件均用独立材质 `GSR_Status_LED` 表示约 8 mm 宽的乳白扩散环，默认发光因子为零。查看器可按名称修改该材质的 `emissiveFactor`（线性 RGB），熄灯时恢复 `[0, 0, 0]`。模型未定义状态色，也不连接实机灯控。

## 驱动与传感器

| 从站 ID | ENI 物理地址 | 绑定 | 位置范围（rad） |
| --- | --- | --- | --- |
| 0 | 1001 | joint_1 | ±2.98 |
| 1 | 1002 | joint_2 | ±1.92 |
| 2 | 1003 | joint_3 | ±2.89 |
| 3 | 1004 | joint_4 | ±2.18 |
| 4–6 | 1005–1007 | joint_5…7 | ±2.98 |
| 7 | 1008 | ft_sensor | 固定，无驱动绑定 |

七轴原始名义值相同，速度 3 rad/s、加速度 10 rad/s²、jerk 150 rad/s³、effort 30 N·m。旧 `cnt_per_unit` 迁移为 `pos_per_unit = 166886.0536` count/rad，速度暂沿用同一比例。传动比 1、名义偏置 0、电机力矩比例 1 来自原文件。负载力矩默认取 `Analog Input 1`，比例暂为 1。上述比例、符号与传感器单位需实测核定。

ENI 的 1007 站额外映射 `App Object`，仅在 IgH PDO 清单保留。原扩展的 `Secondary velocity value` 和 `SetZero_ALL` 未出现在过程映像中。传感器按 `Fx/Fy/Fz/Mx/My/Mz` 映射到 `fx/fy/fz/tx/ty/tz`，不将 `ControlCode` 推断为清零指令。

## 接入前核对

1. 两个主站的 ID 为 0、周期为 1000 μs，默认请求 `preop`。默认选 ECM，网卡与 CPU 是模板值，授权留空。切换时在工程中同时设 `master_type: igh` 和 `master_config: igh.yaml`（相对型号入口）。App 和独立主站应使用同一套工程选择。
2. IgH 由 ENI 的 Sm2/Sm3 和激活 PDO 生成。非映射初始化取自 CoE，含七轴的 0x6060、0x60C2 和第七轴的 0x2F41（原字节 `00 00 04 00`，暂按小端 uint32 保留）。核实厂家对象定义、固定映射的写入支持及初始化顺序。ENI 以首站为参考，仅七个驱动有 1 ms SYNC0 周期。IgH v2 的 `dc: 'on'` 面向全部从站，须先确认传感器支持或适配主站。
3. 目标为[配置规范 §9.3–9.5](https://rocos-sia.feishu.cn/wiki/N1QKwpKtEicos3kpt55csqSrnrg) 的分项换算字段与 IgH v2。核对时本地 rocos-app `40f8c39` 仍限定旧 `cnt_per_unit`，独立 rocos-igh `9001c87` 的 PDO 解析器只接受 v1。部署须选择兼容版本或按实际消费者导出，不能直接将本型号文件交给上述旧解析器。
4. [MuJoCo 场景](mjcf/scene.xml) 已完成离线加载、运动与碰撞检查。展示轨迹中 J2、J4 的仿真力矩超过名义值，详见[仿真限制](mjcf/README.md)。未连接实机或验证实机运动。实机序列号、零点、负载、TCP 和力传感器标定待提供，按[设备归档规则](../../../docs/resource-management.md)另存。
