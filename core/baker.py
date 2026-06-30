"""核心烘焙引擎

实现 PBR 材质烘焙的核心逻辑，包括通道提取、材质创建、烘焙执行和结果处理。
"""
import bpy
import os
from .channels import BakeChannel
from .validation import BakeValidator
from .ucupaint_compat import (
    is_ucupaint_material,
    get_ucupaint_node,
    get_ucupaint_channels,
    UCUPAINT_CHANNEL_MAP,
)


class BakeSettings:
    """烘焙设置数据类"""

    def __init__(self):
        self.engine = 'CYCLES'
        self.resolution = 2048
        self.samples = 128
        self.margin_type = 'ADJACENT_FACES'
        self.margin_size = 16
        self.output_format = 'PNG'
        self.color_depth = 8
        self.output_path = ""
        self.enabled_channels = []
        self.quality_preset = 'medium'
        self.overwrite_existing = True
        self.auto_create_material = True
        self.naming_rule = 'MATERIAL_CHANNEL'
        self.anti_aliasing = 4
        self.selected_to_active = False
        self.use_cage = False
        self.cage_object = None
        self.cage_extrusion = 0.0
        self.cage_max_ray_distance = 0.0
        self.bake_device = 'GPU'
        self.use_denoise = False
        self.use_udim = False


class ChannelExtractor:
    """从 Principled BSDF 中提取特定通道的节点设置"""

    CHANNEL_INPUT_MAP = {
        BakeChannel.BASE_COLOR: "Base Color",
        BakeChannel.METALLIC: "Metallic",
        BakeChannel.ROUGHNESS: "Roughness",
        BakeChannel.NORMAL: "Normal",
        BakeChannel.EMISSION: "Emission Color",
        BakeChannel.ALPHA: "Alpha",
        BakeChannel.SPECULAR: "Specular IOR Level",
        BakeChannel.DIFFUSE: "Base Color",
        BakeChannel.SSS_WEIGHT: "Subsurface Weight",
        BakeChannel.SSS_RADIUS: "Subsurface Radius",
        BakeChannel.SUBSURFACE: "Subsurface Weight",
        BakeChannel.REFRACTION: "Transmission Weight",
        BakeChannel.ANISOTROPIC: "Anisotropic",
        BakeChannel.ANISOTROPIC_DIRECTION: "Anisotropic Rotation",
        BakeChannel.CLEARCOAT: "Coat Weight",
        BakeChannel.CLEARCOAT_ROUGHNESS: "Coat Roughness",
        BakeChannel.IOR: "IOR",
    }

    # 需要派生计算（非直接读取输入）的通道
    # GLOSSINESS = 1.0 - ROUGHNESS（5.x 中没有独立 Glossiness 输入）
    # HEIGHT/AO 由 Blender 原生烘焙处理（bake_type='AO' / 几何信息）

    @staticmethod
    def find_principled_bsdf(material):
        """在材质中查找 Principled BSDF 节点"""
        if material and material.node_tree:
            for node in material.node_tree.nodes:
                if node.type == 'BSDF_PRINCIPLED':
                    return node
        return None

    @staticmethod
    def setup_channel_bake(material, channel):
        """临时修改材质以烘焙特定通道（直接修改源材质，不创建新材质）
        
        返回状态字典用于后续恢复，格式：{
            'original_links': [(from_socket, to_socket), ...],
            'temp_nodes': [node1, node2, ...],
            'bake_output_node': node,
            'original_mute_state': bool,
            'original_output_node': node
        }
        
        对于原生烘焙类型（ROUGHNESS, NORMAL, AO, DIFFUSE），保持原始材质连接，
        让 Blender 原生烘焙直接从 Principled BSDF 读取数据。
        
        对于 EMIT 烘焙类型，创建专用的烘焙输出节点和 Emission 节点，
        并 mute 原始输出节点使新烘焙输出成为唯一活跃输出。
        """
        if not material or not material.node_tree:
            return None

        nodes = material.node_tree.nodes
        links = material.node_tree.links

        output_node = None
        for node in nodes:
            if node.type == 'OUTPUT_MATERIAL':
                output_node = node
                break

        if not output_node:
            return None

        temp_nodes = []
        bake_output_node = None
        original_mute_state = output_node.mute

        if channel.is_native:
            if channel.cycles_bake_type == 'NORMAL':
                return {'original_links': [], 'temp_nodes': [], 'bake_output_node': None, 'original_mute_state': False, 'original_output_node': output_node}

            if channel.cycles_bake_type == 'AO':
                bake_output_node = nodes.new('ShaderNodeOutputMaterial')
                bake_output_node.name = '_bake_output_ao'
                bake_output_node.location = (output_node.location.x + 200, output_node.location.y + 200)
                temp_nodes.append(bake_output_node)
                
                diffuse_node = nodes.new('ShaderNodeBsdfDiffuse')
                diffuse_node.inputs['Color'].default_value = (1, 1, 1, 1)
                temp_nodes.append(diffuse_node)
                
                links.new(diffuse_node.outputs['BSDF'], bake_output_node.inputs['Surface'])
                nodes.active = bake_output_node
                
                output_node.mute = True
                
                return {'original_links': [], 'temp_nodes': temp_nodes, 'bake_output_node': bake_output_node, 'original_mute_state': original_mute_state, 'original_output_node': output_node}

            return {'original_links': [], 'temp_nodes': [], 'bake_output_node': None, 'original_mute_state': False, 'original_output_node': output_node}

        bake_output_node = nodes.new('ShaderNodeOutputMaterial')
        bake_output_node.name = '_bake_output_emit'
        bake_output_node.location = (output_node.location.x + 200, output_node.location.y + 200)
        temp_nodes.append(bake_output_node)

        emit_node = nodes.new('ShaderNodeEmission')
        emit_node.location = (output_node.location.x, output_node.location.y)
        temp_nodes.append(emit_node)
        links.new(emit_node.outputs['Emission'], bake_output_node.inputs['Surface'])
        
        nodes.active = bake_output_node
        
        output_node.mute = True

        principled = ChannelExtractor.find_principled_bsdf(material)
        
        if principled is None:
            print(f"[PBR Baker][{channel.id}] 警告：材质 {material.name} 没有 Principled BSDF 节点")
            emit_node.inputs['Color'].default_value = (0.5, 0.5, 0.5, 1.0)
            return {'original_links': [], 'temp_nodes': temp_nodes, 'bake_output_node': bake_output_node, 'original_mute_state': original_mute_state, 'original_output_node': output_node}

        input_name = ChannelExtractor.CHANNEL_INPUT_MAP.get(channel)
        
        if input_name and input_name in principled.inputs:
            source_input = principled.inputs[input_name]
            
            if source_input.is_linked:
                source_link = source_input.links[0]
                source_socket = source_link.from_socket
                source_node = source_link.from_node
                
                print(f"[PBR Baker][{channel.id}] 找到链接: {source_node.type} -> {source_socket.name}")
                
                if channel.data_type == 'DATA' and source_socket.type == 'VALUE':
                    combine_node = nodes.new('ShaderNodeCombineColor')
                    combine_node.location = (100, 0)
                    temp_nodes.append(combine_node)
                    links.new(source_socket, combine_node.inputs['Red'])
                    links.new(source_socket, combine_node.inputs['Green'])
                    links.new(source_socket, combine_node.inputs['Blue'])
                    links.new(combine_node.outputs['Color'], emit_node.inputs['Color'])
                elif channel.data_type == 'DATA':
                    separate = nodes.new('ShaderNodeSeparateColor')
                    separate.location = (0, 0)
                    combine = nodes.new('ShaderNodeCombineColor')
                    combine.location = (100, 0)
                    temp_nodes.extend([separate, combine])
                    links.new(source_socket, separate.inputs['Color'])
                    links.new(separate.outputs['Red'], combine.inputs['Red'])
                    links.new(separate.outputs['Red'], combine.inputs['Green'])
                    links.new(separate.outputs['Red'], combine.inputs['Blue'])
                    links.new(combine.outputs['Color'], emit_node.inputs['Color'])
                else:
                    if source_socket.type == 'VALUE':
                        combine_node = nodes.new('ShaderNodeCombineColor')
                        combine_node.location = (100, 0)
                        temp_nodes.append(combine_node)
                        links.new(source_socket, combine_node.inputs['Red'])
                        links.new(source_socket, combine_node.inputs['Green'])
                        links.new(source_socket, combine_node.inputs['Blue'])
                        links.new(combine_node.outputs['Color'], emit_node.inputs['Color'])
                    else:
                        links.new(source_socket, emit_node.inputs['Color'])
                        print(f"[PBR Baker][{channel.id}] 直接连接 {source_node.type} 到 Emission")
            else:
                try:
                    val = source_input.default_value
                    if hasattr(val, '__len__') and len(val) >= 3:
                        v_tuple = (val[0], val[1], val[2], 1.0)
                    elif hasattr(val, '__len__'):
                        v = float(val[0])
                        v_tuple = (v, v, v, 1.0)
                    else:
                        v = float(val)
                        v_tuple = (v, v, v, 1.0)
                    emit_node.inputs['Color'].default_value = v_tuple
                    print(f"[PBR Baker][{channel.id}] 使用默认值: {v_tuple}")
                except (TypeError, AttributeError) as e:
                    print(f"[PBR Baker][{channel.id}] 读取默认值失败: {e}")
                    emit_node.inputs['Color'].default_value = (0.5, 0.5, 0.5, 1.0)
        else:
            print(f"[PBR Baker][{channel.id}] 警告：找不到输入映射 '{input_name}'")
            if channel == BakeChannel.GLOSSINESS:
                rough_input = principled.inputs.get("Roughness")
                if rough_input and rough_input.is_linked:
                    source_link = rough_input.links[0]
                    source_socket = source_link.from_socket

                    invert_node = nodes.new('ShaderNodeMath')
                    invert_node.location = (100, 0)
                    invert_node.operation = 'SUBTRACT'
                    invert_node.inputs[0].default_value = 1.0
                    temp_nodes.append(invert_node)

                    combine_node = nodes.new('ShaderNodeCombineColor')
                    combine_node.location = (200, 0)
                    temp_nodes.append(combine_node)

                    if source_socket.type == 'VALUE':
                        links.new(source_socket, invert_node.inputs[1])
                        invert_out = invert_node.outputs['Value']
                        links.new(invert_out, combine_node.inputs['Red'])
                        links.new(invert_out, combine_node.inputs['Green'])
                        links.new(invert_out, combine_node.inputs['Blue'])
                        links.new(combine_node.outputs['Color'], emit_node.inputs['Color'])
                    else:
                        separate = nodes.new('ShaderNodeSeparateColor')
                        separate.location = (0, 0)
                        temp_nodes.append(separate)
                        links.new(source_socket, separate.inputs['Color'])
                        links.new(separate.outputs['Red'], invert_node.inputs[1])
                        invert_out = invert_node.outputs['Value']
                        links.new(invert_out, combine_node.inputs['Red'])
                        links.new(invert_out, combine_node.inputs['Green'])
                        links.new(invert_out, combine_node.inputs['Blue'])
                        links.new(combine_node.outputs['Color'], emit_node.inputs['Color'])
                else:
                    emit_node.inputs['Color'].default_value = (0.5, 0.5, 0.5, 1.0)
            else:
                emit_node.inputs['Color'].default_value = (0.5, 0.5, 0.5, 1.0)

        return {'original_links': [], 'temp_nodes': temp_nodes, 'bake_output_node': bake_output_node, 'original_mute_state': original_mute_state, 'original_output_node': output_node}

    @staticmethod
    def cleanup_channel_bake(material, state):
        """清理材质的临时修改，恢复原始状态"""
        if not material or not material.node_tree or not state:
            return

        nodes = material.node_tree.nodes

        for node in state.get('temp_nodes', []):
            if node and node.name in nodes:
                nodes.remove(node)
        
        original_output_node = state.get('original_output_node')
        if original_output_node and original_output_node.name in nodes:
            original_output_node.mute = state.get('original_mute_state', False)

    @staticmethod
    def create_extraction_material(source_material, channel):
        """创建临时材质（仅作为后备方案，当无法直接修改源材质时使用）"""
        if not source_material or not source_material.node_tree:
            temp_mat = bpy.data.materials.new(name=f"_bake_temp_{channel.id}")
            temp_mat.use_nodes = True
            nodes = temp_mat.node_tree.nodes
            links = temp_mat.node_tree.links
            nodes.clear()
            output_node = nodes.new('ShaderNodeOutputMaterial')
            output_node.location = (400, 0)
            
            if channel.is_native and channel.cycles_bake_type == 'AO':
                diffuse_node = nodes.new('ShaderNodeBsdfDiffuse')
                diffuse_node.inputs['Color'].default_value = (1, 1, 1, 1)
                links.new(diffuse_node.outputs['BSDF'], output_node.inputs['Surface'])
            else:
                emit_node = nodes.new('ShaderNodeEmission')
                emit_node.inputs['Color'].default_value = (0.5, 0.5, 0.5, 1.0)
                links.new(emit_node.outputs['Emission'], output_node.inputs['Surface'])
            return temp_mat

        if channel.is_native:
            return source_material

        return source_material

    @staticmethod
    def _duplicate_input_chain_to_emission(source_material, principled, input_name, nodes, links, emission_node):
        """将 Principled BSDF 指定输入的上游节点链复制到临时材质，并返回连接到 emission 的 socket

        返回：连接到 emission 的 from_socket（或 None，如果输入没链接/找不到）
        """
        if not source_material or not source_material.node_tree or not principled:
            return None
        if input_name not in principled.inputs:
            return None
        source_input = principled.inputs[input_name]
        if not source_input.is_linked:
            return None

        link = source_input.links[0]
        source_node = link.from_node
        source_output = link.from_socket

        node_map = {}
        for src_node in source_material.node_tree.nodes:
            if src_node.type in ('OUTPUT_MATERIAL', 'BSDF_PRINCIPLED'):
                continue
            new_node = nodes.new(type=src_node.bl_idname)
            node_map[src_node] = new_node
            for attr in dir(src_node):
                if not attr.startswith('_') and attr not in (
                    'name', 'label', 'location', 'bl_idname', 'type',
                    'internal_links', 'inputs', 'outputs', 'node_tree'
                ):
                    try:
                        setattr(new_node, attr, getattr(src_node, attr))
                    except (AttributeError, TypeError):
                        pass
            for i, inp in enumerate(src_node.inputs):
                if i < len(new_node.inputs):
                    try:
                        new_node.inputs[i].default_value = inp.default_value
                    except (TypeError, AttributeError):
                        pass
            new_node.location = src_node.location

        for src_link in source_material.node_tree.links:
            if src_link.from_node in node_map and src_link.to_node in node_map:
                fn = node_map[src_link.from_node]
                tn = node_map[src_link.to_node]
                fidx = list(src_link.from_node.outputs).index(src_link.from_socket)
                tidx = list(src_link.to_node.inputs).index(src_link.to_socket)
                if fidx < len(fn.outputs) and tidx < len(tn.inputs):
                    links.new(fn.outputs[fidx], tn.inputs[tidx])

        if source_node in node_map:
            mapped_node = node_map[source_node]
            out_idx = list(source_node.outputs).index(source_output)
            if out_idx < len(mapped_node.outputs):
                links.new(mapped_node.outputs[out_idx], emission_node.inputs['Color'])
                return mapped_node.outputs[out_idx]
        return None


