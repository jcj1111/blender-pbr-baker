"""对象级属性定义"""
import bpy
from bpy.types import PropertyGroup
from bpy.props import (
    BoolProperty, StringProperty, IntProperty,
    EnumProperty, PointerProperty
)

class PBRBakerObjectProperties(PropertyGroup):
    """PBR Baker对象属性"""
    
    # UV validation status
    has_valid_uv: BoolProperty(
        name="UV有效",
        default=False,
    )
    
    uv_overlap_warning: BoolProperty(
        name="UV重叠警告",
        default=False,
    )
    
    # Bake priority for batch baking
    bake_priority: IntProperty(
        name="烘焙优先级",
        description="批量烘焙时的处理顺序",
        default=0,
        min=0,
        max=100,
    )
    
    # Include/exclude from batch bake
    include_in_batch: BoolProperty(
        name="包含在批量烘焙中",
        default=True,
    )
    
    # Object type hint
    object_type_hint: EnumProperty(
        name="对象类型提示",
        items=[
            ('AUTO', '自动', '自动检测'),
            ('CHARACTER', '角色', '角色模型'),
            ('ENVIRONMENT', '环境', '环境模型'),
            ('PROP', '道具', '道具模型'),
            ('VEHICLE', '载具', '载具模型'),
        ],
        default='AUTO',
    )

def _safe_unregister_by_name(cls_name):
    """按类名从 bpy.types 查找并注销已注册的类。"""
    old_cls = getattr(bpy.types, cls_name, None)
    if old_cls is not None:
        try:
            bpy.utils.unregister_class(old_cls)
        except RuntimeError:
            pass


def register():
    """安全注册：先解除 Object 上的 PointerProperty 绑定再注销旧类。"""
    if hasattr(bpy.types.Object, 'pbr_baker'):
        del bpy.types.Object.pbr_baker

    _safe_unregister_by_name('PBRBakerObjectProperties')

    try:
        bpy.utils.register_class(PBRBakerObjectProperties)
    except ValueError:
        try:
            bpy.utils.unregister_class(PBRBakerObjectProperties)
        except RuntimeError:
            pass
        bpy.utils.register_class(PBRBakerObjectProperties)

    bpy.types.Object.pbr_baker = PointerProperty(type=PBRBakerObjectProperties)


def unregister():
    if hasattr(bpy.types.Object, 'pbr_baker'):
        del bpy.types.Object.pbr_baker
    _safe_unregister_by_name('PBRBakerObjectProperties')
