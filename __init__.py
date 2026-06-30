bl_info = {
    "name": "PBR Baker",
    "author": "精彩吉",
    "version": (1, 0, 0),
    "blender": (5, 1, 0),
    "location": "View3D > Sidebar > PBR Baker",
    "description": "专业级PBR材质烘焙插件，支持多种游戏引擎和材质类型",
    "warning": "",
    "doc_url": "",
    "category": "Material",
}

import bpy
from bpy.app.handlers import persistent
from . import properties
from . import operators
from . import ui
from .core import channels

@persistent
def load_post_handler(dummy):
    """场景加载后初始化通道"""
    if hasattr(bpy.context, 'scene') and hasattr(bpy.types.Scene, 'pbr_baker'):
        props = bpy.context.scene.pbr_baker
        if not props.channel_enables:
            channels.init_channel_enables(props)

def register():
    """注册插件"""
    # 注册属性
    properties.register()
    
    # 注册操作符
    operators.register()
    
    # 注册UI
    ui.register()
    
    # 添加加载后处理器
    bpy.app.handlers.load_post.append(load_post_handler)
    
    print("PBR Baker 插件已加载")

def unregister():
    """注销插件"""
    # 移除加载后处理器
    if load_post_handler in bpy.app.handlers.load_post:
        bpy.app.handlers.load_post.remove(load_post_handler)
    
    # 注销UI
    ui.unregister()
    
    # 注销操作符
    operators.unregister()
    
    # 注销属性
    properties.unregister()
    
    print("PBR Baker 插件已卸载")

if __name__ == "__main__":
    register()
