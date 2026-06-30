"""材质烘焙器基类"""
import bpy


class MaterialBakerBase:
    """材质烘焙器基类 - 定义材质特定的烘焙逻辑"""

    material_type = None  # MaterialType enum value
    display_name = ""
    description = ""

    # Default channels for this material type
    default_channels = []

    # Recommended settings
    recommended_samples = 128
    recommended_resolution = 2048

    def __init__(self):
        pass

    def get_required_channels(self):
        """返回此材质类型必需的通道列表"""
        return self.default_channels

    def get_optional_channels(self):
        """返回此材质类型可选的通道列表"""
        return []

    def get_all_supported_channels(self):
        """返回此材质类型支持的所有通道"""
        return self.get_required_channels() + self.get_optional_channels()

    def validate_material(self, material):
        """验证材质是否适合此烘焙器"""
        errors = []
        if material is None:
            errors.append("材质为空")
            return errors

        if not material.use_nodes:
            errors.append("材质未启用节点")

        return errors

    def preprocess(self, material, settings):
        """烘焙前的预处理"""
        pass

    def postprocess(self, baked_images, material, settings):
        """烘焙后的后处理"""
        pass

    def get_extraction_setup(self, material, channel):
        """获取通道提取的节点设置
        返回: (input_node_type, input_socket_name, color_space) 或 None使用默认
        """
        return None

    def create_baked_material(self, context, obj, baked_images):
        """使用烘焙结果创建新的PBR材质
        baked_images: list of (channel, image) tuples
        """
        mat_name = f"{obj.name}_Baked_{self.display_name}"
        mat = bpy.data.materials.new(name=mat_name)
        mat.use_nodes = True

        nodes = mat.node_tree.nodes
        links = mat.node_tree.links
        nodes.clear()

        # Create Principled BSDF
        principled = nodes.new('ShaderNodeBsdfPrincipled')
        principled.location = (0, 0)

        # Create Output
        output = nodes.new('ShaderNodeOutputMaterial')
        output.location = (400, 0)
        links.new(principled.outputs['BSDF'], output.inputs['Surface'])

        # Connect textures
        self._connect_baked_textures(nodes, links, principled, baked_images)

        # Assign to object
        if obj.material_slots:
            obj.material_slots[0].material = mat
        else:
            obj.data.materials.append(mat)

        return mat

    def _connect_baked_textures(self, nodes, links, principled, baked_images):
        """将烘焙贴图连接到Principled BSDF"""
        x_offset = -400
        y_offset = 0

        for channel, image in baked_images:
            tex_node = nodes.new('ShaderNodeTexImage')
            tex_node.image = image
            tex_node.location = (x_offset, y_offset)

            # Set color space
            if channel.color_space == 'Non-Color':
                image.colorspace_settings.name = 'Non-Color'
            else:
                image.colorspace_settings.name = 'sRGB'

            # Connect based on channel type
            self._connect_channel(tex_node, channel, principled, nodes, links)

            y_offset -= 300

        return principled

    def _connect_channel(self, tex_node, channel, principled, nodes, links):
        """连接单个通道到Principled BSDF"""
        from ..core.channels import BakeChannel

        connection_map = {
            BakeChannel.BASE_COLOR: ('Color', 'Base Color'),
            BakeChannel.METALLIC: ('Color', 'Metallic'),
            BakeChannel.ROUGHNESS: ('Color', 'Roughness'),
            BakeChannel.EMISSION: ('Color', 'Emission Color'),
            BakeChannel.ALPHA: ('Color', 'Alpha'),
            BakeChannel.CLEARCOAT: ('Color', 'Coat Weight'),
            BakeChannel.CLEARCOAT_ROUGHNESS: ('Color', 'Coat Roughness'),
            BakeChannel.ANISOTROPIC: ('Color', 'Anisotropic'),
            BakeChannel.SSS_WEIGHT: ('Color', 'Subsurface Weight'),
            BakeChannel.IOR: ('Color', 'IOR'),
        }

        if channel in connection_map:
            out_socket, in_socket = connection_map[channel]
            links.new(tex_node.outputs[out_socket], principled.inputs[in_socket])

        elif channel == BakeChannel.NORMAL:
            normal_map = nodes.new('ShaderNodeNormalMap')
            normal_map.location = (tex_node.location.x + 200, tex_node.location.y)
            links.new(tex_node.outputs['Color'], normal_map.inputs['Color'])
            links.new(normal_map.outputs['Normal'], principled.inputs['Normal'])

        elif channel == BakeChannel.AO:
            # AO is typically mixed with base color
            mix_node = nodes.new('ShaderNodeMix')
            mix_node.data_type = 'RGBA'
            mix_node.blend_type = 'MULTIPLY'
            mix_node.location = (tex_node.location.x + 200, tex_node.location.y)
            mix_node.inputs[0].default_value = 1.0
            # Will be connected when base color is also available

    def get_auto_params(self, material):
        """根据材质自动推荐烘焙参数"""
        return {
            'samples': self.recommended_samples,
            'resolution': self.recommended_resolution,
        }


# Registry
_MATERIAL_BAKERS = {}


def register_baker(baker_class):
    """注册材质烘焙器"""
    _MATERIAL_BAKERS[baker_class.material_type] = baker_class
    return baker_class


def get_material_baker(material_type):
    """获取指定材质类型的烘焙器实例"""
    baker_class = _MATERIAL_BAKERS.get(material_type)
    if baker_class:
        return baker_class()
    # Fallback to metallic-roughness
    from .metallic_roughness import MetallicRoughnessBaker
    return MetallicRoughnessBaker()


def get_all_bakers():
    """获取所有注册的烘焙器"""
    return {k: v() for k, v in _MATERIAL_BAKERS.items()}
