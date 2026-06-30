"""场景级属性定义"""
import bpy
from bpy.types import PropertyGroup
from bpy.props import (
    StringProperty, IntProperty, FloatProperty,
    EnumProperty, BoolProperty, PointerProperty,
    CollectionProperty
)
from bpy.app.handlers import persistent

# Resolution options (powers of 2)
RESOLUTION_ITEMS = [
    ('512', '512', '512x512'),
    ('1024', '1024', '1024x1024'),
    ('2048', '2048', '2048x2048'),
    ('4096', '4096', '4096x4096'),
    ('8192', '8192', '8192x8192'),
]

RENDER_ENGINE_ITEMS = [
    ('CYCLES', 'Cycles', '物理精确光线追踪'),
]

OUTPUT_FORMAT_ITEMS = [
    ('PNG', 'PNG', 'PNG格式，支持透明通道'),
    ('TARGA', 'TGA', 'Targa格式，游戏引擎常用'),
    ('OPEN_EXR', 'OpenEXR', 'OpenEXR格式，支持HDR'),
]

MARGIN_TYPE_ITEMS = [
    ('ADJACENT_FACES', 'Adjacent Faces', '使用相邻UV岛像素'),
    ('EXTEND', 'Extend', '扩展边缘像素'),
]

NAMING_RULE_ITEMS = [
    ('{set_name}_{size}_{type_short}', '纹理集_尺寸_通道', '例如: Material_2048_base_color'),
    ('{set_name}_{type_short}', '纹理集_通道', '例如: Material_base_color'),
    ('{object}_{size}_{type_short}', '对象_尺寸_通道', '例如: Cube_2048_base_color'),
    ('{object}_{type_short}', '对象_通道', '例如: Cube_base_color'),
]

QUALITY_PRESET_ITEMS = [
    ('draft', '草稿', '1024分辨率, 64采样'),
    ('medium', '中等', '2048分辨率, 128采样'),
    ('high', '高质量', '4096分辨率, 256采样'),
    ('ultra', '超高', '8192分辨率, 512采样'),
    ('custom', '自定义', '使用手动设置的参数'),
]

# Channel enable properties - one bool per channel
CHANNEL_ENABLE_ITEMS = [
    ('base_color', 'Base Color', '基础颜色'),
    ('metallic', 'Metallic', '金属度'),
    ('roughness', 'Roughness', '粗糙度'),
    ('normal', 'Normal', '法线'),
    ('ao', 'Ambient Occlusion', '环境光遮蔽'),
    ('height', 'Height', '高度'),
    ('emission', 'Emission', '自发光'),
    ('alpha', 'Alpha', '透明度'),
    ('specular', 'Specular', '镜面反射'),
    ('glossiness', 'Glossiness', '光泽度'),
    ('diffuse', 'Diffuse', '漫反射'),
    ('refraction', 'Refraction', '折射'),
    ('clearcoat', 'Clearcoat', '清漆'),
    ('clearcoat_roughness', 'Clearcoat Roughness', '清漆粗糙度'),
    ('anisotropic', 'Anisotropic', '各向异性'),
    ('anisotropic_direction', 'Anisotropic Direction', '各向异性方向'),
    ('sss_weight', 'SSS Weight', 'SSS权重'),
    ('sss_radius', 'SSS Radius', 'SSS半径'),
    ('subsurface', 'Subsurface', '次表面'),
    ('ior', 'IOR', '折射率'),
]

class PBRBakerChannelEnable(PropertyGroup):
    """单个通道的启用状态"""
    channel_id: StringProperty(name="Channel ID")
    enabled: BoolProperty(name="Enable", default=False)
    display_name: StringProperty(name="Display Name")


class PBRBakerBakeObject(PropertyGroup):
    """烘焙对象列表项"""
    obj_name: StringProperty(name="对象名称")
    obj_ptr: PointerProperty(
        name="Object",
        type=bpy.types.Object,
    )
    enabled: BoolProperty(name="Enabled", default=True)

