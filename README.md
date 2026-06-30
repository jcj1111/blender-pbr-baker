# PBR Baker — 专业级 PBR 材质烘焙插件

> Blender 5.1+ 的全功能 PBR 材质烘焙解决方案，将程序化材质一键转换为游戏引擎可用的贴图。

[![Blender](https://img.shields.io/badge/Blender-5.1+-orange.svg)](https://www.blender.org/)
[![License](https://img.shields.io/badge/License-GPL-blue.svg)](LICENSE)
[![Version](https://img.shields.io/badge/Version-1.0.0-green.svg)](https://github.com/jcj1111/blender-pbr-baker/releases)

---

## 目录

- [为什么选择 PBR Baker](#为什么选择-pbr-baker)
- [功能概览](#功能概览)
- [支持的材质类型](#支持的材质类型)
- [支持的烘焙通道](#支持的烘焙通道)
- [游戏引擎预设](#游戏引擎预设)
- [架构设计](#架构设计)
- [安装与快速上手](#安装与快速上手)
- [设计参考与借鉴](#设计参考与借鉴)
- [API 接口](#api-接口)
- [许可证](#许可证)

---

## 为什么选择 PBR Baker

Blender 内置的烘焙功能虽然强大，但在 PBR 工作流中存在明显的效率瓶颈：需要手动为每个通道设置材质、切换 Bake Type、逐一执行烘焙。当项目包含大量材质时，这一过程极其繁琐。

PBR Baker 将这些重复操作**全自动化**，提供了：

- **一键烘焙**：选中对象 → 选择引擎预设 → 点击烘焙，所有通道自动完成
- **智能通道检测**：自动分析 Principled BSDF 节点树，识别实际使用的通道
- **原生 Blender 烘焙**：直接利用 Blender 内置烘焙管线，不做 hack，与 Cycles/Eevee 完美兼容
- **全程进度反馈**：Modal 操作符提供实时进度条，支持随时取消
- **色彩管理安全**：使用 `image.save()` 绕过 View Transform 管线，避免 Filmic/AgX 导致贴图发灰

---

## 功能概览

### 核心能力

| 功能 | 说明 |
|------|------|
| 双渲染引擎 | Cycles（物理精确）+ Eevee（快速预览） |
| 8 种材质类型 | Metallic-Roughness / Specular-Glossiness / Transparent / SSS / Anisotropic / Emission / Displacement / Clearcoat |
| 20+ 烘焙通道 | Base Color, Metallic, Roughness, Normal, AO, Emission, Alpha, Specular, Glossiness, Diffuse, Height, Clearcoat, Clearcoat Roughness, Anisotropic, Anisotropic Direction, SSS Weight, SSS Radius, Subsurface, Refraction, IOR |
| 5 大引擎预设 | Unity URP / Unity HDRP / Unity Standard / Unreal Engine / Godot |
| 4 级质量预设 | Draft → Medium → High → Ultra（自动联动分辨率、采样数、边距、抗锯齿） |
| GPU/CPU 选择 | 支持 CUDA / OptiX / HIP / Metal / CPU |
| 批处理烘焙 | 多对象批量烘焙，按优先级排序 |
| UDIM 支持 | 完整 UDIM 多象限 UV 烘焙 |
| Cage / 缩边 | 支持自定义 Cage 对象和挤出距离 |
| 降噪 | 可选 Cycles 降噪 |
| 多种输出格式 | PNG / TGA / OpenEXR（8/16/32 位） |
| Ucupaint 兼容 | 可直接烘焙 Ucupaint 管理的材质 |

### 工作流亮点

- **智能检测**：自动分析节点树，只烘焙实际使用的通道，避免冗余
- **一键烘焙**：快速模式下，无需任何配置即可完成标准 PBR 贴图集
- **原材质保护**：所有临时修改在烘焙完成后自动恢复，源材质不受影响
- **预览系统**：内置原始/烘焙结果对比查看器

---

## 支持的材质类型

### 1. Metallic-Roughness（金属度-粗糙度）

现代游戏引擎标准工作流，**适用范围最广**。

| 通道 | Principled BSDF 输入 | 用途 |
|------|---------------------|------|
| Base Color | Base Color | 基础色（漫反射 + 金属反射） |
| Metallic | Metallic | 金属度遮罩 |
| Roughness | Roughness | 粗糙度/光滑度 |
| Normal | Normal | 法线贴图 |
| AO | — | 环境光遮蔽 |
| Height | — | 高度/置换 |
| Emission | Emission Color | 自发光 |
| Alpha | Alpha | 透明度 |

### 2. Specular-Glossiness（镜面反射-光泽度）

兼容 Unity Standard 等旧版引擎的传统工作流。

| 通道 | 说明 |
|------|------|
| Diffuse | 漫反射颜色（纯反照率） |
| Specular | 镜面反射颜色（F0 反射率） |
| Glossiness | 光泽度（`1.0 - Roughness`，自动反转计算） |

### 3. Transparent（透明材质）

适用于玻璃、液体、透明塑料。

| 额外通道 | 说明 |
|----------|------|
| Alpha | 透明度 |
| Refraction | 折射权重 |
| IOR | 折射率 |

支持三种混合模式：Alpha Blend / Alpha Clip / Alpha Hashed。

### 4. SSS（次表面散射）

皮肤、蜡烛、玉石、牛奶等半透明材质。

| 通道 | 说明 |
|------|------|
| SSS Weight | 次表面散射强度 |
| SSS Radius | 散射半径（RGB 颜色影响散射距离） |

### 5. Anisotropic（各向异性）

拉丝金属、头发、CD 光盘、丝绸等有方向性高光的材质。

| 通道 | 说明 |
|------|------|
| Anisotropic | 各向异性强度 |
| Anisotropic Direction | 各向异性方向 |

### 6. Emission（自发光）

霓虹灯、屏幕、发光标识等自发光材质。推荐使用 OpenEXR 格式以保留 HDR 亮度信息。

### 7. Displacement（置换/视差）

砖墙、地形、浮雕等需要真实凹凸的材质，推荐 4096 分辨率。

### 8. Clearcoat（清漆）

车漆、涂层木材等有双层反射的表面。

| 通道 | 说明 |
|------|------|
| Clearcoat | 清漆层权重 |
| Clearcoat Roughness | 清漆层粗糙度 |

---

## 支持的烘焙通道

### 完整通道列表

| 通道 ID | 显示名称 | Bake 类型 | 色彩空间 | 数据类型 | 值域 | 标准通道 |
|---------|---------|----------|---------|---------|------|---------|
| base_color | Base Color | EMIT | sRGB | COLOR | 0.0–1.0 | ✓ |
| metallic | Metallic | EMIT | Non-Color | DATA | 0.0–1.0 | ✓ |
| roughness | Roughness | ROUGHNESS | Non-Color | DATA | 0.0–1.0 | ✓ |
| normal | Normal | NORMAL | Non-Color | VECTOR | -1.0–1.0 | ✓ |
| ao | AO | AO | Non-Color | DATA | 0.0–1.0 | ✓ |
| emission | Emission | EMIT | sRGB | COLOR | 0.0–∞ | ✓ |
| height | Height | EMIT | Non-Color | DATA | 0.0–1.0 | ✓ |
| alpha | Alpha | EMIT | Non-Color | DATA | 0.0–1.0 | ✓ |
| specular | Specular | EMIT | sRGB | COLOR | 0.0–1.0 | |
| glossiness | Glossiness | EMIT | Non-Color | DATA | 0.0–1.0 | |
| diffuse | Diffuse | DIFFUSE | sRGB | COLOR | 0.0–1.0 | |
| refraction | Refraction | EMIT | Non-Color | DATA | 0.0–1.0 | |
| clearcoat | Clearcoat | EMIT | Non-Color | DATA | 0.0–1.0 | |
| clearcoat_roughness | Clearcoat Roughness | EMIT | Non-Color | DATA | 0.0–1.0 | |
| anisotropic | Anisotropic | EMIT | Non-Color | DATA | 0.0–1.0 | |
| anisotropic_direction | Anisotropic Direction | EMIT | Non-Color | VECTOR | -1.0–1.0 | |
| sss_weight | SSS Weight | EMIT | Non-Color | DATA | 0.0–1.0 | |
| sss_radius | SSS Radius | EMIT | Non-Color | VECTOR | 0.0–100.0 | |
| subsurface | Subsurface | EMIT | Non-Color | DATA | 0.0–1.0 | |
| ior | IOR | EMIT | Non-Color | DATA | 0.0–10.0 | |

- **标准通道（is_standard）**：默认启用的基础 PBR 通道
- **原生通道（is_native）**：使用 Blender 内置 Bake Type（ROUGHNESS / NORMAL / AO / DIFFUSE）
- **非原生通道**：通过 `EMIT` Bake Type + 自定义材质节点布局实现

---

## 游戏引擎预设

每个引擎预设自动选择该引擎标准工作流所需的通道组合，确保烘焙结果与目标引擎完美匹配。

| 引擎 | 支持的材质工作流 | 标准通道数 |
|------|----------------|-----------|
| **Unity URP** | Metallic-Roughness, Specular-Glossiness | 7 |
| **Unity HDRP** | Metallic-Roughness, Specular-Glossiness | 8（含 Alpha） |
| **Unity Standard** | Metallic-Roughness, Specular-Glossiness | 7 |
| **Unreal Engine** | Metallic-Roughness, Specular-Glossiness | 8（含 Alpha） |
| **Godot** | Metallic-Roughness, Specular-Glossiness | 6 |
| **Custom** | 自定义 | 可自由配置 |

---

## 架构设计

```
pbr_baker/
├── __init__.py              # 插件入口，注册/注销
├── core/                    # 核心烘焙引擎
│   ├── baker.py             # 主烘焙引擎（BakeEngine, ChannelExtractor）
│   ├── channels.py          # 通道定义（枚举、预设、质量配置）
│   ├── engine.py            # 渲染引擎抽象基类
│   ├── validation.py        # 烘焙前验证与自动修复
│   └── ucupaint_compat.py   # Ucupaint 纹理绘制插件兼容层
├── engines/                 # 渲染引擎实现
│   ├── cycles.py            # Cycles 引擎烘焙实现
│   └── eevee.py             # Eevee 引擎烘焙实现
├── materials/               # 材质类型烘焙器
│   ├── base.py              # 材质烘焙基类
│   ├── metallic_roughness.py
│   ├── specular_glossiness.py
│   ├── transparent.py
│   ├── sss.py
│   ├── anisotropic.py
│   ├── emission.py
│   ├── displacement.py
│   └── clearcoat.py
├── operators/               # Blender 操作符
│   ├── bake.py              # 烘焙操作（modal progress）
│   ├── export.py            # 贴图导出
│   └── preview.py           # 预览系统
├── properties/              # 属性定义（scene/material/object）
│   ├── scene.py             # 全局烘焙设置
│   ├── material.py          # 材质级属性
│   └── object.py            # 对象级属性
├── ui/                      # 用户界面
│   ├── sidebar.py           # 3D 视口侧边栏主面板
│   ├── material_panel.py    # 材质属性面板
│   └── preview.py           # 预览面板
└── utils/                   # 工具函数
    ├── image.py             # 图像操作
    ├── nodes.py             # 节点操作
    └── validation.py        # 验证工具
```

### 核心设计理念

#### 1. 策略模式 — 渲染引擎抽象

`BakeEngineBase` 定义统一接口，`CyclesBakeEngine` 和 `EeveeBakeEngine` 独立实现，支持未来扩展更多引擎。

```python
class BakeEngineBase:
    def setup_scene(self, context, settings): ...
    def configure_bake(self, obj, channel, settings): ...
    def execute_bake(self, obj, image, channel, settings): ...
    def cleanup(self, context): ...
```

#### 2. 通道提取器 — 节点链深度复制

`ChannelExtractor` 不自作聪明地解析语义，而是**遍历 Principled BSDF 的上游节点链**，将其完整复制到临时材质并通过 Emission 节点输出。这保证了无论材质使用了多复杂的节点网络（Image Texture、MixRGB、Math、Color Ramp 等），都能被正确烘焙。

#### 3. Modal 进度烘焙

使用 Blender `INVOKE_DEFAULT → TIMER → FINISHED` 的 Modal 操作符模式，实现：
- 实时进度百分比更新
- 支持随时取消（ESC 键）
- 视口自动切换为实体模式、隐藏无关对象
- 完成/取消后自动恢复视口状态

#### 4. Ucupaint 深度兼容

`ucupaint_compat.py` 提供完整的 Ucupaint（YPaint）纹理绘制插件兼容层：
- 检测材质是否由 Ucupaint 管理
- 枚举 Ucupaint 通道列表
- 从 Ucupaint 组节点输出中提取特定通道
- 烘焙期间临时修改 Ucupaint 材质，完成后自动恢复

---

## 安装与快速上手

### 系统要求

- **Blender 5.1.0** 或更高版本
- Windows / Linux / macOS
- GPU 加速烘焙需要兼容的显卡（NVIDIA CUDA/OptiX, AMD HIP, Apple Metal）

### 安装

1. 下载本仓库（`Code → Download ZIP`）
2. 解压后将 `pbr_baker` 文件夹复制到 Blender 插件目录：
   - Windows: `%APPDATA%\Blender Foundation\Blender\5.1\scripts\addons\`
   - macOS: `~/Library/Application Support/Blender/5.1/scripts/addons/`
   - Linux: `~/.config/blender/5.1/scripts/addons/`
3. 打开 Blender → **Edit → Preferences → Add-ons**
4. 搜索 **PBR Baker**，勾选启用

### 一分钟快速开始

1. 选择一个有材质的 Mesh 对象
2. 按 `N` 打开侧边栏 → **PBR Baker** 面板
3. 选择目标引擎（如 **Unity URP**）和材质类型（**Metallic-Roughness**）
4. 点击 **"一键烘焙"** — 等待完成
5. 贴图输出到设置的路径，按 `对象名_分辨率_通道名.png` 命名

### 质量设置参考

| 预设 | 分辨率 | 采样数 | 边距 | 抗锯齿 | 适用场景 |
|------|--------|--------|------|--------|----------|
| Draft | 1024 | 64 | 4px | 1x | 快速迭代预览 |
| Medium | 2048 | 128 | 8px | 4x | 移动端/一般游戏 |
| High | 4096 | 256 | 16px | 8x | PC/主机游戏 |
| Ultra | 8192 | 512 | 32px | 16x | 电影级离线渲染 |

---

## 设计参考与借鉴

本插件的开发过程中，深入研究并参考了以下优秀的开源项目和 Blender 内置功能：

### paws_bakery（主要参考）

[Python's Auto-Weighted Baker](https://github.com/passivestar/paws_bakery) 是一个优秀的 Blender 自动化烘焙插件。PBR Baker 在以下方面借鉴了其设计：

- **烘焙 pass 配置**：Cycles 烘焙参数的设置方式
- **图像保存策略**：使用 `image.save()` 而非 `save_render()` 来规避 View Transform（Filmic/AgX）的二次色调映射，确保贴图色彩准确
- **多通道迭代烘焙架构**：逐个通道切换 Bake Type、执行烘焙、保存结果的流水线模式

### Ucupaint / YPaint（兼容目标）

[Ucupaint](https://github.com/ucupaint/ucupaint) 是 Blender 生态中最流行的 PBR 纹理层绘制插件之一。为了最大化工作流兼容性，PBR Baker 实现了：

- **完整兼容层**（`core/ucupaint_compat.py`）：直接识别和处理 Ucupaint 管理的材质
- **通道名称动态匹配**：支持 Ucupaint 默认命名和用户自定义名称的模糊匹配
- **非侵入式烘焙**：烘焙期间临时修改 Ucupaint 材质输出，完成后完全恢复

### Blender 原生 Principled BSDF 烘焙管线

PBR Baker 基于 Blender 内置的 **Principled BSDF** 着色器模型，充分利用了：

- **原生 Bake Type**（ROUGHNESS / NORMAL / AO / DIFFUSE）：对于 Blender 原生支持的通道，直接使用内置烘焙类型，确保精度
- **EMIT Bake + 节点提取**：对于非原生通道（Metallic、Emission、Clearcoat 等），通过 Emission 节点 + 上游节点链复制来实现
- **稳定的临时图像创建**：使用 GPU 兼容的浮点图像格式，避免 Cycles GPU 烘焙的缓冲区大小错误

### 通用 Blender 插件设计模式

- **属性系统**：Scene / Material / Object 三级 PropertyGroup，遵循 Blender Python API 最佳实践
- **增量通道初始化**：`init_channel_enables()` 支持升级时自动补充新增通道，不丢失已有设置
- **注册/注销安全**：完整的 `register()` / `unregister()` 生命周期管理，支持插件启用/禁用而不重启

---

## API 接口

### 场景属性 (`bpy.types.Scene.pbr_baker`)

| 属性 | 类型 | 说明 |
|------|------|------|
| `game_engine` | Enum | 目标游戏引擎 |
| `material_type` | Enum | 材质类型 |
| `render_engine` | Enum | 渲染引擎（Cycles/Eevee） |
| `resolution` | Enum | 输出分辨率 |
| `samples` | Int | 渲染采样数 |
| `quality_preset` | Enum | 质量预设 |
| `margin_size` | Int | UV 边缘扩展（px） |
| `anti_aliasing` | Int | 抗锯齿级别 |
| `output_format` | Enum | 输出格式（PNG/TGA/EXR） |
| `color_depth` | Enum | 色彩深度（8/16/32） |
| `output_path` | String | 输出目录 |
| `naming_rule` | String | 文件命名规则 |
| `bake_device` | Enum | 烘焙设备（GPU/CPU） |
| `use_denoise` | Bool | 使用降噪 |
| `use_udim` | Bool | 使用 UDIM |
| `is_baking` | Bool | 正在烘焙（只读） |
| `bake_progress` | Float | 烘焙进度（0-1） |

### Python 脚本示例

```python
import bpy

# 获取场景属性
props = bpy.context.scene.pbr_baker

# 配置烘焙
props.game_engine = 'unity_urp'
props.material_type = 'metallic_roughness'
props.render_engine = 'cycles'
props.quality_preset = 'high'
props.output_path = '//Textures/'
props.output_format = 'PNG'
props.bake_device = 'GPU'

# 执行烘焙
bpy.ops.pbr_baker.bake_selected()

# 一键快速烘焙
bpy.ops.pbr_baker.quick_bake()

# 导出贴图
bpy.ops.pbr_baker.export_textures(directory='//Exports/', file_format='PNG')

# 智能检测通道
bpy.ops.pbr_baker.auto_detect_channels()

# 批量烘焙
bpy.ops.pbr_baker.batch_export(directory='//Batch/')
```

### 操作符列表

| 操作符 | 说明 |
|--------|------|
| `pbr_baker.bake_selected` | 烘焙选中对象 |
| `pbr_baker.bake_all` | 烘焙所有对象 |
| `pbr_baker.quick_bake` | 一键烘焙 |
| `pbr_baker.cancel_bake` | 取消烘焙 |
| `pbr_baker.auto_detect_channels` | 智能检测通道 |
| `pbr_baker.select_all_channels` | 全选通道 |
| `pbr_baker.deselect_all_channels` | 清空通道 |
| `pbr_baker.preview_original` | 预览原始材质 |
| `pbr_baker.preview_baked` | 预览烘焙结果 |
| `pbr_baker.compare_preview` | 对比预览 |
| `pbr_baker.export_textures` | 导出贴图 |
| `pbr_baker.batch_export` | 批量导出 |

---

## 故障排除

| 问题 | 可能原因 | 解决方案 |
|------|----------|----------|
| 烘焙结果全黑 | 无 Principled BSDF 或 UV 未展开 | 使用 Principled BSDF；展开 UV |
| UV 边缘黑边 | Margin 太小 | 增大 Margin Size（16–32px） |
| 贴图色彩发灰 | View Transform 二次色调映射 | 插件已自动处理，如仍有问题检查 exr 格式 |
| GPU 烘焙失败 | Cycles GPU 缓冲区大小不匹配 | 切换到 CPU 或降低分辨率 |
| 速度很慢 | 分辨率/采样过高 | 使用 Draft 预设或 Eevee 引擎 |
| "No valid objects" | 未选择 Mesh 对象 | 在 3D 视口中选择 Mesh 对象 |

---

## 版本历史

### v1.0.0（2026-06-26）

首次正式发布：

- 8 种材质类型完整烘焙支持
- 20+ 烘焙通道
- Cycles / Eevee 双引擎
- 5 大游戏引擎预设
- Ucupaint 兼容层
- Modal 进度交互
- GPU/CPU 设备选择
- UDIM 支持
- PNG / TGA / OpenEXR 多格式输出
- 完整错误检测与自动修复系统

---

## 许可证

本插件基于 **GNU General Public License v3.0** 发布。详见 [LICENSE](LICENSE) 文件。

---

## 致谢

感谢以下项目和社区：

- **[paws_bakery](https://github.com/passivestar/paws_bakery)** — 烘焙架构和色彩管理方案的重要参考
- **[Ucupaint](https://github.com/ucupaint/ucupaint)** — 优秀的 PBR 纹理绘制插件，推动了兼容层设计
- **Blender Foundation** — 强大的开源 3D 创作套件
- **Principled BSDF** — 由 Disney Animation 和 Pixar 推动的行业标准 PBR 模型
