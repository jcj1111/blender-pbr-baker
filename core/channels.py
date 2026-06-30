"""PBR烘焙通道定义系统"""
from enum import Enum


class GameEngine(Enum):
    """游戏引擎类型"""
    UNITY_URP = "unity_urp"
    UNITY_HDRP = "unity_hdrp"
    UNITY_STANDARD = "unity_standard"
    UNREAL_ENGINE = "unreal_engine"
    GODOT = "godot"
    CUSTOM = "custom"


class MaterialType(Enum):
    """材质类型"""
    METALLIC_ROUGHNESS = "metallic_roughness"
    SPECULAR_GLOSSINESS = "specular_glossiness"
    TRANSPARENT = "transparent"
    SSS = "sss"
    ANISOTROPIC = "anisotropic"
    EMISSION = "emission"
    DISPLACEMENT = "displacement"
    CLEARCOAT = "clearcoat"


class BakeChannel(Enum):
    """烘焙通道定义
    每个通道包含: id, display_name, bake_type, color_space, data_type, value_range, is_standard, cycles_bake_type, is_native
    """
    # Native Blender bake types (use Blender's built-in bake)
    BASE_COLOR = ("base_color", "Base Color", "EMIT", "sRGB", "COLOR", (0.0, 1.0), True, "EMIT", False)
    METALLIC = ("metallic", "Metallic", "EMIT", "Non-Color", "DATA", (0.0, 1.0), True, "EMIT", False)
    ROUGHNESS = ("roughness", "Roughness", "ROUGHNESS", "Non-Color", "DATA", (0.0, 1.0), True, "ROUGHNESS", True)
    NORMAL = ("normal", "Normal", "NORMAL", "Non-Color", "VECTOR", (-1.0, 1.0), True, "NORMAL", True)
    AO = ("ao", "Ambient Occlusion", "AO", "Non-Color", "DATA", (0.0, 1.0), True, "AO", True)
    EMISSION = ("emission", "Emission", "EMIT", "sRGB", "COLOR", (0.0, 65535.0), True, "EMIT", False)
    
    # Non-native (use EMIT bake type with custom material setup)
    HEIGHT = ("height", "Height", "EMIT", "Non-Color", "DATA", (0.0, 1.0), True, "EMIT", False)
    ALPHA = ("alpha", "Alpha", "EMIT", "Non-Color", "DATA", (0.0, 1.0), True, "EMIT", False)
    SPECULAR = ("specular", "Specular", "EMIT", "sRGB", "COLOR", (0.0, 1.0), False, "EMIT", False)
    GLOSSINESS = ("glossiness", "Glossiness", "EMIT", "Non-Color", "DATA", (0.0, 1.0), False, "EMIT", False)
    DIFFUSE = ("diffuse", "Diffuse", "DIFFUSE", "sRGB", "COLOR", (0.0, 1.0), False, "DIFFUSE", True)
    REFRACTION = ("refraction", "Refraction", "EMIT", "Non-Color", "DATA", (0.0, 1.0), False, "EMIT", False)
    CLEARCOAT = ("clearcoat", "Clearcoat", "EMIT", "Non-Color", "DATA", (0.0, 1.0), False, "EMIT", False)
    CLEARCOAT_ROUGHNESS = ("clearcoat_roughness", "Clearcoat Roughness", "EMIT", "Non-Color", "DATA", (0.0, 1.0), False, "EMIT", False)
    ANISOTROPIC = ("anisotropic", "Anisotropic", "EMIT", "Non-Color", "DATA", (0.0, 1.0), False, "EMIT", False)
    ANISOTROPIC_DIRECTION = ("anisotropic_direction", "Anisotropic Direction", "EMIT", "Non-Color", "VECTOR", (-1.0, 1.0), False, "EMIT", False)
    SSS_WEIGHT = ("sss_weight", "SSS Weight", "EMIT", "Non-Color", "DATA", (0.0, 1.0), False, "EMIT", False)
    SSS_RADIUS = ("sss_radius", "SSS Radius", "EMIT", "Non-Color", "VECTOR", (0.0, 100.0), False, "EMIT", False)
    SUBSURFACE = ("subsurface", "Subsurface", "EMIT", "Non-Color", "DATA", (0.0, 1.0), False, "EMIT", False)
    IOR = ("ior", "IOR", "EMIT", "Non-Color", "DATA", (0.0, 10.0), False, "EMIT", False)

    def __init__(self, id, display_name, bake_type, color_space, data_type, value_range, is_standard, cycles_bake_type, is_native):
        self.id = id
        self.display_name = display_name
        self.bake_type = bake_type
        self.color_space = color_space
        self.data_type = data_type
        self.value_range = value_range
        self.is_standard = is_standard
        self.cycles_bake_type = cycles_bake_type
        self.is_native = is_native


