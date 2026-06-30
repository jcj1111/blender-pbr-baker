"""操作符模块"""
import bpy
from .bake import (
    PBR_BAKER_OT_bake_selected,
    PBR_BAKER_OT_bake_all,
    PBR_BAKER_OT_cancel_bake,
    PBR_BAKER_OT_quick_bake,
    PBR_BAKER_OT_auto_detect_channels,
)
from .preview import (
    PBR_BAKER_OT_preview_original,
    PBR_BAKER_OT_preview_baked,
    PBR_BAKER_OT_compare_preview,
)
from .export import (
    PBR_BAKER_OT_export_textures,
    PBR_BAKER_OT_batch_export,
)
from ..ui.sidebar import (
    PBR_BAKER_OT_select_all_channels,
    PBR_BAKER_OT_deselect_all_channels,
    PBR_BAKER_OT_apply_channel_preset,
    PBR_BAKER_OT_add_bake_object,
    PBR_BAKER_OT_remove_bake_object,
    PBR_BAKER_OT_clear_bake_objects,
    PBR_BAKER_OT_select_bake_object,
    PBR_BAKER_OT_toggle_cage,
    PBR_BAKER_OT_apply_cage,
    PBR_BAKER_OT_toggle_cage_viewport,
    PBR_BAKER_OT_toggle_cage_viewport_disable,
    PBR_BAKER_OT_toggle_cage_render_disable,
)

classes = [
    PBR_BAKER_OT_bake_selected,
    PBR_BAKER_OT_bake_all,
    PBR_BAKER_OT_cancel_bake,
    PBR_BAKER_OT_quick_bake,
    PBR_BAKER_OT_auto_detect_channels,
    PBR_BAKER_OT_preview_original,
    PBR_BAKER_OT_preview_baked,
    PBR_BAKER_OT_compare_preview,
    PBR_BAKER_OT_export_textures,
    PBR_BAKER_OT_batch_export,
    PBR_BAKER_OT_select_all_channels,
    PBR_BAKER_OT_deselect_all_channels,
    PBR_BAKER_OT_apply_channel_preset,
    PBR_BAKER_OT_add_bake_object,
    PBR_BAKER_OT_remove_bake_object,
    PBR_BAKER_OT_clear_bake_objects,
    PBR_BAKER_OT_select_bake_object,
    PBR_BAKER_OT_toggle_cage,
    PBR_BAKER_OT_apply_cage,
    PBR_BAKER_OT_toggle_cage_viewport,
    PBR_BAKER_OT_toggle_cage_viewport_disable,
    PBR_BAKER_OT_toggle_cage_render_disable,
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
