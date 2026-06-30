"""次表面散射材质烘焙器"""
import bpy
from .base import MaterialBakerBase, register_baker
from ..core.channels import MaterialType, BakeChannel


@register_baker
class SSSBaker(MaterialBakerBase):
    material_type = MaterialType.SSS
    display_name = "次表面散射"
    description = "支持SSS权重和半径贴图烘焙，适用于皮肤、蜡烛、玉石等材质"

    default_channels = [
        BakeChannel.BASE_COLOR,
        BakeChannel.ROUGHNESS,
        BakeChannel.NORMAL,
        BakeChannel.SSS_WEIGHT,
        BakeChannel.SSS_RADIUS,
    ]

    recommended_samples = 256
    recommended_resolution = 2048

    def get_optional_channels(self):
        return [BakeChannel.METALLIC, BakeChannel.AO, BakeChannel.EMISSION]

    def _connect_channel(self, tex_node, channel, principled, nodes, links):
        """SSS特定的通道连接"""
        from ..core.channels import BakeChannel

        if channel == BakeChannel.SSS_WEIGHT:
            links.new(tex_node.outputs['Color'], principled.inputs['Subsurface Weight'])
        elif channel == BakeChannel.SSS_RADIUS:
            # SSS Radius uses a separate node
            # Connect through a vector disconnect or use as subsurface scale
            links.new(tex_node.outputs['Color'], principled.inputs['Subsurface Scale'])
        else:
            super()._connect_channel(tex_node, channel, principled, nodes, links)
