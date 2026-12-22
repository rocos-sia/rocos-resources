# 泰科 TB6-R3 六轴协作机械臂

[整机 GLB](techsoft_tb6_r3.glb) · [分件网格](meshes/) · [型号入口](robot.yaml) · [URDF](robot.urdf) · [硬件](hardware.yaml) · [ECM](ecm.yaml) · [ENI](eni6.xml)

| 整机展示 | 腕部法兰与侧面接头 |
| --- | --- |
| ![TB6-R3 展开姿态](preview/tb6-r3.jpg) | ![法兰端面与腕部接口](preview/wrist.jpg) |

## 使用模型

- 型号包 `techsoft_tb6_r3`，版本 `1.0.0`。用 [robot.urdf](robot.urdf) 加载可动模型，把 `package://techsoft_tb6_r3/` 映射到本目录。六个旋转关节从 `base_link` 依次连接到 `link_6`，长度用 m，关节角用 rad。
- `visual` 使用同名 GLB 的内嵌材质，`collision` 仍使用原始 STL。底座包含安装螺钉、后部接头和垂至安装面下方的线缆。线缆随底座固定，计算包围盒时须计入。原有 [config.yaml](config.yaml) 仍引用 STL。
- [整机 GLB](techsoft_tb6_r3.glb) 按 URDF 父子层级装配。节点记录 `joint` 和 `display_angle_deg`，展示角依次为 `[-26, -16, 89, 107, 77, -90]°`，仅供展示。导出不含相机、灯光或地面。
- 分件和整机均采用 [ROCOS 的 Z-up 约定](../../../docs/resource-management.md#模型与视觉)，活动场景标记 `extras.rocosUpAxis = "Z"`。分件保留 STL 局部坐标。按 glTF 默认 Y-up 导入 Blender 时，需在整机根节点绕 X 轴旋转 −90° 抵消自动换轴。ROCOS 中无需此操作。

## 材质与来源

几何取自本目录已有的 7 个 STL。[改动前的 URDF](source/robot.urdf) 保留 SolidWorks 导出注释。外观参考项目方提供的两张图片及[泰科官网 TB6-R3 产品图](https://techsoft-robots.com/upimg/2025101314043254.webp)。使用 Blender 3.3.1 和 Blender MCP 沿端盖斜边、接缝和臂管台阶划分材质，关闭 `+Y Up` 导出。颜色和表面处理按照片近似，未经实物测色。

| 部位 | GLB 材质 | 表面细节 |
| --- | --- | --- |
| 关节外壳 | `TB6_Tangerine` | 橙色半哑光漆，基色约为 sRGB `#DA4F17` |
| 端盖、密封环、线缆 | `TB6_Endcap`、`TB6_Seal`、`TB6_Jacket` | 分别控制黑色盖板、密封件及护套的反光 |
| 臂管、过渡环、法兰端面 | `TB6_Brushed_Al`、`TB6_Turned_Al`、`TB6_Face_Al` | 纵向拉丝、加工纹和端面同心车纹 |
| 底座、紧固件、孔壁 | `TB6_Cast_Al`、`TB6_Steel`、`TB6_Recess` | 铝合金表面、钢件和孔内暗部 |

## 验证范围

整机包含 37,452 个三角面、10 种 PBR 材质和 7 张内嵌 PNG。已离线核对分件与整机的逐面顶点、绕序、法线、UV、贴图通道和节点变换。零位与展示姿态下，按 URDF 装配的 STL 与整机 GLB 顶点坐标各分量误差均小于 0.00022 mm。两张预览由重新导入的整机 GLB 在 Blender Cycles 中渲染。

[官网参数表](https://techsoft-robots.com/product/co-robot/tb6) 与仓库 URDF 的关节范围和速度限位有差异。本次沿用原关节、惯量、硬件和主站参数。未验证 ROCOS 运行程序加载或实机运动。
