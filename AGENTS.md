# rocos-resources 协作约定

本仓库维护可分发的 ROCOS 配置与模型。程序实现和构建产物留在对应软件仓库。说明文档以中文为主，文件名、字段、单位和 PDO 原名按来源保留。

## 开始工作

- 先看 `git status --short`，未跟踪目录可能是用户刚交付的源资料。阅读 [数据管理规范](docs/resource-management.md)、[贡献说明](CONTRIBUTING.md) 和目标资源 README。
- 新增或迁移型号时可使用 [rocos-robot-onboarding](skills/rocos-robot-onboarding/SKILL.md)。[GSR](config/robots/gsr/README.md) 展示分件 GLB、固定传感器与双主站配置，[Talon](config/robots/talon/README.md) 展示 MJCF，[RCM](config/robots/rcm/README.md) 展示特殊关节和仿真设备。
- 依据原件、ENI、现场确认值和目标加载器核对参数。列明未知项与版本差异。资源整理默认采用离线检查，不启动主站、不发运动指令。

## 编辑边界

- 型号放 `config/robots/`，实机数据放 `config/devices/<名称>_<实际序列号>/`，工具放 `config/tools/`。保留序列号前导零、历史标定与维护记录。入口模板按工程导出，现场授权和凭据不提交。
- 路径从声明文件所在目录解析，注意大小写与包名。保护原始网格、ENI、测量文件和许可。GLB 采用 Z-up，活动场景标记 `extras.rocosUpAxis = "Z"`。更换视觉件时检查局部坐标、装配和碰撞几何。保留每个参数变更的依据。
- 按 joint_name 核对驱动，传感器和 IO 单列。核实 PDO 方向、单位、周期和主站 ID。切换后端时成对修改 master_type 与 master_config。
- 按任务范围更新资源 README、分类索引、根 README 与来源说明。模型、文档、归档数据和生成索引一起交付。不要带入临时场景、缓存、日志或其他项目的构建目录。

## 验证

在仓库根目录使用 Python 3.10+。Windows 可将 `python3` 换成 `py -3.11`。涉及 GSR 时用 PyYAML、NumPy 和 MuJoCo 执行完整配置及仿真测试。改动 GSR 视觉件后执行 `python3 scripts/generate_gsr_visuals.py --check` 核对派生网格。

```bash
python3 scripts/generate_manifest.py
python3 scripts/generate_manifest.py --check
python3 -m unittest discover -s tests -v
git diff --check
git status --short
```

[manifest.json](manifest.json) 由脚本生成，勿手改。扫描包含未忽略的新文件，范围见[索引说明](docs/manifest.md)。交付时区分离线检查、实际程序加载与实机验证，报告跳过项。
