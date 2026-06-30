"""透明材质烘焙器"""
import bpy
from .base import MaterialBakerBase, register_baker
from ..core.channels import MaterialType, BakeChannel


@register_baker
class TransparentBaker(MaterialBakerBase):
    material_type = MaterialType.TRANSPARENT
    display_name = "透明材质"
    description = "支持Alpha Blend、Alpha Clip、Alpha Hashed等透明模式，适用于玻璃、液体等材质"

    default_channels = [
        BakeChannel.BASE_COLOR,
        BakeChannel.METALLIC,
        BakeChannel.ROUGHNESS,
        BakeChannel.NORMAL,
        BakeChannel.ALPHA,
        BakeChannel.EMISSION,
    ]

    recommended_samples = 256
    recommended_resolution = 2048

    def get_optional_channels(self):
        return [BakeChannel.IOR, BakeChannel.REFRACTION, BakeChannel.AO]

    def validate_material(self, material):
        errors = super().validate_material(material)
        if material:
            if material.blend_method not in ('BLEND', 'CLIP', 'HASHED'):
                errors.append("材质混合模式应设置为BLEND、CLIP或HASHED")
        return errors

    def preprocess(self, material, settings):
        """预处理透明材质"""
        if material:
            # Ensure proper blend method
            if material.blend_method == 'NONE':
                material.blend_method = 'HASHED'

    def create_baked_material(self, context, obj, baked_images):
        mat = super().create_baked_material(context, obj, baked_images)
        # Set blend method on baked material
        mat.blend_method = 'HASHED'
        mat.shadow_method = 'HASHED'
        return mat
