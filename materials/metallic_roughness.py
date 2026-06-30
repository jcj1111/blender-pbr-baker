"""金属度-粗糙度工作流烘焙器"""
import bpy
from .base import MaterialBakerBase, register_baker
from ..core.channels import MaterialType, BakeChannel


@register_baker
class MetallicRoughnessBaker(MaterialBakerBase):
    material_type = MaterialType.METALLIC_ROUGHNESS
    display_name = "金属度-粗糙度"
    description = "标准Metallic-Roughness PBR工作流，适用于Unity URP/HDRP、Unreal Engine、Godot等现代游戏引擎"

    default_channels = [
        BakeChannel.BASE_COLOR,
        BakeChannel.METALLIC,
        BakeChannel.ROUGHNESS,
        BakeChannel.NORMAL,
        BakeChannel.AO,
        BakeChannel.HEIGHT,
        BakeChannel.EMISSION,
    ]

    recommended_samples = 128
    recommended_resolution = 2048

    def get_optional_channels(self):
        return [BakeChannel.ALPHA, BakeChannel.IOR]

    def validate_material(self, material):
        errors = super().validate_material(material)
        if material and material.use_nodes:
            has_principled = any(
                n.type == 'BSDF_PRINCIPLED'
                for n in material.node_tree.nodes
            )
            if not has_principled:
                errors.append("建议使用Principled BSDF作为主着色器")
        return errors
