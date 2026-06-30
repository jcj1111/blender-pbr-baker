"""导出操作符"""
import bpy
import os
from bpy.types import Operator
from bpy.props import StringProperty, BoolProperty
from bpy_extras.io_utils import ExportHelper

class PBR_BAKER_OT_export_textures(Operator, ExportHelper):
    """导出烘焙贴图"""
    bl_idname = "pbr_baker.export_textures"
    bl_label = "导出贴图"
    bl_description = "将烘焙的贴图导出到指定目录"
    
    filename_ext = ""
    
    filter_glob: StringProperty(
        default="*.png;*.tga;*.exr",
        options={'HIDDEN'},
    )
    
    directory: StringProperty(subtype='DIR_PATH')
    
    @classmethod
    def poll(cls, context):
        return context.scene is not None
    
    def execute(self, context):
        props = context.scene.pbr_baker
        
        if not self.directory:
            self.report({'ERROR'}, "请指定导出目录")
            return {'CANCELLED'}
        
        # Ensure directory exists
        os.makedirs(self.directory, exist_ok=True)
        
        exported_count = 0
        
        # Export all baked images
        for image in bpy.data.images:
            if image.filepath and image.has_data:
                filepath = os.path.join(self.directory, os.path.basename(bpy.path.abspath(image.filepath)))
                image.save_render(filepath)
                exported_count += 1
        
        self.report({'INFO'}, f"已导出 {exported_count} 张贴图到 {self.directory}")
        return {'FINISHED'}

class PBR_BAKER_OT_batch_export(Operator):
    """批量导出所有烘焙贴图"""
    bl_idname = "pbr_baker.batch_export"
    bl_label = "批量导出"
    bl_description = "批量导出所有对象的烘焙贴图"
    
    @classmethod
    def poll(cls, context):
        return context.scene is not None
    
    def execute(self, context):
        props = context.scene.pbr_baker
        output_path = bpy.path.abspath(props.output_path)
        
        if not output_path:
            self.report({'ERROR'}, "请先设置输出路径")
            return {'CANCELLED'}
        
        os.makedirs(output_path, exist_ok=True)
        
        exported_count = 0
        for image in bpy.data.images:
            if image.filepath and image.has_data:
                filepath = os.path.join(output_path, os.path.basename(bpy.path.abspath(image.filepath)))
                image.save_render(filepath)
                exported_count += 1
        
        self.report({'INFO'}, f"批量导出完成，共 {exported_count} 张贴图")
        return {'FINISHED'}
