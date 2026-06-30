"""烘焙验证系统

在烘焙前对场景、对象、材质、UV 和设置进行完整性检查，
区分阻塞性错误 (errors) 和非阻塞性警告 (warnings)，并提供自动修复能力。
"""
import os
import bpy
from enum import Enum


class ValidationError(Enum):
    """验证错误/警告定义

    每个条目包含:
        code: 错误代码（E 开头为错误，W 开头为警告）
        message: 错误描述
        solution: 修复建议
    """
    MISSING_UV = (
        "E001",
        "对象缺少UV贴图",
        "请为对象展开UV或使用自动UV投影"
    )
    OVERLAPPING_UV = (
        "W001",
        "UV存在重叠，可能导致烘焙瑕疵",
        "建议使用'Pack Islands'整理UV"
    )
    NO_MATERIAL = (
        "E002",
        "对象未分配材质",
        "请为对象分配至少一个材质"
    )
    INVALID_NODE_SETUP = (
        "E003",
        "材质节点不支持烘焙",
        "请确保使用Principled BSDF作为主着色器"
    )
    INSUFFICIENT_SAMPLES = (
        "W002",
        "采样数过低，可能出现噪点",
        "建议至少使用64个采样"
    )
    OUTPUT_PATH_INVALID = (
        "E004",
        "输出路径无效",
        "请检查输出路径是否存在且可写"
    )
    NO_ACTIVE_OBJECT = (
        "E005",
        "没有选中的对象",
        "请先选择要烘焙的对象"
    )
    IMAGE_SIZE_TOO_LARGE = (
        "W003",
        "分辨率过高可能导致内存不足",
        "建议降低分辨率或分批烘焙"
    )
    NO_ENABLED_CHANNELS = (
        "E006",
        "没有启用任何烘焙通道",
        "请至少选择一个烘焙通道"
    )

    def __init__(self, code, message, solution):
        self.code = code
        self.message = message
        self.solution = solution

    @property
    def is_error(self):
        """是否为阻塞性错误"""
        return self.code.startswith('E')

    @property
    def is_warning(self):
        """是否为非阻塞性警告"""
        return self.code.startswith('W')


class ValidationResult:
    """验证结果容器，收集错误和警告"""

    def __init__(self):
        self.errors = []    # 阻塞性错误列表: [(ValidationError, context_str), ...]
        self.warnings = []  # 非阻塞性警告列表: [(ValidationError, context_str), ...]

    @property
    def is_valid(self):
        """没有阻塞性错误时返回 True"""
        return len(self.errors) == 0

    def add_error(self, validation_error, context=""):
        """添加阻塞性错误

        Args:
            validation_error: ValidationError 枚举值
            context: 附加上下文信息（如对象名称）
        """
        self.errors.append((validation_error, context))

    def add_warning(self, validation_error, context=""):
        """添加非阻塞性警告

        Args:
            validation_error: ValidationError 枚举值
            context: 附加上下文信息（如对象名称）
        """
        self.warnings.append((validation_error, context))

    def get_all_messages(self):
        """获取所有消息的格式化列表

        Returns:
            list[tuple]: [(code, message, solution, context, is_error), ...]
        """
        messages = []
        for err, ctx in self.errors:
            messages.append((err.code, err.message, err.solution, ctx, True))
        for warn, ctx in self.warnings:
            messages.append((warn.code, warn.message, warn.solution, ctx, False))
        return messages


