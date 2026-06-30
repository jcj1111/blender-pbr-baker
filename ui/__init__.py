"""UI模块"""
import bpy
from .sidebar import (
    PBR_BAKER_PT_main_panel,
    PBR_BAKER_UL_bake_objects,
    PBR_BAKER_MT_channel_preset_menu,
)
from .material_panel import PBR_BAKER_PT_material_panel
from .preview import PBR_BAKER_PT_preview_panel

classes = [
    PBR_BAKER_UL_bake_objects,
    PBR_BAKER_PT_main_panel,
    PBR_BAKER_PT_material_panel,
    PBR_BAKER_PT_preview_panel,
    PBR_BAKER_MT_channel_preset_menu,
]

def register():
    for cls in classes:
        try:
            bpy.utils.register_class(cls)
        except (RuntimeError, TypeError):
            pass

def unregister():
    for cls in reversed(classes):
        try:
            bpy.utils.unregister_class(cls)
        except (RuntimeError, TypeError):
            pass
