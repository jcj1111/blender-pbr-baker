"""PBR烘焙插件核心模块"""

from .channels import (
    GameEngine,
    MaterialType,
    BakeChannel,
    ENGINE_PRESETS,
    QUALITY_PRESETS,
    get_channels_for_preset,
    get_quality_preset
)

from .engine import BakeEngineBase
from .validation import ValidationError, ValidationResult, BakeValidator
from .baker import BakeSettings, ChannelExtractor, BakeEngine

__all__ = [
    'GameEngine',
    'MaterialType',
    'BakeChannel',
    'ENGINE_PRESETS',
    'QUALITY_PRESETS',
    'get_channels_for_preset',
    'get_quality_preset',
    'BakeEngineBase',
    'ValidationError',
    'ValidationResult',
    'BakeValidator',
    'BakeSettings',
    'ChannelExtractor',
    'BakeEngine'
]