class PBRBakerSceneProperties(PropertyGroup):
    """PBR Baker场景属性"""
    
    # 烘焙对象列表
    bake_objects: CollectionProperty(type=PBRBakerBakeObject)
    bake_objects_index: IntProperty(name="Index", default=0)
    
    # Render engine (always Cycles for baking)
    render_engine: EnumProperty(
        name="渲染引擎",
        description="用于烘焙的渲染引擎",
        items=RENDER_ENGINE_ITEMS,
        default='CYCLES',
    )
    
    # Quality settings
    quality_preset: EnumProperty(
        name="质量预设",
        description="选择烘焙质量预设",
        items=QUALITY_PRESET_ITEMS,
        default='medium',
        update=lambda self, context: self.apply_quality_preset(),
    )
    
    resolution: EnumProperty(
        name="分辨率",
        description="烘焙贴图分辨率",
        items=RESOLUTION_ITEMS,
        default='2048',
    )
    
    samples: IntProperty(
        name="采样数",
        description="烘焙采样数（值越大越平滑但越慢）",
        default=256,
        min=1,
        max=4096,
    )
    
    anti_aliasing: IntProperty(
        name="抗锯齿",
        description="抗锯齿等级",
        default=4,
        min=1,
        max=16,
    )
    
    margin_type: EnumProperty(
        name="边缘处理",
        description="UV边缘处理方式",
        items=MARGIN_TYPE_ITEMS,
        default='ADJACENT_FACES',
    )
    
    margin_size: IntProperty(
        name="边缘大小",
        description="边缘扩展像素数",
        default=16,
        min=0,
        max=64,
    )
    
    # Output settings
    output_format: EnumProperty(
        name="输出格式",
        description="烘焙贴图输出格式",
        items=OUTPUT_FORMAT_ITEMS,
        default='PNG',
    )
    
    color_depth: EnumProperty(
        name="色彩深度",
        description="输出色彩深度",
        items=[
            ('8', '8位', '标准8位色彩'),
            ('16', '16位', '高精度16位色彩'),
            ('32', '32位浮点', '32位浮点色彩（HDR）'),
        ],
        default='8',
    )
    
    output_path: StringProperty(
        name="输出路径",
        description="烘焙贴图输出目录（默认使用 blend 文件路径）",
        subtype='DIR_PATH',
        default="",
    )
    
    naming_rule: EnumProperty(
        name="命名规则",
        description="输出文件命名规则",
        items=NAMING_RULE_ITEMS,
        default='{set_name}_{size}_{type_short}',
    )
    
    overwrite_existing: BoolProperty(
        name="覆盖已存在文件",
        description="如果输出文件已存在则覆盖",
        default=True,
    )
    
    auto_create_material: BoolProperty(
        name="自动创建材质",
        description="烘焙完成后自动创建使用烘焙贴图的材质",
        default=True,
    )
    
    selected_to_active: BoolProperty(
        name="所选物体 -> 活动物体",
        description="从所选物体烘焙到活动物体（用于高模烘焙到低模）",
        default=False,
    )
    
    use_cage: BoolProperty(
        name="罩体",
        description="使用罩体对象进行烘焙（罩体应略大于目标物体）",
        default=False,
    )
    
    cage_object: PointerProperty(
        name="罩体对象",
        description="用作罩体的网格对象（应略大于活动物体）",
        type=bpy.types.Object,
        poll=lambda self, obj: obj.type == 'MESH',
    )
    
    cage_extrusion: FloatProperty(
        name="挤出",
        description="笼体挤出距离（用于所选物体到活动物体烘焙）",
        default=0.0,
        min=0.0,
        max=100.0,
    )
    
    cage_max_ray_distance: FloatProperty(
        name="最大光线距离",
        description="最大光线距离（用于所选物体到活动物体烘焙）",
        default=0.0,
        min=0.0,
        max=1000.0,
    )

    cage_scale: FloatProperty(
        name="罩体缩放",
        description="罩体沿法线方向的膨胀距离（拖动滑块时实时应用到网格）",
        default=0.05,
        min=0.0,
        max=1.0,
        precision=4,
        update=lambda self, context: _on_cage_scale_update(context),
    )

    # UI state
    show_advanced: BoolProperty(name="显示高级选项", default=False)
    show_channels: BoolProperty(name="显示通道选择", default=True)
    show_quality: BoolProperty(name="显示质量控制", default=True)
    show_output: BoolProperty(name="显示输出设置", default=True)
    
    # Channel preset
    selected_channel_preset: StringProperty(name="选中的通道预设", default="")

    # Channel enables - stored as collection
    channel_enables: CollectionProperty(type=PBRBakerChannelEnable)
    
    # Advanced bake options
    bake_device: EnumProperty(
        name="烘焙设备",
        items=[
            ('GPU', 'GPU', '使用GPU加速烘焙'),
            ('CPU', 'CPU', '使用CPU烘焙'),
        ],
        default='GPU',
    )
    use_denoise: BoolProperty(name="启用降噪", default=False)
    use_udim: BoolProperty(name="UDIM Tiles", default=False)

    # Bake status
    is_baking: BoolProperty(name="正在烘焙", default=False)

    def get_enabled_channels(self):
        """获取已启用的通道ID列表"""
        return [ch.channel_id for ch in self.channel_enables if ch.enabled]

    def apply_quality_preset(self):
        """应用质量预设"""
        from ..core.channels import get_quality_preset

        if self.quality_preset == 'custom':
            return

        preset = get_quality_preset(self.quality_preset)
        if preset:
            self.resolution = str(preset['resolution'])
            self.samples = preset['samples']
            self.margin_size = preset['margin']
            self.anti_aliasing = preset['aa_samples']


