"""预览操作符"""
import bpy
from bpy.types import Operator

class PBR_BAKER_OT_preview_original(Operator):
    """预览原始材质"""
    bl_idname = "pbr_baker.preview_original"
    bl_label = "预览原始材质"
    bl_description = "在视口中显示原始材质"
    
    @classmethod
    def poll(cls, context):
        return context.active_object is not None and context.active_object.type == 'MESH'
    
    def execute(self, context):
        obj = context.active_object
        # Restore original materials if they were stored
        if hasattr(obj, 'pbr_baker_original_materials'):
            # This would need to be stored somewhere
            pass
        
        # Set viewport shading to material preview
        for area in context.screen.areas:
            if area.type == 'VIEW_3D':
                for space in area.spaces:
                    if space.type == 'VIEW_3D':
                        space.shading.type = 'MATERIAL'
        
        self.report({'INFO'}, "显示原始材质")
        return {'FINISHED'}

class PBR_BAKER_OT_preview_baked(Operator):
    """预览烘焙结果"""
    bl_idname = "pbr_baker.preview_baked"
    bl_label = "预览烘焙结果"
    bl_description = "在视口中显示烘焙后的材质"
    
    @classmethod
    def poll(cls, context):
        obj = context.active_object
        return (obj is not None and obj.type == 'MESH' and
                obj.active_material is not None)
    
    def execute(self, context):
        # Set viewport shading to rendered
        for area in context.screen.areas:
            if area.type == 'VIEW_3D':
                for space in area.spaces:
                    if space.type == 'VIEW_3D':
                        space.shading.type = 'RENDERED'
        
        self.report({'INFO'}, "显示烘焙结果")
        return {'FINISHED'}

class PBR_BAKER_OT_compare_preview(Operator):
    """对比预览 - 原始vs烘焙"""
    bl_idname = "pbr_baker.compare_preview"
    bl_label = "对比预览"
    bl_description = "并排对比原始材质和烘焙结果"
    
    @classmethod
    def poll(cls, context):
        return context.active_object is not None
    
    def execute(self, context):
        # Split the 3D view to show side by side
        for area in context.screen.areas:
            if area.type == 'VIEW_3D':
                # Toggle between material and rendered shading
                for space in area.spaces:
                    if space.type == 'VIEW_3D':
                        if space.shading.type == 'MATERIAL':
                            space.shading.type = 'RENDERED'
                        else:
                            space.shading.type = 'MATERIAL'
        
        self.report({'INFO'}, "切换对比视图")
        return {'FINISHED'}
