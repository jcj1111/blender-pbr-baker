"""PBR烘焙插件渲染引擎模块"""

from .cycles import CyclesBakeEngine
from .eevee import EeveeBakeEngine

__all__ = [
    'CyclesBakeEngine',
    'EeveeBakeEngine',
]


def get_engine(name):
    """根据名称获取烘焙引擎实例

    Args:
        name: 引擎名称 ('CYCLES' 或 'EEVEE')

    Returns:
        BakeEngineBase 子类实例，未找到时返回 CyclesBakeEngine
    """
    engines = {
        'CYCLES': CyclesBakeEngine,
        'EEVEE': EeveeBakeEngine,
    }
    engine_cls = engines.get(name.upper(), CyclesBakeEngine)
    return engine_cls()