def _on_cage_scale_update(context):
    """罩体缩放值变化时的实时回调：立即将新值写入罩体网格数据"""
    if not hasattr(bpy.types.Scene, 'pbr_baker'):
        return
    props = context.scene.pbr_baker
    cage_obj = props.cage_object
    if not cage_obj or cage_obj.name not in bpy.data.objects:
        return
    # 调用 sidebar.py 中的实现
    from ..ui.sidebar import _apply_cage_inflation
    _apply_cage_inflation(cage_obj, props.cage_scale)

@persistent
def save_post_handler(dummy):
    """保存文件后自动更新输出路径"""
    if hasattr(bpy.context, 'scene') and hasattr(bpy.types.Scene, 'pbr_baker'):
        props = bpy.context.scene.pbr_baker
        # 如果输出路径为空，自动设置为 blend 文件所在路径
        if not props.output_path and bpy.data.filepath:
            import os
            blend_dir = os.path.dirname(bpy.data.filepath)
            props.output_path = os.path.join(blend_dir, "baked_textures")


@persistent
def load_post_handler(dummy):
    """打开文件后自动恢复输出路径"""
    import os
    for scene in bpy.data.scenes:
        if hasattr(scene, 'pbr_baker'):
            props = scene.pbr_baker
            if bpy.data.filepath:
                blend_dir = os.path.dirname(bpy.data.filepath)
                default_path = os.path.join(blend_dir, "baked_textures")
                # 如果输出路径为空，或者指向的是旧默认路径，则更新为当前 blend 文件对应的路径
                if not props.output_path:
                    props.output_path = default_path


def _safe_unregister_by_name(cls_name):
    """按类名从 bpy.types 查找并注销已注册的类。"""
    old_cls = getattr(bpy.types, cls_name, None)
    if old_cls is not None:
        try:
            bpy.utils.unregister_class(old_cls)
        except RuntimeError:
            pass


def register():
    """安全注册：先清理残留旧类，再注册新类。"""
    # 关键步骤1：先解除 Scene / Material / Object 上的 PointerProperty 绑定
    # 否则 CollectionProperty(type=PBRBakerChannelEnable) 即使 unregister_class
    # 也会因为引用了旧类而保留其注册表项
    if hasattr(bpy.types.Scene, 'pbr_baker'):
        del bpy.types.Scene.pbr_baker

    # 关键步骤2：先按名称注销可能残留的旧类（处理脚本重载）
    _safe_unregister_by_name('PBRBakerSceneProperties')
    _safe_unregister_by_name('PBRBakerBakeObject')
    _safe_unregister_by_name('PBRBakerChannelEnable')

    # 按依赖顺序注册（ChannelEnable 必须在最前，被 Scene 引用）
    for cls in [PBRBakerChannelEnable, PBRBakerBakeObject, PBRBakerSceneProperties]:
        try:
            bpy.utils.register_class(cls)
        except ValueError:
            # 重新注销再试一次（处理 Blender 内部状态残留）
            try:
                bpy.utils.unregister_class(cls)
            except RuntimeError:
                pass
            bpy.utils.register_class(cls)

    bpy.types.Scene.pbr_baker = PointerProperty(type=PBRBakerSceneProperties)

    if save_post_handler not in bpy.app.handlers.save_post:
        bpy.app.handlers.save_post.append(save_post_handler)
    if load_post_handler not in bpy.app.handlers.load_post:
        bpy.app.handlers.load_post.append(load_post_handler)


def unregister():
    """安全注销：通过 bpy.types 按名称查找实际注册的类。"""
    if save_post_handler in bpy.app.handlers.save_post:
        bpy.app.handlers.save_post.remove(save_post_handler)
    if load_post_handler in bpy.app.handlers.load_post:
        bpy.app.handlers.load_post.remove(load_post_handler)

    # 先解除 Scene 上的 PointerProperty 绑定，再注销类
    if hasattr(bpy.types.Scene, 'pbr_baker'):
        del bpy.types.Scene.pbr_baker

    _safe_unregister_by_name('PBRBakerSceneProperties')
    _safe_unregister_by_name('PBRBakerBakeObject')
    _safe_unregister_by_name('PBRBakerChannelEnable')
