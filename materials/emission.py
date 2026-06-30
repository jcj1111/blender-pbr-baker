"""自发光材质烘焙器"""
import bpy
from .base import MaterialBakerBase, register_baker
from ..core.channels import MaterialType, BakeChannel


@register_baker
class EmissionBaker(MaterialBakerBase):
    material_type = MaterialType.EMISSION
    display_name = "自发光"
    description = "支持HDR颜色烘焙的自发光材质，适用于霓虹灯、屏幕、发光标识等"

    default_channels = [
        BakeChannel.BASE_COLOR,
        BakeChannel.ROUGHNESS,
        BakeChannel.NORMAL,
        BakeChannel.EMISSION,
    ]

    recommended_samples = 128
    recommended_resolution = 2048

    def get_optional_channels(self):
        return [BakeChannel.METALLIC, BakeChannel.AO, BakeChannel.ALPHA]

    def get_auto_params(self, material):
        """自发光材质通常需要更高位深度"""
        params = super().get_auto_params(material)
        params['color_depth'] = 16  # HDR support
        params['output_format'] = 'OPEN_EXR'
        return params
