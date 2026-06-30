"""各向异性材质烘焙器"""
import bpy
from .base import MaterialBakerBase, register_baker
from ..core.channels import MaterialType, BakeChannel


@register_baker
class AnisotropicBaker(MaterialBakerBase):
    material_type = MaterialType.ANISOTROPIC
    display_name = "各向异性"
    description = "支持各向异性方向和强度贴图，适用于拉丝金属、头发、CD光盘等材质"

    default_channels = [
        BakeChannel.BASE_COLOR,
        BakeChannel.METALLIC,
        BakeChannel.ROUGHNESS,
        BakeChannel.NORMAL,
        BakeChannel.ANISOTROPIC,
        BakeChannel.ANISOTROPIC_DIRECTION,
    ]

    recommended_samples = 256
    recommended_resolution = 2048

    def get_optional_channels(self):
        return [BakeChannel.AO, BakeChannel.EMISSION]