class BakeEngine:
    """核心烘焙引擎"""

    def __init__(self):
        self.settings = BakeSettings()
        self.validator = BakeValidator()
        self._original_materials = {}
        self._temp_extraction_mats = {}
        self._baked_images = []
        self._is_cancelled = False
        self._progress = 0.0
        self._current_channel = ""
        self._current_object = ""
        self._progress_started = False
        self._temp_image_nodes = []
        
        self._bake_objects = []
        self._current_obj_index = 0
        self._current_channel_index = 0
        self._total_steps = 0
        self._current_step = 0
        self._original_active = None
        self._original_selected = []
        self._original_view_transform = None

        self._original_shading_type = None
        self._original_hide_states = {}
        self._viewport_modified = False
        
        self._channel_bake_states = {}
        self._current_image = None

    @property
    def progress(self):
        return self._progress

    @property
    def status_text(self):
        if self._current_object and self._current_channel:
            return f"烘焙 {self._current_object} - {self._current_channel}"
        return "准备中..."

    def cancel(self):
        self._is_cancelled = True

    def validate(self, context):
        return self.validator.validate(context, self.settings)

    def bake(self, context):
        """执行完整的烘焙流程"""
        self._is_cancelled = False
        self._baked_images = []
        self._original_materials = {}
        self._temp_extraction_mats = {}
        self._progress_started = False

        result = self.validate(context)
        if not result.is_valid:
            return {'CANCELLED'}, result

        self._setup_engine(context)

        # 获取烘焙对象
        bake_objects = [obj for obj in context.selected_objects if obj.type == 'MESH']
        
        if not bake_objects:
            raise RuntimeError("没有可烘焙的对象，请在大纲视图中选择网格对象")

        # 保存原始选择状态
        original_active = context.view_layer.objects.active
        original_selected = [obj for obj in context.selected_objects]

        # 计算总步骤
        total_channels = len(self.settings.enabled_channels)
        total_steps = len(bake_objects) * total_channels
        current_step = 0

        try:
            if self.settings.selected_to_active:
                # === 所选物体 -> 活动物体 模式 ===
                active_obj = context.view_layer.objects.active
                if not active_obj or active_obj.type != 'MESH':
                    raise RuntimeError("活动物体不是网格对象")

                # 获取源物体（所选物体中排除活动物体）
                source_objects = [obj for obj in bake_objects if obj != active_obj]
                
                if not source_objects:
                    raise RuntimeError("没有源物体，请选择至少两个物体：源物体和活动物体")

                # 确保活动物体有材质
                if not active_obj.material_slots:
                    temp_mat = bpy.data.materials.new(name="BakeTarget")
                    temp_mat.use_nodes = True
                    active_obj.data.materials.append(temp_mat)

                # 保存活动物体的原始材质
                self._original_materials[active_obj.name] = [
                    slot.material for slot in active_obj.material_slots
                ]

                # 保存所有源物体的原始材质
                for source_obj in source_objects:
                    self._original_materials[source_obj.name] = [
                        slot.material for slot in source_obj.material_slots
                    ]

                for channel_id in self.settings.enabled_channels:
                    if self._is_cancelled:
                        break

                    channel = self._find_channel(channel_id)
                    if channel is None:
                        continue

                    self._current_object = active_obj.name
                    self._current_channel = channel.display_name

                    for source_obj in source_objects:
                        source_mat = source_obj.material_slots[0].material if source_obj.material_slots else None
                        
                        if is_ucupaint_material(source_mat):
                            self._setup_ucupaint_channel_bake(source_mat, channel)
                        else:
                            state = ChannelExtractor.setup_channel_bake(source_mat, channel)
                            if state:
                                self._channel_bake_states[source_obj.name] = state

                    image = self._create_target_image(active_obj, channel)
                    self._set_active_image(context, image, active_obj)
                    
                    bake_kwargs = {
                        'type': channel.cycles_bake_type,
                        'use_clear': True,
                        'target': "IMAGE_TEXTURES",
                        'margin': self.settings.margin_size,
                        'margin_type': self.settings.margin_type,
                        'use_selected_to_active': True,
                        'cage_extrusion': self.settings.cage_extrusion,
                        'max_ray_distance': self.settings.cage_max_ray_distance,
                    }
                    
                    if self.settings.use_cage and self.settings.cage_object:
                        bake_kwargs['use_cage'] = True
                        bake_kwargs['cage_object'] = self.settings.cage_object.name
                        self.settings.cage_object.select_set(True)
                        for source_obj in source_objects:
                            source_obj.select_set(True)
                        context.view_layer.objects.active = active_obj
                    
                    bpy.ops.object.bake(**bake_kwargs)
                    
                    self._save_image(image, active_obj, channel)
                    self._baked_images.append((active_obj.name, channel, image))

                    for source_obj in source_objects:
                        source_mat = self._original_materials.get(source_obj.name, [None])[0]
                        
                        if is_ucupaint_material(source_mat):
                            self._cleanup_ucupaint_channel_bake(source_mat)
                        else:
                            state = self._channel_bake_states.pop(source_obj.name, None)
                            if state:
                                ChannelExtractor.cleanup_channel_bake(source_mat, state)

                    current_step += 1

                # 恢复所有物体的原始材质
                for obj in [active_obj] + source_objects:
                    self._restore_materials(obj)

                # 创建烘焙材质
                if self.settings.auto_create_material and self._baked_images:
                    self._create_baked_material(context, active_obj)
            else:
                # === 逐个对象烘焙模式 ===
                for obj in bake_objects:
                    if self._is_cancelled:
                        break

                    self._current_object = obj.name
                    
                    # 保存原始材质
                    self._original_materials[obj.name] = [
                        slot.material for slot in obj.material_slots
                    ]

                    source_mat = obj.material_slots[0].material if obj.material_slots else None
                    is_ucupaint = is_ucupaint_material(source_mat)

                    for channel_id in self.settings.enabled_channels:
                        if self._is_cancelled:
                            break

                        channel = self._find_channel(channel_id)
                        if channel is None:
                            continue

                        self._current_channel = channel.display_name

                        for o in context.selected_objects:
                            o.select_set(False)
                        obj.select_set(True)
                        context.view_layer.objects.active = obj

                        if is_ucupaint:
                            self._setup_ucupaint_channel_bake(source_mat, channel)
                        else:
                            state = ChannelExtractor.setup_channel_bake(source_mat, channel)
                            if state:
                                self._channel_bake_states[obj.name] = state

                        image = self._create_target_image(obj, channel)
                        self._set_active_image(context, image, obj)
                        
                        self._execute_bake(obj, image, channel)
                        
                        self._save_image(image, obj, channel)
                        self._baked_images.append((obj.name, channel, image))

                        if is_ucupaint:
                            self._cleanup_ucupaint_channel_bake(source_mat)
                        else:
                            state = self._channel_bake_states.pop(obj.name, None)
                            if state:
                                ChannelExtractor.cleanup_channel_bake(source_mat, state)

                        current_step += 1

                    # 恢复原始材质
                    self._restore_materials(obj)

                    # 创建烘焙材质
                    if self.settings.auto_create_material:
                        self._create_baked_material(context, obj)

        finally:
            self._cleanup(context)
            self._clear_progress(context)
            self._restore_view_transform(context)  # 恢复原始view transform

            # 恢复原始选择状态
            for obj in context.selected_objects:
                obj.select_set(False)
            for obj in original_selected:
                obj.select_set(True)
            context.view_layer.objects.active = original_active

        self._progress = 1.0
        return {'FINISHED'} if not self._is_cancelled else {'CANCELLED'}, result

    def init_bake(self, context):
        """初始化迭代烘焙流程"""
        self._is_cancelled = False
        self._baked_images = []
        self._original_materials = {}
        self._temp_extraction_mats = {}
        self._progress_started = False

        result = self.validate(context)
        if not result.is_valid:
            return {'CANCELLED'}

        self._setup_engine(context)

        # 获取烘焙对象
        self._bake_objects = [obj for obj in context.selected_objects if obj.type == 'MESH']
        
        if not self._bake_objects:
            raise RuntimeError("没有可烘焙的对象，请在大纲视图中选择网格对象")

        # 保存原始选择状态
        self._original_active = context.view_layer.objects.active
        self._original_selected = [obj for obj in context.selected_objects]

        # 保存并修改视图状态（切换实体模式、隐藏非烘焙对象）
        self._save_viewport_state(context)
        self._apply_bake_viewport_state(context)

        # 计算总步骤
        total_channels = len(self.settings.enabled_channels)
        self._total_steps = len(self._bake_objects) * total_channels
        self._current_step = 0
        self._current_obj_index = 0
        self._current_channel_index = 0

        return {'RUNNING_MODAL'}

    def prepare_next_step(self, context):
        """准备下一个烘焙步骤，返回 'READY', 'FINISHED', 或 'CANCELLED'"""
        if self._is_cancelled:
            return 'CANCELLED'

        # === 所选物体 -> 活动物体 模式特殊处理 ===
        if self.settings.selected_to_active:
            active_obj = self._original_active
            if not active_obj or active_obj.type != 'MESH':
                return 'FINISHED'
            
            enabled_channels = self.settings.enabled_channels
            
            # 检查是否已完成所有通道
            if self._current_channel_index >= len(enabled_channels):
                # 所有通道已完成，清理并创建烘焙材质
                self._restore_materials(active_obj)
                if self.settings.auto_create_material and self._baked_images:
                    self._create_baked_material(context, active_obj)
                return 'FINISHED'
            
            # 设置当前状态
            self._current_object = active_obj.name
            return 'READY'
        
        # === 逐个对象烘焙模式 ===
        # 检查是否已完成所有烘焙
        if self._current_obj_index >= len(self._bake_objects):
            return 'FINISHED'

        obj = self._bake_objects[self._current_obj_index]
        enabled_channels = self.settings.enabled_channels
        
        if self._current_channel_index >= len(enabled_channels):
            # 当前对象的所有通道已完成，进入下一个对象
            self._restore_materials(obj)
            if self.settings.auto_create_material:
                self._create_baked_material(context, obj)
            
            self._current_obj_index += 1
            self._current_channel_index = 0
            
            if self._current_obj_index >= len(self._bake_objects):
                return 'FINISHED'
            
            obj = self._bake_objects[self._current_obj_index]

        return 'READY'

    def execute_bake_step(self, context):
        """执行当前烘焙步骤，调用 Blender 原生烘焙（使用 INVOKE_DEFAULT 显示原生进度）

        核心流程：
        1. 确定烘焙材质（直接修改源材质，不创建新材质）
        2. 在烘焙材质中创建目标图像纹理节点并设为活动
        3. 调用 Blender 原生烘焙（异步，显示原生进度条）
        4. on_bake_step_complete 中清理临时节点并恢复材质
        """
        channel_id = self.settings.enabled_channels[self._current_channel_index]
        channel = self._find_channel(channel_id)

        if channel is None:
            self._current_channel_index += 1
            return

        if self.settings.selected_to_active:
            active_obj = self._original_active
            if not active_obj or active_obj.type != 'MESH':
                raise RuntimeError("活动物体不是网格对象")

            source_objects = [o for o in self._bake_objects if o != active_obj]

            if not source_objects:
                raise RuntimeError("没有源物体，请选择至少两个物体：源物体和活动物体")

            self._current_object = active_obj.name
            self._current_channel = channel.display_name

            if active_obj.name not in self._original_materials:
                self._original_materials[active_obj.name] = [
                    slot.material for slot in active_obj.material_slots
                ]

            image = self._create_target_image(active_obj, channel)
            self._current_image = image

            for source_obj in source_objects:
                if source_obj.name not in self._original_materials:
                    self._original_materials[source_obj.name] = [
                        slot.material for slot in source_obj.material_slots
                    ]

                src_mat = source_obj.material_slots[0].material if source_obj.material_slots else None
                is_ucupaint = is_ucupaint_material(src_mat)

                if is_ucupaint:
                    self._setup_ucupaint_channel_bake(src_mat, channel)
                else:
                    state = ChannelExtractor.setup_channel_bake(src_mat, channel)
                    if state:
                        self._channel_bake_states[source_obj.name] = state

                self._set_active_image(context, image, source_obj)

            context.view_layer.objects.active = active_obj
            self._set_active_image(context, image, active_obj)

            for obj in self._bake_objects:
                obj.select_set(False)
            for source_obj in source_objects:
                source_obj.select_set(True)

            context.view_layer.update()

            bake_kwargs = {
                'type': channel.cycles_bake_type,
                'use_clear': True,
                'target': 'IMAGE_TEXTURES',
                'margin': self.settings.margin_size,
                'margin_type': self.settings.margin_type,
                'use_selected_to_active': True,
                'cage_extrusion': self.settings.cage_extrusion,
                'max_ray_distance': self.settings.cage_max_ray_distance,
            }
            if self.settings.use_cage and self.settings.cage_object:
                bake_kwargs['use_cage'] = True
                bake_kwargs['cage_object'] = self.settings.cage_object.name
                self.settings.cage_object.select_set(True)
            bpy.ops.object.bake('INVOKE_DEFAULT', **bake_kwargs)
        else:
            obj = self._bake_objects[self._current_obj_index]
            self._current_object = obj.name
            self._current_channel = channel.display_name

            print(f"\n[PBR Baker] === 开始烘焙步骤 ===\n对象: {obj.name}, 通道: {channel.id}, 类型: {channel.cycles_bake_type}, native: {channel.is_native}")

            if obj.name not in self._original_materials:
                self._original_materials[obj.name] = [
                    slot.material for slot in obj.material_slots
                ]

            source_mat = obj.material_slots[0].material if obj.material_slots else None
            print(f"[PBR Baker] 源材质: {source_mat.name if source_mat else 'None'}")
            
            is_ucupaint = is_ucupaint_material(source_mat)
            print(f"[PBR Baker] 是否 Ucupaint: {is_ucupaint}")

            if is_ucupaint:
                self._setup_ucupaint_channel_bake(source_mat, channel)
                print(f"[PBR Baker] 已设置 Ucupaint 通道烘焙")
            else:
                state = ChannelExtractor.setup_channel_bake(source_mat, channel)
                if state:
                    self._channel_bake_states[obj.name] = state
                    print(f"[PBR Baker] 已设置通道烘焙，状态: {state}")
                else:
                    print(f"[PBR Baker] 警告: setup_channel_bake 返回 None")

            image = self._create_target_image(obj, channel)
            self._current_image = image
            print(f"[PBR Baker] 创建目标图像: {image.name}, 分辨率: {image.size[0]}x{image.size[1]}")

            image_node = self._set_active_image(context, image, obj)
            print(f"[PBR Baker] 设置活动图像节点: {image_node.name if image_node else 'None'}")

            for o in context.selected_objects:
                o.select_set(False)
            obj.select_set(True)
            context.view_layer.objects.active = obj
            print(f"[PBR Baker] 选择状态: 活动对象={context.view_layer.objects.active.name}, 选中对象={[o.name for o in context.selected_objects]}")

            context.view_layer.update()
            print(f"[PBR Baker] 依赖图已更新")

            print(f"[PBR Baker] 执行烘焙: type={channel.cycles_bake_type}, target=IMAGE_TEXTURES")
            bpy.ops.object.bake(
                'INVOKE_DEFAULT',
                type=channel.cycles_bake_type,
                use_clear=True,
                target='IMAGE_TEXTURES',
                margin=self.settings.margin_size,
                margin_type=self.settings.margin_type,
                use_selected_to_active=False,
            )
            print(f"[PBR Baker] 烘焙完成")

    def on_bake_step_complete(self):
        """烘焙步骤完成后的处理：保存图像、清理临时节点、恢复材质"""
        channel_id = self.settings.enabled_channels[self._current_channel_index]
        channel = self._find_channel(channel_id)

        if self.settings.selected_to_active:
            target_obj = self._original_active
            if not target_obj or target_obj.type != 'MESH':
                self._current_channel_index += 1
                return

            source_objects = [o for o in self._bake_objects if o != target_obj]

            if self._current_image and channel:
                self._save_image(self._current_image, target_obj, channel)
                self._baked_images.append((target_obj.name, channel, self._current_image))
            self._current_image = None

            self._cleanup_temp_image_nodes()

            for source_obj in source_objects:
                source_mat = self._original_materials.get(source_obj.name, [None])[0]

                if source_mat and is_ucupaint_material(source_mat):
                    self._cleanup_ucupaint_channel_bake(source_mat)
                else:
                    state = self._channel_bake_states.pop(source_obj.name, None)
                    if state:
                        ChannelExtractor.cleanup_channel_bake(source_mat, state)
        else:
            obj = self._bake_objects[self._current_obj_index]

            if self._current_image and channel:
                self._save_image(self._current_image, obj, channel)
                self._baked_images.append((obj.name, channel, self._current_image))
            self._current_image = None

            self._cleanup_temp_image_nodes()

            source_mat = self._original_materials.get(obj.name, [None])[0]

            if source_mat and is_ucupaint_material(source_mat):
                self._cleanup_ucupaint_channel_bake(source_mat)
            else:
                state = self._channel_bake_states.pop(obj.name, None)
                if state:
                    ChannelExtractor.cleanup_channel_bake(source_mat, state)

        self._current_channel_index += 1

    def finish_bake(self, context):
        """完成所有烘焙，清理资源"""
        # 恢复所有对象的原始材质
        for obj in self._bake_objects:
            self._restore_materials(obj)

        # 清理临时材质
        for mat in self._temp_extraction_mats.values():
            if mat and mat.name in bpy.data.materials:
                bpy.data.materials.remove(mat)
        self._temp_extraction_mats.clear()

        # 清理原材质中临时创建的图像纹理节点（避免纹理堆砌在原材质中）
        for material, image_node in self._temp_image_nodes:
            if material and material.node_tree and image_node and image_node.name in material.node_tree.nodes:
                material.node_tree.nodes.remove(image_node)
        self._temp_image_nodes.clear()

        # 恢复 view transform（避免灯光效果改变）
        self._restore_view_transform(context)

        # 恢复视图状态（着色模式、对象可见性）
        self._restore_viewport_state(context)

        # 恢复原始选择状态
        # 先取消所有烘焙对象的选择
        for obj in self._bake_objects:
            obj.select_set(False)
        # 恢复原始选中的对象
        for obj in self._original_selected:
            if obj and obj.name in context.scene.objects:
                obj.select_set(True)
        if self._original_active and self._original_active.name in context.scene.objects:
            context.view_layer.objects.active = self._original_active

    def bake_step(self, context):
        """执行一步迭代烘焙"""
        if self._is_cancelled:
            return {'CANCELLED'}, None

        # 检查是否已完成所有烘焙
        if self._current_obj_index >= len(self._bake_objects):
            self._finish_bake(context)
            return {'FINISHED'}, None

        obj = self._bake_objects[self._current_obj_index]
        enabled_channels = self.settings.enabled_channels
        
        if self._current_channel_index >= len(enabled_channels):
            # 当前对象的所有通道已完成，进入下一个对象
            self._restore_materials(obj)
            if self.settings.auto_create_material:
                self._create_baked_material(context, obj)
            
            self._current_obj_index += 1
            self._current_channel_index = 0
            
            if self._current_obj_index >= len(self._bake_objects):
                self._finish_bake(context)
                return {'FINISHED'}, None
            
            obj = self._bake_objects[self._current_obj_index]

        channel_id = enabled_channels[self._current_channel_index]
        channel = self._find_channel(channel_id)
        
        if channel is None:
            self._current_channel_index += 1
            return {'RUNNING_MODAL'}, None

        self._current_object = obj.name
        self._current_channel = channel.display_name

        # 保存原始材质（首次处理该对象时）
        if obj.name not in self._original_materials:
            self._original_materials[obj.name] = [
                slot.material for slot in obj.material_slots
            ]

        source_mat = obj.material_slots[0].material if obj.material_slots else None
        is_ucupaint = is_ucupaint_material(source_mat)

        if self.settings.selected_to_active:
            active_obj = context.view_layer.objects.active
            if not active_obj or active_obj.type != 'MESH':
                raise RuntimeError("活动物体不是网格对象")

            source_objects = [o for o in self._bake_objects if o != active_obj]
            
            if not source_objects:
                raise RuntimeError("没有源物体，请选择至少两个物体：源物体和活动物体")

            image = self._create_target_image(active_obj, channel)

            for source_obj in source_objects:
                source_mat = source_obj.material_slots[0].material if source_obj.material_slots else None
                
                if is_ucupaint_material(source_mat):
                    self._setup_ucupaint_channel_bake(source_mat, channel)
                else:
                    state = ChannelExtractor.setup_channel_bake(source_mat, channel)
                    if state:
                        self._channel_bake_states[source_obj.name] = state

                self._set_active_image(context, image, source_obj)

            self._set_active_image(context, image, active_obj)
            
            bake_kwargs = {
                'type': channel.cycles_bake_type,
                'use_clear': True,
                'target': "IMAGE_TEXTURES",
                'margin': self.settings.margin_size,
                'margin_type': self.settings.margin_type,
                'use_selected_to_active': True,
                'cage_extrusion': self.settings.cage_extrusion,
                'max_ray_distance': self.settings.cage_max_ray_distance,
            }
            
            if self.settings.use_cage and self.settings.cage_object:
                bake_kwargs['use_cage'] = True
                bake_kwargs['cage_object'] = self.settings.cage_object.name
                self.settings.cage_object.select_set(True)
                for source_obj in source_objects:
                    source_obj.select_set(True)
                context.view_layer.objects.active = active_obj
            
            bpy.ops.object.bake(**bake_kwargs)
            
            self._save_image(image, active_obj, channel)
            self._baked_images.append((active_obj.name, channel, image))

            for source_obj in source_objects:
                source_mat = self._original_materials.get(source_obj.name, [None])[0]
                
                if is_ucupaint_material(source_mat):
                    self._cleanup_ucupaint_channel_bake(source_mat)
                else:
                    state = self._channel_bake_states.pop(source_obj.name, None)
                    if state:
                        ChannelExtractor.cleanup_channel_bake(source_mat, state)
        else:
            for o in context.selected_objects:
                o.select_set(False)
            obj.select_set(True)
            context.view_layer.objects.active = obj

            if is_ucupaint:
                self._setup_ucupaint_channel_bake(source_mat, channel)
            else:
                state = ChannelExtractor.setup_channel_bake(source_mat, channel)
                if state:
                    self._channel_bake_states[obj.name] = state

            image = self._create_target_image(obj, channel)
            self._set_active_image(context, image, obj)
            
            context.view_layer.update()
            bpy.context.evaluated_depsgraph_get().update()
            print(f"[PBR Baker] 对象 {obj.name} 材质节点已设置，依赖图已更新")
            
            self._execute_bake(obj, image, channel)
            
            pixel_sum = sum(image.pixels)
            pixel_count = len(image.pixels)
            avg_pixel = pixel_sum / pixel_count if pixel_count > 0 else 0
            print(f"[PBR Baker] 烘焙完成，图像 {image.name} 平均像素值: {avg_pixel:.6f}")
            if avg_pixel < 0.01:
                print(f"[PBR Baker] 警告：图像 {image.name} 几乎为空，可能烘焙失败")
            
            self._save_image(image, obj, channel)
            self._baked_images.append((obj.name, channel, image))

            if is_ucupaint:
                self._cleanup_ucupaint_channel_bake(source_mat)
            else:
                state = self._channel_bake_states.pop(obj.name, None)
                if state:
                    ChannelExtractor.cleanup_channel_bake(source_mat, state)

        # 更新进度
        self._current_step += 1
        self._current_channel_index += 1
        return {'RUNNING_MODAL'}, None

    def _finish_bake(self, context):
        """完成烘焙并清理"""
        # 恢复所有物体的原始材质
        for obj in self._bake_objects:
            self._restore_materials(obj)

        # 创建烘焙材质（selected_to_active模式下只创建活动物体）
        if self.settings.selected_to_active:
            active_obj = context.view_layer.objects.active
            if active_obj and self.settings.auto_create_material and self._baked_images:
                self._create_baked_material(context, active_obj)

        # 清理原材质中临时创建的图像纹理节点（避免纹理堆砌在原材质中）
        for material, image_node in self._temp_image_nodes:
            if material and material.node_tree and image_node and image_node.name in material.node_tree.nodes:
                material.node_tree.nodes.remove(image_node)
        self._temp_image_nodes.clear()

        # 清理和恢复
        self._cleanup(context)
        self._clear_progress(context)
        self._restore_view_transform(context)
        self._restore_viewport_state(context)

        # 恢复原始选择状态
        for obj in context.selected_objects:
            obj.select_set(False)
        for obj in self._original_selected:
            obj.select_set(True)
        context.view_layer.objects.active = self._original_active

        self._progress = 1.0

    def _find_channel(self, channel_id):
        """通过 id 查找 BakeChannel 枚举"""
        for ch in BakeChannel:
            if ch.id == channel_id:
                return ch
        return None

    def _setup_ucupaint_channel_bake(self, material, channel):
        """临时修改 Ucupaint 材质以烘焙特定通道
        
        创建专用的烘焙输出节点，不修改原始 Material Output 节点的连接。
        
        对于原生烘焙类型（ROUGHNESS, NORMAL, AO, DIFFUSE），保持原始材质连接，
        让 Blender 原生烘焙直接从 Principled BSDF 读取数据。
        
        对于 EMIT 烘焙类型，创建专用烘焙输出节点和 Emission 节点，连接到 Ucupaint 通道输出。
        
        状态按材质名称保存，支持多个材质同时处理（selected_to_active 多源物体）。
        """
        if not material or not material.node_tree:
            return
        
        # 初始化字典（如果不存在）
        if not hasattr(self, '_ucupaint_states'):
            self._ucupaint_states = {}
        
        mat_key = material.name
        
        yp_node = get_ucupaint_node(material)
        if not yp_node:
            return
        
        # 查找 Material Output 节点
        output_node = None
        for node in material.node_tree.nodes:
            if node.type == 'OUTPUT_MATERIAL':
                output_node = node
                break
        
        if not output_node:
            return
        
        temp_nodes = []
        original_mute_state = output_node.mute
        
        # === 原生烘焙类型处理 ===
        # 原生类型让 Blender 直接从 Principled BSDF 读取，无需修改输出
        if channel.is_native:
            if channel.cycles_bake_type == 'NORMAL':
                # 法线烘焙：保持原始连接
                temp_nodes = []
            
            elif channel.cycles_bake_type == 'AO':
                # AO 烘焙：创建专用烘焙输出节点 + 白色漫反射
                bake_output_node = material.node_tree.nodes.new('ShaderNodeOutputMaterial')
                bake_output_node.name = '_bake_output_ao'
                bake_output_node.location = (output_node.location.x + 200, output_node.location.y + 200)
                temp_nodes.append(bake_output_node)
                
                diffuse_node = material.node_tree.nodes.new('ShaderNodeBsdfDiffuse')
                diffuse_node.inputs['Color'].default_value = (1, 1, 1, 1)
                temp_nodes.append(diffuse_node)
                
                material.node_tree.links.new(diffuse_node.outputs['BSDF'], bake_output_node.inputs['Surface'])
                material.node_tree.nodes.active = bake_output_node
                
                output_node.mute = True
            
            else:
                # 其他原生类型（ROUGHNESS, DIFFUSE）：保持原始连接
                temp_nodes = []
        
        else:
            # === EMIT 烘焙类型处理 ===
            # 创建专用烘焙输出节点
            bake_output_node = material.node_tree.nodes.new('ShaderNodeOutputMaterial')
            bake_output_node.name = '_bake_output_emit'
            bake_output_node.location = (output_node.location.x + 200, output_node.location.y + 200)
            temp_nodes.append(bake_output_node)
            
            # 创建临时 Emission 节点
            emit_node = material.node_tree.nodes.new('ShaderNodeEmission')
            temp_nodes.append(emit_node)
            
            # 连接 Emission 到专用烘焙输出
            material.node_tree.links.new(emit_node.outputs['Emission'], bake_output_node.inputs['Surface'])
            material.node_tree.nodes.active = bake_output_node
            
            output_node.mute = True
            
            # 查找 Ucupaint 组节点对应的输出
            target_output_names = UCUPAINT_CHANNEL_MAP.get(channel.id, [])
            
            source_socket = None
            if target_output_names:
                # 尝试所有可能的名称
                for target_name in target_output_names:
                    # 精确匹配
                    if target_name in yp_node.outputs:
                        source_socket = yp_node.outputs[target_name]
                        break
                    
                    # 模糊匹配（大小写不敏感）
                    target_lower = target_name.lower()
                    for out in yp_node.outputs:
                        if target_lower in out.name.lower():
                            source_socket = out
                            break
                    
                    if source_socket:
                        break
            
            # 如果没找到对应通道，尝试通过 Ucupaint 的通道列表查找
            if not source_socket:
                # 获取 Ucupaint 的通道信息
                yp_channels = get_ucupaint_channels(material)
                for yp_ch in yp_channels:
                    yp_ch_name = yp_ch.get('name', '')
                    # 检查通道类型是否匹配
                    if channel.id == 'base_color' and yp_ch.get('type') == 'RGB':
                        if yp_ch_name in yp_node.outputs:
                            source_socket = yp_node.outputs[yp_ch_name]
                            break
                    elif channel.id == 'metallic' and 'metal' in yp_ch_name.lower():
                        if yp_ch_name in yp_node.outputs:
                            source_socket = yp_node.outputs[yp_ch_name]
                            break
                    elif channel.id == 'roughness' and 'rough' in yp_ch_name.lower():
                        if yp_ch_name in yp_node.outputs:
                            source_socket = yp_node.outputs[yp_ch_name]
                            break
            
            # 连接源到 Emission
            if source_socket:
                # Blender 节点内部数据已经是线性空间，直接连接
                # 对于 DATA 类型通道（如 Metallic, Roughness），确保输出是纯灰度 RGB (R=G=B)
                if channel.data_type == 'DATA' and source_socket.type == 'VALUE':
                    # VALUE 输出连接到 RGB 需要通过 Combine Color 确保是纯灰度
                    combine_node = material.node_tree.nodes.new('ShaderNodeCombineColor')
                    combine_node.location = (200, 0)
                    temp_nodes.append(combine_node)
                    # 将 VALUE 连接到 Combine Color 的所有 RGB 输入
                    material.node_tree.links.new(source_socket, combine_node.inputs['Red'])
                    material.node_tree.links.new(source_socket, combine_node.inputs['Green'])
                    material.node_tree.links.new(source_socket, combine_node.inputs['Blue'])
                    # 将 Combine Color 输出连接到 Emission
                    material.node_tree.links.new(combine_node.outputs['Color'], emit_node.inputs['Color'])
                else:
                    # 直接连接（对于 RGBA 输出或非 DATA 类型）
                    material.node_tree.links.new(source_socket, emit_node.inputs['Color'])
            else:
                # 如果还是没找到，使用中性灰占位
                available_outputs = [o.name for o in yp_node.outputs] if yp_node.outputs else []
                print(
                    f"[PBR Baker][Ucupaint][{channel.id}] "
                    f"在 Ucupaint 节点输出 {available_outputs} 中找不到匹配 "
                    f"{UCUPAINT_CHANNEL_MAP.get(channel.id, [])}，输出中性灰占位。"
                    f"如需该通道，请在 Ucupaint 中添加对应通道。"
                )
                emit_node.inputs['Color'].default_value = (0.5, 0.5, 0.5, 1.0)
        
        # 保存状态（按材质名称）
        self._ucupaint_states[mat_key] = {
            'original_links': [],
            'temp_nodes': temp_nodes,
            'original_mute_state': original_mute_state,
            'original_output_node': output_node,
        }

    def _cleanup_ucupaint_channel_bake(self, material):
        """清理 Ucupaint 材质的临时修改"""
        if not material or not material.node_tree:
            return
        
        if not hasattr(self, '_ucupaint_states'):
            return
        
        mat_key = material.name
        if mat_key not in self._ucupaint_states:
            return
        
        state = self._ucupaint_states[mat_key]
        temp_nodes = state.get('temp_nodes', [])
        
        # 删除临时节点（包括专用烘焙输出节点）
        for node in temp_nodes:
            if node and node.name in material.node_tree.nodes:
                material.node_tree.nodes.remove(node)
        
        # 恢复原始输出节点的 mute 状态
        original_output_node = state.get('original_output_node')
        if original_output_node and original_output_node.name in material.node_tree.nodes:
            original_output_node.mute = state.get('original_mute_state', False)
        
        # 清除状态
        del self._ucupaint_states[mat_key]

    def _create_extraction_material(self, source_material, channel):
        """创建提取材质（支持普通材质和 Ucupaint 材质）"""
        if is_ucupaint_material(source_material):
            return self._create_ucupaint_extraction_material(source_material, channel)
        else:
            return ChannelExtractor.create_extraction_material(source_material, channel)

    def _create_ucupaint_extraction_material(self, source_material, channel):
        """从 Ucupaint 组节点输出中提取特定通道"""
        yp_node = get_ucupaint_node(source_material)
        if not yp_node:
            return source_material

        temp_mat = bpy.data.materials.new(name=f"_bake_temp_yp_{channel.id}")
        temp_mat.use_nodes = True
        nodes = temp_mat.node_tree.nodes
        links = temp_mat.node_tree.links

        nodes.clear()

        output_node = nodes.new('ShaderNodeOutputMaterial')
        output_node.location = (400, 0)

        # 原生烘焙类型：让 Blender 直接从 Principled BSDF 读取
        if channel.is_native:
            if channel.cycles_bake_type == 'NORMAL':
                return source_material

            if channel.cycles_bake_type == 'AO':
                diffuse_node = nodes.new('ShaderNodeBsdfDiffuse')
                diffuse_node.inputs['Color'].default_value = (1, 1, 1, 1)
                links.new(diffuse_node.outputs['BSDF'], output_node.inputs['Surface'])
                return temp_mat
            
            # 其他原生类型（ROUGHNESS, DIFFUSE）：返回源材质
            if source_material and source_material.node_tree:
                return source_material

        emit_node = nodes.new('ShaderNodeEmission')
        emit_node.location = (0, 0)
        links.new(emit_node.outputs['Emission'], output_node.inputs['Surface'])

        # 查找 Ucupaint 组节点对应的输出
        # UCUPAINT_CHANNEL_MAP 的值是 list（多个候选名），需要遍历匹配
        target_output_names = UCUPAINT_CHANNEL_MAP.get(channel.id, [])

        connected = False
        source_socket = None
        if target_output_names:
            # 尝试所有可能的名称（精确匹配 + 模糊匹配）
            for target_name in target_output_names:
                # 精确匹配
                if target_name in yp_node.outputs:
                    source_socket = yp_node.outputs[target_name]
                    break

                # 模糊匹配（大小写不敏感）
                target_lower = target_name.lower()
                for out in yp_node.outputs:
                    if target_lower in out.name.lower():
                        source_socket = out
                        break

                if source_socket:
                    break

        if source_socket:
            # 对于 DATA 类型通道（如 Metallic, Roughness），确保输出是纯灰度 RGB (R=G=B)
            if channel.data_type == 'DATA' and source_socket.type == 'VALUE':
                # VALUE 输出连接到 RGB 需要通过 Combine Color 确保是纯灰度
                combine_node = nodes.new('ShaderNodeCombineColor')
                combine_node.location = (200, 0)
                # 将 VALUE 连接到 Combine Color 的所有 RGB 输入
                links.new(source_socket, combine_node.inputs['Red'])
                links.new(source_socket, combine_node.inputs['Green'])
                links.new(source_socket, combine_node.inputs['Blue'])
                # 将 Combine Color 输出连接到 Emission
                links.new(combine_node.outputs['Color'], emit_node.inputs['Color'])
            else:
                # 直接连接（对于 RGBA 输出或非 DATA 类型）
                links.new(source_socket, emit_node.inputs['Color'])
            connected = True

        if not connected:
            # 兜底：使用中性灰占位（NOT yp_node.outputs[0]，那通常是 Base Color 会导致误判）
            available_outputs = [o.name for o in yp_node.outputs] if yp_node.outputs else []
            print(
                f"[PBR Baker][Ucupaint][{channel.id}] "
                f"在 Ucupaint 节点输出 {available_outputs} 中找不到匹配 "
                f"{target_output_names}，输出中性灰占位。"
                f"如需该通道，请在 Ucupaint 中添加对应通道。"
            )
            emit_node.inputs['Color'].default_value = (0.5, 0.5, 0.5, 1.0)

        return temp_mat

    def _set_active_image(self, context, image, obj):
        """在对象的当前材质中设置活动图像节点作为烘焙目标
        
        返回创建的临时节点（需要后续清理）
        """
        if not obj.material_slots:
            print(f"[PBR Baker] 警告：对象 {obj.name} 没有材质槽")
            return None

        material = obj.material_slots[0].material
        if not material or not material.node_tree:
            print(f"[PBR Baker] 警告：对象 {obj.name} 的材质无效")
            return None

        nodes = material.node_tree.nodes
        print(f"[PBR Baker] 在材质 {material.name} 中设置活动图像节点")

        image_node = None
        for node in nodes:
            if node.type == 'TEX_IMAGE' and node.image == image:
                image_node = node
                break

        created_new = False
        if not image_node:
            image_node = nodes.new('ShaderNodeTexImage')
            image_node.location = (0, 0)
            created_new = True
            print(f"[PBR Baker] 创建新图像节点: {image_node.name}")
        else:
            print(f"[PBR Baker] 找到现有图像节点: {image_node.name}")

        image_node.image = image
        image_node.select = True
        nodes.active = image_node
        
        material.node_tree.nodes.active = image_node
        print(f"[PBR Baker] 分配图像: {image.name}, 分辨率: {image.size[0]}x{image.size[1]}, 颜色空间: {image.colorspace_settings.name}")
        print(f"[PBR Baker] 图像节点 {image_node.name} 已设为活动，nodes.active={nodes.active.name}")

        if created_new:
            self._temp_image_nodes.append((material, image_node))
        
        return image_node

    def _execute_bake(self, obj, image, channel):
        """执行实际的烘焙操作
        
        使用 channel.cycles_bake_type 作为烘焙类型，
        对于原生类型（ROUGHNESS, NORMAL, AO, DIFFUSE）使用 Blender 原生烘焙，
        对于 EMIT 类型使用自定义材质输出。
        """
        bake_kwargs = {
            'type': channel.cycles_bake_type,  # 使用 cycles_bake_type 而非 bake_type
            'use_clear': True,
            'target': "IMAGE_TEXTURES",
            'margin': self.settings.margin_size,
            'margin_type': self.settings.margin_type,
            'cage_extrusion': self.settings.cage_extrusion,
            'max_ray_distance': self.settings.cage_max_ray_distance,
        }

        # 罩体模式：烘焙前自动应用罩体缩放，确保网格数据是最新的
        if self.settings.use_cage and self.settings.cage_object:
            cage_obj = self.settings.cage_object
            props = bpy.context.scene.pbr_baker
            cage_scale = props.cage_scale

            # 自动应用罩体膨胀到网格数据
            # 这样即使忘记手动点"应用罩体"，烘焙也能正确使用膨胀后的网格
            self._apply_cage_inflation(cage_obj, cage_scale)

            bake_kwargs['use_cage'] = True
            bake_kwargs['cage_object'] = cage_obj.name
            # 确保正确设置选择状态
            for o in bpy.data.objects:
                o.select_set(False)
            cage_obj.select_set(True)
            obj.select_set(True)
            bpy.context.view_layer.objects.active = obj

        # 所选物体 -> 活动物体 模式
        if self.settings.selected_to_active:
            bake_kwargs['use_selected_to_active'] = True

        bpy.ops.object.bake(**bake_kwargs)

    @staticmethod
    def _apply_cage_inflation(cage_obj, scale):
        """将缩放值应用到罩体网格数据（静态方法，供烘焙前自动调用）

        核心算法（贴近 Blender 原生 Cage 的实现方式）：
        - 复制低模得到罩体
        - 沿每个面的法线方向偏移该面的所有顶点
        - 顶点位置 = 共享面法线的平均方向 × scale

        这与"沿顶点法线"不同的关键点：
        - 沿顶点法线：在低模折角处会产生尖刺/锯齿（噪点源）
        - 沿面法线平均：罩体保持低模的形状但略大，光线方向平滑

        Blender 5.1+ 法线自动计算，无需调用 calc_normals()。
        """
        mesh = cage_obj.data
        parent_obj = cage_obj.parent

        if parent_obj and parent_obj.type == 'MESH':
            parent_verts = parent_obj.data.vertices
            cage_verts = mesh.vertices
            n_verts = min(len(parent_verts), len(cage_verts))

            # 1. 沿面法线偏移：每个顶点 = 其所有共享面的法线平均
            # 关键：使用 collections.OrderedDict-like 累加，最后归一化
            offsets_x = [0.0] * n_verts
            offsets_y = [0.0] * n_verts
            offsets_z = [0.0] * n_verts
            face_count = [0] * n_verts

            for poly in parent_obj.data.polygons:
                # 面法线（世界单位向量）
                fn = poly.normal
                for vi in poly.vertices:
                    if vi < n_verts:
                        offsets_x[vi] += fn.x
                        offsets_y[vi] += fn.y
                        offsets_z[vi] += fn.z
                        face_count[vi] += 1

            # 2. 计算平均方向并归一化
            import math
            for i in range(n_verts):
                if face_count[i] > 0:
                    ox = offsets_x[i] / face_count[i]
                    oy = offsets_y[i] / face_count[i]
                    oz = offsets_z[i] / face_count[i]
                    # 归一化
                    length = math.sqrt(ox*ox + oy*oy + oz*oz)
                    if length > 1e-8:
                        ox /= length
                        oy /= length
                        oz /= length
                    p = parent_verts[i]
                    v = cage_verts[i]
                    v.co.x = p.co.x + ox * scale
                    v.co.y = p.co.y + oy * scale
                    v.co.z = p.co.z + oz * scale

            mesh.update()
        else:
            # 无父对象时回退到顶点法线
            import math
            for v in mesh.vertices:
                n = v.normal
                length = math.sqrt(n.x*n.x + n.y*n.y + n.z*n.z)
                if length > 1e-8:
                    nx, ny, nz = n.x/length, n.y/length, n.z/length
                    v.co.x += nx * scale
                    v.co.y += ny * scale
                    v.co.z += nz * scale
            mesh.update()

    def _save_image(self, image, obj, channel):
        """保存烘焙图像到磁盘
        
        使用 image.save() 而非 save_render()，避免 Blender 色彩管理管线
        （View Transform 如 Filmic/AgX）对图像进行二次色调映射导致发灰。
        参考 paws_bakery 的实现方式。
        """
        filepath = self._get_output_filepath(obj, channel)
        
        if not filepath:
            return
        
        directory = os.path.dirname(filepath)
        if not os.path.exists(directory):
            os.makedirs(directory)

        image.filepath_raw = filepath
        image.file_format = self.settings.output_format
        
        print(f"[PBR Baker] 保存图像: {filepath}")
        print(f"[PBR Baker] 文件格式: {image.file_format}, 颜色空间: {image.colorspace_settings.name}, 浮点精度: {'32位浮点' if image.is_float else '8位整数'}, UDIM: {'是' if image.source == 'TILED' else '否'}")
        
        if channel.color_space == 'sRGB':
            pixels = list(image.pixels)
            for i in range(3, len(pixels), 4):
                if pixels[i] < 0.01:
                    pixels[i] = 1.0
            image.pixels = pixels

        # 使用 save() 直接保存原始像素数据，不经过色彩管理管线
        image.save()

    def _get_output_filepath(self, obj, channel):
        """获取完整的输出文件路径"""
        obj_name = obj.name
        
        placeholders = {
            'set_name': obj_name,
            'object': obj_name,
            'size': self.settings.resolution,
            'type_short': channel.id,
        }
        
        try:
            filename = self.settings.naming_rule.format_map(placeholders)
        except (KeyError, AttributeError):
            filename = f"{obj_name}_{self.settings.resolution}_{channel.id}"
        
        ext_map = {'PNG': '.png', 'TARGA': '.tga', 'OPEN_EXR': '.exr'}
        ext = ext_map.get(self.settings.output_format, '.png')
        
        use_udim = getattr(self.settings, 'use_udim', False)
        if use_udim:
            filename = f"{filename}.<UDIM>{ext}"
        else:
            filename = f"{filename}{ext}"
        
        if self.settings.output_path:
            base_path = bpy.path.abspath(self.settings.output_path)
        else:
            blend_filepath = bpy.data.filepath
            if blend_filepath:
                blend_dir = os.path.dirname(blend_filepath)
                base_path = os.path.join(blend_dir, "baked_textures")
            else:
                return None
        
        texture_set_dir = os.path.join(base_path, obj_name)
        return os.path.join(texture_set_dir, filename)

    def _restore_materials(self, obj):
        """烘焙后恢复原始材质"""
        if obj.name in self._original_materials:
            original_mats = self._original_materials[obj.name]
            for i, mat in enumerate(original_mats):
                if i < len(obj.material_slots):
                    obj.material_slots[i].material = mat

    def _cleanup(self, context):
        """清理临时数据"""
        # 删除临时材质
        for mat in bpy.data.materials:
            if mat.name.startswith("_bake_temp_"):
                bpy.data.materials.remove(mat)

        # 删除原材质中临时创建的图像纹理节点
        for material, image_node in self._temp_image_nodes:
            if material and material.node_tree and image_node and image_node.name in material.node_tree.nodes:
                material.node_tree.nodes.remove(image_node)
        self._temp_image_nodes.clear()

        self._original_materials.clear()
        self._temp_extraction_mats.clear()

    def _clear_progress(self, context):
        """清除进度"""
        pass

    def _cleanup_temp_image_nodes(self):
        """清理原材质中临时创建的图像纹理节点"""
        for material, image_node in self._temp_image_nodes:
            if material and material.node_tree and image_node and image_node.name in material.node_tree.nodes:
                material.node_tree.nodes.remove(image_node)
        self._temp_image_nodes.clear()

    def _restore_view_transform(self, context):
        """恢复原始view transform设置"""
        if self._original_view_transform is not None:
            scene = context.scene
            scene.view_settings.view_transform = self._original_view_transform
            self._original_view_transform = None

    def _save_viewport_state(self, context):
        """保存当前视图状态（着色模式、对象可见性）"""
        if self._viewport_modified:
            print("[PBR Baker] _save_viewport_state: 已保存过，跳过")
            return  # 已保存过，避免重复保存

        # 保存3D视口的着色模式
        for area in context.screen.areas:
            if area.type == 'VIEW_3D':
                for space in area.spaces:
                    if space.type == 'VIEW_3D':
                        self._original_shading_type = space.shading.type
                        print(f"[PBR Baker] 保存视图着色类型: {self._original_shading_type}")
                        break
                break

        # 保存所有对象的隐藏状态
        hidden_count = 0
        for obj in context.scene.objects:
            hide_state = obj.hide_get()
            self._original_hide_states[obj.name] = hide_state
            if hide_state:
                hidden_count += 1
        print(f"[PBR Baker] 保存了 {len(self._original_hide_states)} 个对象状态，其中 {hidden_count} 个是隐藏的")

        self._viewport_modified = True
        print("[PBR Baker] _viewport_modified 设置为 True")

    def _apply_bake_viewport_state(self, context):
        """应用烘焙时的视图状态：材质预览模式 + 只显示烘焙对象
        
        Cycles 的 EMIT 烘焙需要材质节点树被完整求值，
        SOLID 模式不会求值材质节点，导致 Emission 输出为空（黑图）。
        必须使用 MATERIAL 模式才能正确烘焙颜色贴图。
        """
        for area in context.screen.areas:
            if area.type == 'VIEW_3D':
                for space in area.spaces:
                    if space.type == 'VIEW_3D':
                        space.shading.type = 'MATERIAL'

        bake_obj_names = {obj.name for obj in self._bake_objects}
        for obj in context.scene.objects:
            if obj.name not in bake_obj_names:
                obj.hide_set(True)
        
        context.view_layer.update()
        bpy.context.evaluated_depsgraph_get().update()
        print("[PBR Baker] 视图模式已切换到 MATERIAL，依赖图已更新")

    def _restore_viewport_state(self, context):
        """恢复原始视图状态"""
        if not self._viewport_modified:
            print("[PBR Baker] _restore_viewport_state: _viewport_modified is False, skip")
            return

        print(f"[PBR Baker] _restore_viewport_state: 恢复视图状态, shading={self._original_shading_type}")

        # 恢复3D视口的着色模式
        if self._original_shading_type is not None:
            for area in context.screen.areas:
                if area.type == 'VIEW_3D':
                    for space in area.spaces:
                        if space.type == 'VIEW_3D':
                            print(f"[PBR Baker] 恢复视图着色: {space.shading.type} -> {self._original_shading_type}")
                            space.shading.type = self._original_shading_type
                            break
                    break

        # 恢复所有对象的隐藏状态
        restored_count = 0
        for obj in context.scene.objects:
            if obj.name in self._original_hide_states:
                original_hide = self._original_hide_states[obj.name]
                current_hide = obj.hide_get()
                if original_hide != current_hide:
                    print(f"[PBR Baker] 恢复对象可见性: {obj.name}, {current_hide} -> {original_hide}")
                    obj.hide_set(original_hide)
                    restored_count += 1
        print(f"[PBR Baker] 恢复了 {restored_count} 个对象的可见性")

        # 重置状态
        self._original_shading_type = None
        self._original_hide_states.clear()
        self._viewport_modified = False

    def _setup_engine(self, context):
        """配置渲染引擎设置"""
        scene = context.scene

        engine = self.settings.engine
        if not engine or engine not in ('CYCLES', 'BLENDER_EEVEE', 'BLENDER_WORKBENCH'):
            engine = 'CYCLES'

        scene.render.engine = engine

        if engine == 'CYCLES':
            scene.cycles.samples = self.settings.samples
            scene.cycles.use_denoising = getattr(self.settings, 'use_denoise', False)
            
            scene.cycles.device = getattr(self.settings, 'bake_device', 'GPU')
            scene.cycles.tile_size = 256

        # 配置烘焙 pass 设置（参考 paws_bakery）
        # use_pass_direct=False, use_pass_indirect=False: 禁用直接/间接光照 pass
        # use_pass_color=True: 启用颜色 pass，确保烘焙时正确捕获颜色数据
        scene.render.bake.use_pass_direct = False
        scene.render.bake.use_pass_indirect = False
        scene.render.bake.use_pass_color = True
        
        # UDIM支持
        use_udim_setting = getattr(self.settings, 'use_udim', False)
        if hasattr(scene.render.bake, 'use_udim'):
            scene.render.bake.use_udim = use_udim_setting
            print(f"[PBR Baker] UDIM Tiles: {'启用' if use_udim_setting else '禁用'}")
        else:
            print(f"[PBR Baker] UDIM Tiles: 当前Blender版本不支持")
        
        bake_device_setting = getattr(self.settings, 'bake_device', 'GPU')
        print(f"[PBR Baker] 烘焙设备设置: {bake_device_setting}")
        print(f"[PBR Baker] Cycles实际设备: {scene.cycles.device}")
        
        # 保存原始view transform设置，烘焙时禁用色调映射
        # 这对于IOR、SSS_RADIUS等需要精确数值的通道至关重要
        # Filmic/AgX等色调映射会压缩高动态范围值，导致烘焙结果不准确
        # 只在首次调用时保存，防止重复调用覆盖原始值
        if self._original_view_transform is None:
            self._original_view_transform = scene.view_settings.view_transform
        scene.view_settings.view_transform = 'Standard'  # 禁用色调映射，保持线性空间

    def _create_target_image(self, obj, channel):
        """创建烘焙目标图像"""
        name = self._get_image_name(obj, channel)

        if name in bpy.data.images:
            if self.settings.overwrite_existing:
                bpy.data.images.remove(bpy.data.images[name])
            else:
                i = 1
                while f"{name}.{i:03d}" in bpy.data.images:
                    i += 1
                name = f"{name}.{i:03d}"

        res = self.settings.resolution
        
        is_float = self.settings.color_depth == 32
        
        use_udim = getattr(self.settings, 'use_udim', False)
        
        print(f"[PBR Baker] 创建图像: {name}, 通道: {channel.id}, 分辨率: {res}x{res}, 浮点精度: {'32位浮点' if is_float else '8位整数'}, UDIM: {'是' if use_udim else '否'}")

        if use_udim:
            image = bpy.data.images.new(
                name=name,
                width=res,
                height=res,
                alpha=True,
                float_buffer=is_float,
                tiled=True
            )
        else:
            image = bpy.data.images.new(
                name=name,
                width=res,
                height=res,
                alpha=True,
                float_buffer=is_float
            )

        if channel.color_space == 'Non-Color':
            image.colorspace_settings.name = 'Non-Color'
        else:
            image.colorspace_settings.name = 'sRGB'

        if channel.color_space == 'sRGB':
            pixels = [1.0] * (res * res * 4)
            for i in range(3, len(pixels), 4):
                pixels[i] = 1.0
            image.pixels = pixels

        return image

    def _get_image_name(self, obj, channel):
        """根据命名规则生成图像名称"""
        rule = self.settings.naming_rule
        mat_name = "Material"
        if obj.material_slots and obj.material_slots[0].material:
            mat_name = obj.material_slots[0].material.name
        
        resolution = self.settings.resolution

        placeholders = {
            'set_name': mat_name,
            'object': obj.name,
            'size': resolution,
            'type_short': channel.id,
        }
        
        try:
            name = rule.format_map(placeholders)
        except (KeyError, AttributeError):
            name = f"{mat_name}_{resolution}_{channel.id}"
        
        return name

    def _create_baked_material(self, context, obj):
        """使用烘焙纹理创建新材质"""
        mat_name = f"{obj.name}_Baked"
        mat = bpy.data.materials.new(name=mat_name)
        mat.use_nodes = True

        nodes = mat.node_tree.nodes
        links = mat.node_tree.links

        nodes.clear()

        principled = nodes.new('ShaderNodeBsdfPrincipled')
        principled.location = (0, 0)

        output = nodes.new('ShaderNodeOutputMaterial')
        output.location = (400, 0)
        links.new(principled.outputs['BSDF'], output.inputs['Surface'])

        x_offset = -400
        y_offset = 0
        
        for obj_name, channel, image in self._baked_images:
            if obj_name != obj.name:
                continue

            filepath = self._get_output_filepath(obj, channel)
            
            # 直接使用内存中的烘焙图像
            loaded_image = image
            
            if filepath and os.path.exists(filepath):
                try:
                    for existing_img in bpy.data.images:
                        if existing_img.filepath_raw == filepath and existing_img != image:
                            bpy.data.images.remove(existing_img)
                            break
                    loaded_image = bpy.data.images.load(filepath, check_existing=True)
                    loaded_image.reload()
                except Exception:
                    loaded_image = image

            tex_node = nodes.new('ShaderNodeTexImage')
            tex_node.image = loaded_image
            tex_node.location = (x_offset, y_offset)
            
            if channel.color_space == 'Non-Color':
                loaded_image.colorspace_settings.name = 'Non-Color'
            else:
                loaded_image.colorspace_settings.name = 'sRGB'

            if channel == BakeChannel.BASE_COLOR:
                links.new(tex_node.outputs['Color'], principled.inputs['Base Color'])
            elif channel == BakeChannel.METALLIC:
                links.new(tex_node.outputs['Color'], principled.inputs['Metallic'])
            elif channel == BakeChannel.ROUGHNESS:
                links.new(tex_node.outputs['Color'], principled.inputs['Roughness'])
            elif channel == BakeChannel.NORMAL:
                normal_map = nodes.new('ShaderNodeNormalMap')
                normal_map.location = (x_offset + 200, y_offset)
                links.new(tex_node.outputs['Color'], normal_map.inputs['Color'])
                links.new(normal_map.outputs['Normal'], principled.inputs['Normal'])
            elif channel == BakeChannel.AO:
                # AO贴图与Base Color相乘
                mix_rgb = nodes.new('ShaderNodeMixRGB')
                mix_rgb.location = (x_offset + 200, y_offset)
                mix_rgb.blend_type = 'MULTIPLY'
                mix_rgb.inputs['Fac'].default_value = 1.0
                
                # 查找Base Color贴图节点
                base_color_node = None
                for node in nodes:
                    if node.type == 'TEX_IMAGE':
                        for baked_obj_name, baked_channel, baked_image in self._baked_images:
                            if baked_obj_name == obj.name and baked_channel == BakeChannel.BASE_COLOR:
                                if node.image == baked_image:
                                    base_color_node = node
                                    break
                        if base_color_node:
                            break
                
                if base_color_node:
                    # Base Color -> MixRGB Color1
                    links.new(base_color_node.outputs['Color'], mix_rgb.inputs['Color1'])
                    # AO -> MixRGB Color2
                    links.new(tex_node.outputs['Color'], mix_rgb.inputs['Color2'])
                    # MixRGB输出 -> Principled Base Color
                    links.new(mix_rgb.outputs['Color'], principled.inputs['Base Color'])
                else:
                    # 如果没有Base Color贴图，直接将AO连接到Base Color
                    links.new(tex_node.outputs['Color'], principled.inputs['Base Color'])
            elif channel == BakeChannel.EMISSION:
                links.new(tex_node.outputs['Color'], principled.inputs['Emission Color'])
            elif channel == BakeChannel.ALPHA:
                links.new(tex_node.outputs['Color'], principled.inputs['Alpha'])
            elif channel == BakeChannel.CLEARCOAT:
                links.new(tex_node.outputs['Color'], principled.inputs['Coat Weight'])
            elif channel == BakeChannel.CLEARCOAT_ROUGHNESS:
                links.new(tex_node.outputs['Color'], principled.inputs['Coat Roughness'])
            elif channel == BakeChannel.ANISOTROPIC:
                links.new(tex_node.outputs['Color'], principled.inputs['Anisotropic'])
            elif channel == BakeChannel.ANISOTROPIC_DIRECTION:
                links.new(tex_node.outputs['Color'], principled.inputs['Anisotropic Rotation'])
            elif channel == BakeChannel.SUBSURFACE:
                # SSS贴图直接连接到Principled BSDF的Subsurface Weight输入
                # Radius作为材质参数不参与烘焙
                links.new(tex_node.outputs['Color'], principled.inputs['Subsurface Weight'])
            elif channel == BakeChannel.REFRACTION:
                links.new(tex_node.outputs['Color'], principled.inputs['Transmission Weight'])
            elif channel == BakeChannel.IOR:
                links.new(tex_node.outputs['Color'], principled.inputs['IOR'])
            elif channel == BakeChannel.SPECULAR:
                links.new(tex_node.outputs['Color'], principled.inputs['Specular IOR Level'])
            elif channel == BakeChannel.HEIGHT:
                displacement = nodes.new('ShaderNodeDisplacement')
                displacement.location = (x_offset + 200, y_offset - 200)
                displacement.inputs['Scale'].default_value = 0.1
                links.new(tex_node.outputs['Color'], displacement.inputs['Height'])
                links.new(displacement.outputs['Displacement'], output.inputs['Displacement'])

            y_offset -= 300

        if obj.material_slots:
            obj.material_slots[0].material = mat
        else:
            obj.data.materials.append(mat)