# 引擎预设：每个引擎/材质类型组合需要的通道
ENGINE_PRESETS = {
    GameEngine.UNITY_URP: {
        MaterialType.METALLIC_ROUGHNESS: [
            BakeChannel.BASE_COLOR,
            BakeChannel.METALLIC,
            BakeChannel.ROUGHNESS,
            BakeChannel.NORMAL,
            BakeChannel.AO,
            BakeChannel.HEIGHT,
            BakeChannel.EMISSION
        ],
        MaterialType.SPECULAR_GLOSSINESS: [
            BakeChannel.DIFFUSE,
            BakeChannel.SPECULAR,
            BakeChannel.GLOSSINESS,
            BakeChannel.NORMAL,
            BakeChannel.AO,
            BakeChannel.HEIGHT,
            BakeChannel.EMISSION
        ],
    },
    GameEngine.UNITY_HDRP: {
        MaterialType.METALLIC_ROUGHNESS: [
            BakeChannel.BASE_COLOR,
            BakeChannel.METALLIC,
            BakeChannel.ROUGHNESS,
            BakeChannel.NORMAL,
            BakeChannel.AO,
            BakeChannel.HEIGHT,
            BakeChannel.EMISSION,
            BakeChannel.ALPHA
        ],
        MaterialType.SPECULAR_GLOSSINESS: [
            BakeChannel.DIFFUSE,
            BakeChannel.SPECULAR,
            BakeChannel.GLOSSINESS,
            BakeChannel.NORMAL,
            BakeChannel.AO,
            BakeChannel.HEIGHT,
            BakeChannel.EMISSION,
            BakeChannel.ALPHA
        ],
    },
    GameEngine.UNITY_STANDARD: {
        MaterialType.METALLIC_ROUGHNESS: [
            BakeChannel.BASE_COLOR,
            BakeChannel.METALLIC,
            BakeChannel.ROUGHNESS,
            BakeChannel.NORMAL,
            BakeChannel.AO,
            BakeChannel.HEIGHT,
            BakeChannel.EMISSION
        ],
        MaterialType.SPECULAR_GLOSSINESS: [
            BakeChannel.DIFFUSE,
            BakeChannel.SPECULAR,
            BakeChannel.GLOSSINESS,
            BakeChannel.NORMAL,
            BakeChannel.AO,
            BakeChannel.HEIGHT,
            BakeChannel.EMISSION
        ],
    },
    GameEngine.UNREAL_ENGINE: {
        MaterialType.METALLIC_ROUGHNESS: [
            BakeChannel.BASE_COLOR,
            BakeChannel.METALLIC,
            BakeChannel.ROUGHNESS,
            BakeChannel.NORMAL,
            BakeChannel.AO,
            BakeChannel.EMISSION,
            BakeChannel.ALPHA
        ],
        MaterialType.SPECULAR_GLOSSINESS: [
            BakeChannel.DIFFUSE,
            BakeChannel.SPECULAR,
            BakeChannel.GLOSSINESS,
            BakeChannel.NORMAL,
            BakeChannel.AO,
            BakeChannel.EMISSION,
            BakeChannel.ALPHA
        ],
    },
    GameEngine.GODOT: {
        MaterialType.METALLIC_ROUGHNESS: [
            BakeChannel.BASE_COLOR,
            BakeChannel.METALLIC,
            BakeChannel.ROUGHNESS,
            BakeChannel.NORMAL,
            BakeChannel.AO,
            BakeChannel.EMISSION
        ],
        MaterialType.SPECULAR_GLOSSINESS: [
            BakeChannel.DIFFUSE,
            BakeChannel.SPECULAR,
            BakeChannel.GLOSSINESS,
            BakeChannel.NORMAL,
            BakeChannel.AO,
            BakeChannel.EMISSION
        ],
    },
    GameEngine.CUSTOM: {
        MaterialType.METALLIC_ROUGHNESS: [
            BakeChannel.BASE_COLOR,
            BakeChannel.METALLIC,
            BakeChannel.ROUGHNESS,
            BakeChannel.NORMAL,
            BakeChannel.AO
        ],
        MaterialType.SPECULAR_GLOSSINESS: [
            BakeChannel.DIFFUSE,
            BakeChannel.SPECULAR,
            BakeChannel.GLOSSINESS,
            BakeChannel.NORMAL,
            BakeChannel.AO
        ],
    },
}

# 默认质量预设
QUALITY_PRESETS = {
    'draft': {'resolution': 1024, 'samples': 64, 'margin': 4, 'aa_samples': 1},
    'medium': {'resolution': 2048, 'samples': 128, 'margin': 8, 'aa_samples': 4},
    'high': {'resolution': 4096, 'samples': 256, 'margin': 16, 'aa_samples': 8},
    'ultra': {'resolution': 8192, 'samples': 512, 'margin': 32, 'aa_samples': 16},
}


def get_channels_for_preset(engine, material_type):
    """获取指定引擎/材质类型组合的默认通道
    
    Args:
        engine: GameEngine 枚举值
        material_type: MaterialType 枚举值
    
    Returns:
        list: BakeChannel 列表，如果未找到则返回空列表
    """
    if engine not in ENGINE_PRESETS:
        return []
    
    engine_presets = ENGINE_PRESETS[engine]
    if material_type not in engine_presets:
        return []
    
    return engine_presets[material_type]


def get_quality_preset(name):
    """获取质量预设
    
    Args:
        name: 预设名称 ('draft', 'medium', 'high', 'ultra')
    
    Returns:
        dict: 质量预设字典，如果未找到则返回 'medium' 预设
    """
    return QUALITY_PRESETS.get(name, QUALITY_PRESETS['medium'])


def init_channel_enables(props):
    """初始化通道启用状态

    增量更新：保留已有项的 enabled 状态，补充缺失通道。
    这样在插件升级新增 BakeChannel 后，老的 .blend 也能自动看到新通道。

    注意：display_name 是 BakeChannel 枚举的常量属性，初始化时写入一次即可。
    已存在项不要在 draw 上下文中重写 display_name（Blender 禁止在
    IDProperty 上下文中写 IDPropertyGroup 的字段）。
    """
    # 已有 channel_id 集合（用于保留 enabled 状态）
    existing = {ch.channel_id: ch for ch in props.channel_enables}

    # 为每个通道补充缺失项
    for channel in BakeChannel:
        cid = channel.id
        if cid in existing:
            continue  # 已存在：display_name 已在首次 add() 时写入，无需重写
        # 新增通道：添加
        item = props.channel_enables.add()
        item.channel_id = cid
        item.display_name = channel.display_name
        item.enabled = channel.is_standard  # 默认启用标准通道
