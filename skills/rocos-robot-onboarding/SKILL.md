---
name: rocos-robot-onboarding
description: 在 rocos-resources 接入或审查机器人型号包，整理 URDF、STL/GLB、ENI、驱动与传感器绑定、ECM/IgH 配置，并维护型号说明、设备归档和 manifest.json。适用于 ROCOS 模型迁移、主站配置核对和资源发布检查。
---

# ROCOS 型号接入

在目标 rocos-resources 仓库根目录工作。先读 `AGENTS.md`、`docs/resource-management.md` 与目标型号 README。按需查 `docs/manifest.md`。缺少在线权限时以仓库内的 PDF 和现有程序解析器核对，说明版本差异。

1. **盘点资料。** 检查 Git 状态，包括未跟踪的输入。列出原始模型、单位、拓扑、设备身份和许可。迁移含硬件扩展的 URDF 前保留原件。通用资料放 `config/robots/<型号>/`，仅已知实机身份时建立对应设备档案。
2. **从模型导出关节表。** 沿 base 到 tip 列出每个关节的类型、父子连杆、轴、限位、驱动 ID 和证据。固定帧、传感器、mimic 与被动轴分开处理。比较原始和运行版的安装变换、惯性与尺度。
3. **按需制作视觉件。** 参考实拍分区，保留碰撞源件。GLB 使用米制 Z-up 局部坐标，在活动场景标记 `extras.rocosUpAxis = "Z"`。按[模型与视觉](../../docs/resource-management.md#模型与视觉)核对分件和整机，避免加载器再次转轴。内嵌贴图，可控材质独立命名。用 Blender 导出时仅选当前场景的目标对象。回读并核对坐标转换、包围盒、材质、关节装配和灯光初始状态。
4. **逐站核对硬件。** 以实际激活的 PDO 和 ProcessImage 检查方向、名称、位宽及顺序。将可消费字段写入 hardware.yaml，保留完整主站映射。核对编码器单位、减速比、力矩来源、DC、初始化命令与周期。将原始参数、默认值、实测值分开说明。
5. **选择入口。** 核对实际程序版本。型号主站与独立入口分开。同步设置 master_type、master_config，并校验 ecat_id 与 master.id。GSR 可参考双后端结构，Talon 可参考仿真目录。不要复制它们的数值、授权、拓扑或序列号。
6. **完成交付。** 记录变更依据、来源、适用版本和未验证项。同步根目录与分类索引。按管理规范运行 manifest 生成、检查、单元测试及差异检查。核对生成索引中每个新入口和资源类型。仅将实际执行过的阶段报告为通过。
