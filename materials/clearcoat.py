"""清漆材质烘焙器"""
import bpy
from .base import MaterialBakerBase, register_baker
from ..core.channels import MaterialType, BakeChannel


@register_baker
class ClearcoatBaker(MaterialBakerBase):
    material_type = MaterialType.CLEARCOAT
    display_name = "清漆"
    description = "支持Clearcoat层独立烘焙，适用于车漆、涂层木材等材质"

    default_channels = [
        BakeChannel.BASE_COLOR,
        BakeChannel.METALLIC,
        BakeChannel.ROUGHNESS,
        BakeChannel.NORMAL,
        BakeChannel.CLEARCOAT,
        BakeChannel.CLEARCOAT_ROUGHNESS,
    ]

    recommended_samples = 128
    recommended_resolution = 2048

    def get_optional_channels(self):
        return [BakeChannel.AO, BakeChannel.EMISSION, BakeChannel.NORMAL]
