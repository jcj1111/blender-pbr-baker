"""置换/视差材质烘焙器"""
import bpy
from .base import MaterialBakerBase, register_baker
from ..core.channels import MaterialType, BakeChannel


@register_baker
class DisplacementBaker(MaterialBakerBase):
    material_type = MaterialType.DISPLACEMENT
    display_name = "置换/视差"
    description = "支持Displacement和Parallax Occlusion Mapping贴图烘焙，适用于砖墙、地形、浮雕等"

    default_channels = [
        BakeChannel.BASE_COLOR,
        BakeChannel.ROUGHNESS,
        BakeChannel.NORMAL,
        BakeChannel.HEIGHT,
    ]

    recommended_samples = 128
    recommended_resolution = 4096  # Higher res for displacement detail

    def get_optional_channels(self):
        return [BakeChannel.METALLIC, BakeChannel.AO, BakeChannel.EMISSION]

    def get_auto_params(self, material):
        params = super().get_auto_params(material)
        params['resolution'] = 4096  # Displacement needs high detail
        return params
