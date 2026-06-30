"""材质类型模块 - 定义各种PBR材质类型的烘焙逻辑"""
from .base import MaterialBakerBase, get_material_baker
from .metallic_roughness import MetallicRoughnessBaker
from .specular_glossiness import SpecularGlossinessBaker
from .transparent import TransparentBaker
from .sss import SSSBaker
from .anisotropic import AnisotropicBaker
from .emission import EmissionBaker
from .displacement import DisplacementBaker
from .clearcoat import ClearcoatBaker

__all__ = [
    'MaterialBakerBase', 'get_material_baker',
    'MetallicRoughnessBaker', 'SpecularGlossinessBaker',
    'TransparentBaker', 'SSSBaker', 'AnisotropicBaker',
    'EmissionBaker', 'DisplacementBaker', 'ClearcoatBaker',
]
