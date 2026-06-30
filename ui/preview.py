"""预览系统面板"""
import bpy
from bpy.types import Panel, Operator

class PBR_BAKER_PT_preview_panel(Panel):
    """烘焙预览面板"""
    bl_label = "PBR Baker 预览"
    bl_idname = "PBR_BAKER_PT_preview_panel"
    bl_space_type = 'IMAGE_EDITOR'
    bl_region_type = 'UI'
    bl_category = "PBR Baker"
    
    @classmethod
    def poll(cls, context):
        return context.space_data.image is not None
    
    def draw(self, context):
        layout = self.layout
        image = context.space_data.image
        
        # Image info
        box = layout.box()
        box.label(text=f"图像: {image.name}", icon='IMAGE_DATA')
        col = box.column(align=True)
        col.label(text=f"尺寸: {image.size[0]}x{image.size[1]}")
        col.label(text=f"色彩空间: {image.colorspace_settings.name}")
        
        if image.filepath:
            col.label(text=f"路径: {bpy.path.basename(image.filepath)}")
        
        # Preview actions
        layout.separator()
        col = layout.column(align=True)
        col.operator("pbr_baker.preview_original", text="查看原始材质", icon='MATERIAL')
        col.operator("pbr_baker.preview_baked", text="查看烘焙结果", icon='RENDER_STILL')
        col.operator("pbr_baker.compare_preview", text="对比模式", icon='VIEWZOOM')
        
        # Quality info
        layout.separator()
        box = layout.box()
        box.label(text="质量信息", icon='INFO')
        col = box.column(align=True)
        
        # Check if image has valid data
        if image.has_data:
            col.label(text="状态: 有效", icon='CHECKMARK')
        else:
            col.label(text="状态: 无数据", icon='ERROR')
        
        # Pixel statistics (simplified)
        if image.has_data:
            col.label(text=f"像素数: {image.size[0] * image.size[1]:,}")
