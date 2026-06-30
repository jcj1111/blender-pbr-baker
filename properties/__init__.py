"""属性定义模块"""
from .scene import PBRBakerSceneProperties, register as register_scene, unregister as unregister_scene
from .material import PBRBakerMaterialProperties, register as register_material, unregister as unregister_material
from .object import PBRBakerObjectProperties, register as register_object, unregister as unregister_object

def register():
    register_scene()
    register_material()
    register_object()

def unregister():
    unregister_object()
    unregister_material()
    unregister_scene()
