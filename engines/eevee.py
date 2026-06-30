"""EEVEE渲染引擎实现

实现基于 EEVEE 渲染器的 PBR 材质烘焙功能。
EEVEE 烘焙速度更快，但质量略低于 Cycles。
"""
import bpy
from ..core.engine import BakeEngineBase


class EeveeBakeEngine(BakeEngineBase):
    """EEVEE 烘焙引擎"""

    name = "EEVEE"

    def setup_scene(self, context, settings):
        """配置 EEVEE 场景参数

        Args:
            context: Blender 上下文
            settings: 烘焙设置字典
        """
        scene = context.scene
        scene.render.engine = 'BLENDER_EEVEE_NEXT'  # Blender 5.1 使用 EEVEE Next
        scene.eevee.taa_render_samples = settings.get('samples', 64)
        scene.render.bake.use_selected_to_active = False
        scene.render.bake.use_clear = True

        # EEVEE 的一些优化设置
        scene.eevee.use_ssr = False  # 关闭屏幕空间反射以提高烘焙质量
        scene.eevee.use_ssr_refraction = False

    def configure_bake(self, obj, channel, settings):
        """为特定通道配置 EEVEE 烘焙参数

        Args:
            obj: 目标对象
            channel: BakeChannel 枚举值
            settings: 烘焙设置字典
        """
        scene = bpy.context.scene
        scene.render.bake.margin = settings.get('margin', 16)
        scene.render.bake.margin_type = settings.get('margin_type', 'ADJACENT')

    def execute_bake(self, obj, image, channel, settings):
        """执行 EEVEE 烘焙操作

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
        """EEVEE 烘焙后的清理工作"""
        pass

    def get_recommended_settings(self, quality='medium'):
        """获取 EEVEE 引擎的推荐设置

        Args:
            quality: 质量级别 ('draft', 'medium', 'high', 'ultra')

        Returns:
            dict: 推荐设置字典
        """
        presets = {
            'draft': {'samples': 32, 'resolution': 1024},
            'medium': {'samples': 64, 'resolution': 2048},
            'high': {'samples': 128, 'resolution': 4096},
            'ultra': {'samples': 256, 'resolution': 8192},
        }
        return presets.get(quality, presets['medium'])
