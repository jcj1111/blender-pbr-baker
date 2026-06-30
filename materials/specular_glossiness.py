"""镜面反射-光泽度工作流烘焙器"""
import bpy
from .base import MaterialBakerBase, register_baker
from ..core.channels import MaterialType, BakeChannel


@register_baker
class SpecularGlossinessBaker(MaterialBakerBase):
    material_type = MaterialType.SPECULAR_GLOSSINESS
    display_name = "镜面反射-光泽度"
    description = "Specular-Glossiness PBR工作流，适用于Unity Standard等旧版引擎"

    default_channels = [
        BakeChannel.DIFFUSE,
        BakeChannel.SPECULAR,
        BakeChannel.GLOSSINESS,
        BakeChannel.NORMAL,
        BakeChannel.AO,
        BakeChannel.HEIGHT,
        BakeChannel.EMISSION,
    ]

    recommended_samples = 128
    recommended_resolution = 2048

    def get_optional_channels(self):
        return [BakeChannel.ALPHA]

    def create_baked_material(self, context, obj, baked_images):
        """Specular-Glossiness需要特殊处理：将Glossiness转换为Roughness"""
        # First create standard material
        mat = super().create_baked_material(context, obj, baked_images)

        # Convert glossiness to roughness if needed
        for channel, image in baked_images:
            if channel == BakeChannel.GLOSSINESS:
                # Invert the glossiness to get roughness
                # This is handled in the node setup
                if mat.node_tree:
                    for node in mat.node_tree.nodes:
                        if node.type == 'TEX_IMAGE' and node.image == image:
                            # Add invert node
                            invert = mat.node_tree.nodes.new('ShaderNodeInvert')
                            invert.location = (node.location.x + 200, node.location.y)
                            # Reconnect through invert
                            # ... (handle reconnection)
                            break

        return mat
