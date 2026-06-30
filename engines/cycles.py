"""Cycles渲染引擎实现

实现基于 Cycles 渲染器的 PBR 材质烘焙功能。
"""
import bpy
from ..core.engine import BakeEngineBase


class CyclesBakeEngine(BakeEngineBase):
    """Cycles 烘焙引擎"""

    name = "CYCLES"

    def setup_scene(self, context, settings):
        """配置 Cycles 场景参数

        Args:
            context: Blender 上下文
            settings: 烘焙设置字典
        """
        scene = context.scene
        scene.render.engine = 'CYCLES'
        scene.cycles.samples = settings.get('samples', 128)
        scene.cycles.use_denoising = True
        scene.render.bake.use_selected_to_active = False
        scene.render.bake.use_clear = True

        # 设置设备（如果可用则使用 GPU）
        prefs = bpy.context.preferences
        cprefs = prefs.addons['cycles'].preferences
        if cprefs.get_devices():
            scene.cycles.device = 'GPU'

    def configure_bake(self, obj, channel, settings):
        """为特定通道配置 Cycles 烘焙参数

        Args:
            obj: 目标对象
            channel: BakeChannel 枚举值
            settings: 烘焙设置字典
        """
        scene = bpy.context.scene
        scene.render.bake.margin = settings.get('margin', 16)
        scene.render.bake.margin_type = settings.get('margin_type', 'ADJACENT')

    def execute_bake(self, obj, image, channel, settings):
        """执行 Cycles 烘焙操作

        Args:
            obj: 目标对象
            image: 目标图像
            channel: BakeChannel 枚举值
            settings: 烘焙设置字典

        Returns:
            set: Blender 操作符返回值
        """
        return bpy.ops.object.bake(
            type=channel.cycles_bake_type,
            use_clear=True,
            margin=settings.get('margin', 16),
            margin_type=settings.get('margin_type', 'ADJACENT'),
        )

    def cleanup(self, context):
        """Cycles 烘焙后的清理工作"""
        pass

    def get_recommended_settings(self, quality='medium'):
        """获取 Cycles 引擎的推荐设置

        Args:
            quality: 质量级别 ('draft', 'medium', 'high', 'ultra')

        Returns:
            dict: 推荐设置字典
        """
        presets = {
            'draft': {'samples': 64, 'resolution': 1024},
            'medium': {'samples': 128, 'resolution': 2048},
            'high': {'samples': 256, 'resolution': 4096},
            'ultra': {'samples': 512, 'resolution': 8192},
        }
        return presets.get(quality, presets['medium'])
