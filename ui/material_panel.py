"""材质属性面板集成"""
import bpy
from bpy.types import Panel

class PBR_BAKER_PT_material_panel(Panel):
    """材质属性中的PBR Baker快捷入口"""
    bl_label = "PBR Baker 快速烘焙"
    bl_idname = "PBR_BAKER_PT_material_panel"
    bl_space_type = 'PROPERTIES'
    bl_region_type = 'WINDOW'
    bl_context = "material"
    bl_options = {'DEFAULT_CLOSED'}
    
    @classmethod
    def poll(cls, context):
        return context.material is not None
    
    def draw(self, context):
        layout = self.layout
        mat = context.material
        props = context.scene.pbr_baker
        mat_props = mat.pbr_baker
        
        # Material info
        box = layout.box()
        box.label(text=f"材质: {mat.name}", icon='MATERIAL')
        
        # Bake status
        if mat_props.is_baked:
            row = box.row()
            row.label(text=f"已烘焙 {mat_props.bake_count} 次", icon='CHECKMARK')
            if mat_props.last_bake_time:
                row = box.row()
                row.label(text=f"上次: {mat_props.last_bake_time}", icon='TIME')
        
        # Custom settings
        box = layout.box()
        box.prop(mat_props, "use_custom_settings", text="自定义设置")
        
        if mat_props.use_custom_settings:
            col = box.column(align=True)
            col.prop(mat_props, "custom_resolution", text="分辨率")
        
        # Quick actions
        layout.separator()
        
        # Show current config summary
        box = layout.box()
        box.label(text="当前配置:", icon='INFO')
        col = box.column(align=True)
        col.label(text=f"分辨率: {props.resolution}")
        col.label(text=f"通道: {len(props.get_enabled_channels())} 个")
        
        # Quick bake button
        layout.separator()
        row = layout.row(align=True)
        row.scale_y = 1.5
        row.operator("pbr_baker.quick_bake", text="一键烘焙当前材质", icon='RENDER_STILL')
        
        # Additional actions
        row = layout.row(align=True)
        row.operator("pbr_baker.preview_original", text="原始", icon='MATERIAL')
        row.operator("pbr_baker.preview_baked", text="烘焙", icon='RENDER_STILL')
        row.operator("pbr_baker.compare_preview", text="对比", icon='VIEWZOOM')
