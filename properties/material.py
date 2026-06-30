"""材质级属性定义"""
import bpy
from bpy.types import PropertyGroup
from bpy.props import (
    StringProperty, BoolProperty, EnumProperty,
    PointerProperty, IntProperty
)

class PBRBakerMaterialProperties(PropertyGroup):
    """PBR Baker材质属性 - 存储在材质上的烘焙相关信息"""
    
    # Material metadata
    material_type: EnumProperty(
        name="材质类型",
        items=[
            ('metallic_roughness', 'Metallic-Roughness', ''),
            ('specular_glossiness', 'Specular-Glossiness', ''),
            ('transparent', 'Transparent', ''),
            ('sss', 'SSS', ''),
            ('anisotropic', 'Anisotropic', ''),
            ('emission', 'Emission', ''),
            ('displacement', 'Displacement', ''),
            ('clearcoat', 'Clearcoat', ''),
        ],
        default='metallic_roughness',
    )
    
    # Bake status
    is_baked: BoolProperty(
        name="已烘焙",
        description="此材质是否已经烘焙过",
        default=False,
    )
    
    last_bake_time: StringProperty(
        name="上次烘焙时间",
        description="上次烘焙的时间戳",
        default="",
    )
    
    bake_count: IntProperty(
        name="烘焙次数",
        default=0,
    )
    
    # Quick bake settings (override scene settings)
    use_custom_settings: BoolProperty(
        name="使用自定义设置",
        description="使用材质特定的烘焙设置而非场景全局设置",
        default=False,
    )
    
    custom_resolution: EnumProperty(
        name="分辨率",
        items=[
            ('512', '512', ''),
            ('1024', '1024', ''),
            ('2048', '2048', ''),
            ('4096', '4096', ''),
            ('8192', '8192', ''),
        ],
        default='2048',
    )
    
    # Baked texture paths
    baked_base_color_path: StringProperty(name="Base Color路径", default="")
    baked_metallic_path: StringProperty(name="Metallic路径", default="")
    baked_roughness_path: StringProperty(name="Roughness路径", default="")
    baked_normal_path: StringProperty(name="Normal路径", default="")
    baked_ao_path: StringProperty(name="AO路径", default="")
    baked_emission_path: StringProperty(name="Emission路径", default="")

def _safe_unregister_by_name(cls_name):
    """按类名从 bpy.types 查找并注销已注册的类。"""
    old_cls = getattr(bpy.types, cls_name, None)
    if old_cls is not None:
        try:
            bpy.utils.unregister_class(old_cls)
        except RuntimeError:
            pass


def register():
    """安全注册：先解除 Material 上的 PointerProperty 绑定再注销旧类。"""
    if hasattr(bpy.types.Material, 'pbr_baker'):
        del bpy.types.Material.pbr_baker

    _safe_unregister_by_name('PBRBakerMaterialProperties')

    try:
        bpy.utils.register_class(PBRBakerMaterialProperties)
    except ValueError:
        try:
            bpy.utils.unregister_class(PBRBakerMaterialProperties)
        except RuntimeError:
            pass
        bpy.utils.register_class(PBRBakerMaterialProperties)

    bpy.types.Material.pbr_baker = PointerProperty(type=PBRBakerMaterialProperties)


def unregister():
    if hasattr(bpy.types.Material, 'pbr_baker'):
        del bpy.types.Material.pbr_baker
    _safe_unregister_by_name('PBRBakerMaterialProperties')
