"""渲染引擎抽象层

定义烘焙引擎的统一接口，供 Cycles / EEVEE 等具体引擎实现。
"""
import bpy


class BakeEngineBase:
    """烘焙引擎基类

    所有具体渲染引擎（Cycles、EEVEE 等）必须继承此类并实现全部方法。
    """

    # 引擎标识名，子类必须覆盖
    name = "base"

    def setup_scene(self, context, settings):
        """配置场景烘焙参数

        Args:
            context: Blender 上下文
            settings: 烘焙设置字典
        """
        raise NotImplementedError

    def configure_bake(self, obj, channel, settings):
        """为特定通道配置烘焙参数

        Args:
            obj: 目标对象
            channel: BakeChannel 枚举值
            settings: 烘焙设置字典
        """
        raise NotImplementedError

    def execute_bake(self, obj, image, channel, settings):
        """执行烘焙操作

        Args:
            obj: 目标对象
            image: 目标图像
            channel: BakeChannel 枚举值
            settings: 烘焙设置字典

        Returns:
            set: Blender 操作符返回值，如 {'FINISHED'} 或 {'CANCELLED'}
        """
        raise NotImplementedError

    def cleanup(self, context):
        """烘焙完成后的清理工作

        Args:
            context: Blender 上下文
        """
        raise NotImplementedError

    def get_recommended_settings(self, quality='medium'):
        """获取该引擎的推荐设置

        Args:
            quality: 质量级别 ('draft', 'medium', 'high', 'ultra')

        Returns:
            dict: 推荐设置字典
        """
        raise NotImplementedError