class BakeValidator:
    """烘焙前验证器

    依次检查对象选择、材质分配、UV 贴图、通道启用、输出路径和采样数。
    """

    def validate(self, context, settings):
        """运行所有验证检查

        Args:
            context: Blender 上下文
            settings: BakeSettings 实例

        Returns:
            ValidationResult: 包含所有错误和警告的验证结果
        """
        result = ValidationResult()
        self._validate_objects(context, result)
        self._validate_materials(context, result)
        self._validate_uv(context, result)
        self._validate_channels(settings, result)
        self._validate_output_path(settings, result)
        self._validate_samples(settings, result)
        self._validate_resolution(settings, result)
        return result

    def _validate_objects(self, context, result):
        """验证是否有选中的网格对象"""
        selected = [obj for obj in context.selected_objects if obj.type == 'MESH']
        if not selected:
            result.add_error(ValidationError.NO_ACTIVE_OBJECT)

    def _validate_materials(self, context, result):
        """验证所有选中对象是否分配了材质"""
        for obj in context.selected_objects:
            if obj.type != 'MESH':
                continue
            has_material = any(
                slot.material is not None
                for slot in obj.material_slots
            )
            if not has_material:
                result.add_error(ValidationError.NO_MATERIAL, obj.name)

    def _validate_uv(self, context, result):
        """验证所有选中对象是否有 UV 贴图"""
        for obj in context.selected_objects:
            if obj.type != 'MESH':
                continue
            if not obj.data.uv_layers:
                result.add_error(ValidationError.MISSING_UV, obj.name)
            elif len(obj.data.uv_layers) > 0:
                # 检查 UV 重叠（简化检测：UV 岛数量与面数量比例异常）
                mesh = obj.data
                uv_layer = mesh.uv_layers.active
                if uv_layer and len(mesh.polygons) > 0:
                    # 统计 UV 坐标为零的面积比例作为粗略检测
                    zero_area_faces = 0
                    for poly in mesh.polygons:
                        total_area = 0.0
                        loop_indices = poly.loop_indices
                        if len(loop_indices) >= 3:
                            for li in loop_indices:
                                uv = uv_layer.data[li].uv
                                total_area += uv.x * uv.y
                            if abs(total_area) < 1e-10:
                                zero_area_faces += 1
                    if zero_area_faces > len(mesh.polygons) * 0.5:
                        result.add_warning(ValidationError.OVERLAPPING_UV, obj.name)

    def _validate_channels(self, settings, result):
        """验证是否启用了至少一个烘焙通道"""
        if not settings.enabled_channels:
            result.add_error(ValidationError.NO_ENABLED_CHANNELS)

    def _validate_output_path(self, settings, result):
        """验证输出路径是否有效"""
        path = settings.output_path
        if not path:
            result.add_error(ValidationError.OUTPUT_PATH_INVALID)
        else:
            abs_path = bpy.path.abspath(path)
            if not os.path.isdir(abs_path):
                # 路径不存在，但如果父目录存在则只发出警告
                parent = os.path.dirname(abs_path)
                if parent and os.path.isdir(parent):
                    # 路径不存在但父目录存在，烘焙时可以自动创建
                    pass
                else:
                    result.add_error(ValidationError.OUTPUT_PATH_INVALID)

    def _validate_samples(self, settings, result):
        """验证采样数是否足够"""
        if settings.samples < 64:
            result.add_warning(ValidationError.INSUFFICIENT_SAMPLES)

    def _validate_resolution(self, settings, result):
        """验证分辨率是否过高"""
        if settings.resolution > 8192:
            result.add_warning(ValidationError.IMAGE_SIZE_TOO_LARGE)

    @staticmethod
    def auto_fix(context, error_type, obj=None):
        """尝试自动修复指定类型的错误

        Args:
            context: Blender 上下文
            error_type: ValidationError 枚举值
            obj: 目标对象（可选）

        Returns:
            bool: 修复成功返回 True，否则返回 False
        """
        if error_type == ValidationError.MISSING_UV:
            if obj and obj.type == 'MESH':
                context.view_layer.objects.active = obj
                obj.select_set(True)
                bpy.ops.mesh.select_all(action='SELECT')
                bpy.ops.uv.smart_project(
                    angle_limit=66.0,
                    island_margin=0.02,
                )
                return True

        elif error_type == ValidationError.NO_MATERIAL:
            if obj and obj.type == 'MESH':
                # 创建一个默认的 Principled BSDF 材质
                mat = bpy.data.materials.new(name=f"{obj.name}_Material")
                mat.use_nodes = True
                # 默认节点树已包含 Principled BSDF 和 Material Output
                obj.data.materials.append(mat)
                return True

        elif error_type == ValidationError.INVALID_NODE_SETUP:
            if obj and obj.type == 'MESH':
                for slot in obj.material_slots:
                    if slot.material and slot.material.node_tree:
                        # 检查是否已有 Principled BSDF
                        has_principled = any(
                            n.type == 'BSDF_PRINCIPLED'
                            for n in slot.material.node_tree.nodes
                        )
                        if not has_principled:
                            nodes = slot.material.node_tree.nodes
                            principled = nodes.new('ShaderNodeBsdfPrincipled')
                            # 连接到输出
                            for node in nodes:
                                if node.type == 'OUTPUT_MATERIAL':
                                    slot.material.node_tree.links.new(
                                        principled.outputs['BSDF'],
                                        node.inputs['Surface']
                                    )
                                    break
                return True

        elif error_type == ValidationError.OUTPUT_PATH_INVALID:
            # 尝试创建输出目录
            settings = getattr(context.scene, 'pbr_baker_settings', None)
            if settings and hasattr(settings, 'output_path'):
                path = bpy.path.abspath(settings.output_path)
                if path:
                    os.makedirs(path, exist_ok=True)
                    return os.path.isdir(path)

        return False
