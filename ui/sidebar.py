"""侧边栏主面板"""
import bpy
from bpy.types import Panel, UIList, Operator


# === 对象列表操作符 ===
class PBR_BAKER_OT_add_bake_object(Operator):
    """添加选中的对象到烘焙列表"""
    bl_idname = "pbr_baker.add_bake_object"
    bl_label = "添加对象"
    bl_options = {'REGISTER', 'UNDO'}
    
    @classmethod
    def poll(cls, context):
        return context.selected_objects
    
    def execute(self, context):
        props = context.scene.pbr_baker
        
        # 获取已添加的对象引用
        existing_objs = {item.obj_ptr for item in props.bake_objects if item.obj_ptr}
        
        added_count = 0
        for obj in context.selected_objects:
            if obj.type == 'MESH' and obj not in existing_objs:
                item = props.bake_objects.add()
                item.obj_name = obj.name
                item.obj_ptr = obj
                item.enabled = True
                added_count += 1
        
        if added_count > 0:
            self.report({'INFO'}, f"已添加 {added_count} 个对象")
        else:
            self.report({'WARNING'}, "没有可添加的对象（已存在或不是网格）")
        
        return {'FINISHED'}


class PBR_BAKER_OT_remove_bake_object(Operator):
    """从烘焙列表中移除选中的对象"""
    bl_idname = "pbr_baker.remove_bake_object"
    bl_label = "移除对象"
    bl_options = {'REGISTER', 'UNDO'}
    
    @classmethod
    def poll(cls, context):
        props = context.scene.pbr_baker
        return len(props.bake_objects) > 0
    
    def execute(self, context):
        props = context.scene.pbr_baker
        
        if props.bake_objects_index < len(props.bake_objects):
            props.bake_objects.remove(props.bake_objects_index)
            props.bake_objects_index = min(props.bake_objects_index, len(props.bake_objects) - 1)
        
        return {'FINISHED'}


class PBR_BAKER_OT_clear_bake_objects(Operator):
    """清空烘焙对象列表"""
    bl_idname = "pbr_baker.clear_bake_objects"
    bl_label = "清空列表"
    bl_options = {'REGISTER', 'UNDO'}
    
    def execute(self, context):
        props = context.scene.pbr_baker
        props.bake_objects.clear()
        props.bake_objects_index = 0
        self.report({'INFO'}, "已清空烘焙对象列表")
        return {'FINISHED'}


class PBR_BAKER_OT_select_bake_object(Operator):
    """在3D视图中选择列表中的对象"""
    bl_idname = "pbr_baker.select_bake_object"
    bl_label = "选择对象"
    bl_options = {'REGISTER', 'UNDO'}
    
    index: bpy.props.IntProperty()
    
    def execute(self, context):
        props = context.scene.pbr_baker
        
        if self.index < len(props.bake_objects):
            item = props.bake_objects[self.index]
            if item.obj_ptr:
                # 取消所有选择
                bpy.ops.object.select_all(action='DESELECT')
                # 选择目标对象
                item.obj_ptr.select_set(True)
                context.view_layer.objects.active = item.obj_ptr
        
        return {'FINISHED'}


# === 罩体操作符 ===
def _create_cage_inflation_node_group():
    """创建罩体膨胀几何节点组（仅供可视化预览用，烘焙时不会使用）"""
    node_group = bpy.data.node_groups.new(name="罩体膨胀", type='GeometryNodeTree')

    # 添加输入接口
    node_group.interface.new_socket(name="几何数据", in_out='INPUT', socket_type='NodeSocketGeometry')
    scale_socket = node_group.interface.new_socket(name="缩放", in_out='INPUT', socket_type='NodeSocketFloat')
    scale_socket.default_value = 0.1
    scale_socket.min_value = 0.0
    scale_socket.max_value = 1.0

    # 添加输出接口
    node_group.interface.new_socket(name="几何数据", in_out='OUTPUT', socket_type='NodeSocketGeometry')

    # 添加节点
    nodes = node_group.nodes
    links = node_group.links

    # Group Input
    input_node = nodes.new('NodeGroupInput')
    input_node.location = (-400, 0)

    # Group Output
    output_node = nodes.new('NodeGroupOutput')
    output_node.location = (400, 0)

    # Set Position 节点 - 沿法线方向偏移
    set_pos = nodes.new('GeometryNodeSetPosition')
    set_pos.location = (0, 0)

    # Normal 节点 - 获取法线方向
    normal_node = nodes.new('GeometryNodeInputNormal')
    normal_node.location = (-200, -200)

    # Vector Math (Scale) - 将法线乘以缩放值
    vec_scale = nodes.new('ShaderNodeVectorMath')
    vec_scale.operation = 'SCALE'
    vec_scale.location = (-100, -100)

    # 连接节点
    links.new(input_node.outputs['几何数据'], set_pos.inputs['Geometry'])
    links.new(normal_node.outputs['Normal'], vec_scale.inputs['Vector'])
    links.new(input_node.outputs['缩放'], vec_scale.inputs['Scale'])
    links.new(vec_scale.outputs['Vector'], set_pos.inputs['Offset'])
    links.new(set_pos.outputs['Geometry'], output_node.inputs['几何数据'])

    return node_group


def _get_cage_scale_id(modifier):
    """获取罩体膨胀修改器中"缩放"输入的 ID 属性标识符。"""
    if not modifier or modifier.type != 'NODES' or not modifier.node_group:
        return None
    for item in modifier.node_group.interface.items_tree:
        if item.in_out == 'INPUT' and item.name == '缩放':
            return item.identifier
    return None


class PBR_BAKER_OT_apply_cage(Operator):
    """将场景属性中的罩体缩放值应用到罩体网格数据

    这样 bake(use_cage=True) 才能正确使用膨胀后的网格。
    每次调整缩放值后需要点击"应用罩体"按钮。
    """
    bl_idname = "pbr_baker.apply_cage"
    bl_label = "应用罩体"
    bl_options = {'REGISTER', 'UNDO'}

    def execute(self, context):
        props = context.scene.pbr_baker
        cage_obj = props.cage_object
        if not cage_obj:
            self.report({'ERROR'}, "没有罩体对象，请先创建罩体")
            return {'CANCELLED'}

        scale = props.cage_scale
        _apply_cage_inflation(cage_obj, scale)

        self.report({'INFO'}, f"已应用罩体膨胀（缩放={scale:.4f}）")
        return {'FINISHED'}


class PBR_BAKER_OT_toggle_cage_viewport(Operator):
    """切换罩体对象在视口中的显示/隐藏（眼睛图标）"""
    bl_idname = "pbr_baker.toggle_cage_viewport"
    bl_label = "切换罩体视图显示"

    def execute(self, context):
        props = context.scene.pbr_baker
        cage_obj = props.cage_object
        if not cage_obj:
            return {'CANCELLED'}
        # hide_get() 反映视口隐藏状态
        cage_obj.hide_set(not cage_obj.hide_get())
        return {'FINISHED'}


class PBR_BAKER_OT_toggle_cage_viewport_disable(Operator):
    """切换罩体在视口中是否可点击选择（屏幕图标）"""
    bl_idname = "pbr_baker.toggle_cage_viewport_disable"
    bl_label = "切换罩体视口可选"

    def execute(self, context):
        props = context.scene.pbr_baker
        cage_obj = props.cage_object
        if not cage_obj:
            return {'CANCELLED'}
        # hide_viewport 控制视口是否禁用（不可点击/不显示）
        cage_obj.hide_viewport = not cage_obj.hide_viewport
        return {'FINISHED'}


class PBR_BAKER_OT_toggle_cage_render_disable(Operator):
    """切换罩体在渲染时是否可见（相机图标）"""
    bl_idname = "pbr_baker.toggle_cage_render_disable"
    bl_label = "切换罩体渲染可见"

    def execute(self, context):
        props = context.scene.pbr_baker
        cage_obj = props.cage_object
        if not cage_obj:
            return {'CANCELLED'}
        # hide_render 控制渲染时是否可见
        cage_obj.hide_render = not cage_obj.hide_render
        return {'FINISHED'}


def _apply_cage_inflation(cage_obj, scale):
    """将缩放值应用到罩体对象的网格数据

    核心算法（贴近 Blender 原生 Cage）：
    - 沿每个共享面法线的平均方向偏移顶点
    - 这样低模折角处罩体保持平滑，不会出现尖刺/锯齿
    - bake(use_cage=True) 从罩体表面射出光线时，能正确命中高模

    必须直接修改 mesh.data.vertices，因为 bake 读取网格数据，
    而非修改器计算结果。

    Blender 5.1+ 法线自动计算，无需 calc_normals()。
    """
    import bpy
    import math
    mesh = cage_obj.data

    # 保存并恢复对象模式
    original_mode = bpy.context.object.mode if bpy.context.object else 'OBJECT'
    if bpy.context.object and bpy.context.object.mode != 'OBJECT':
        bpy.ops.object.mode_set(mode='OBJECT')

    # 确保罩体对象被选中且为活动对象
    bpy.ops.object.select_all(action='DESELECT')
    cage_obj.select_set(True)
    bpy.context.view_layer.objects.active = cage_obj

    parent_obj = cage_obj.parent
    if parent_obj and parent_obj.type == 'MESH':
        parent_verts = parent_obj.data.vertices
        cage_verts = mesh.vertices
        n_verts = min(len(parent_verts), len(cage_verts))

        # 沿面法线平均方向偏移
        offsets_x = [0.0] * n_verts
        offsets_y = [0.0] * n_verts
        offsets_z = [0.0] * n_verts
        face_count = [0] * n_verts

        for poly in parent_obj.data.polygons:
            fn = poly.normal
            for vi in poly.vertices:
                if vi < n_verts:
                    offsets_x[vi] += fn.x
                    offsets_y[vi] += fn.y
                    offsets_z[vi] += fn.z
                    face_count[vi] += 1

        for i in range(n_verts):
            if face_count[i] > 0:
                ox = offsets_x[i] / face_count[i]
                oy = offsets_y[i] / face_count[i]
                oz = offsets_z[i] / face_count[i]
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
        # 无父对象回退
        for v in mesh.vertices:
            n = v.normal
            length = math.sqrt(n.x*n.x + n.y*n.y + n.z*n.z)
            if length > 1e-8:
                v.co.x += (n.x / length) * scale
                v.co.y += (n.y / length) * scale
                v.co.z += (n.z / length) * scale
        mesh.update()

    # 恢复对象模式
    if bpy.context.object and bpy.context.object.mode != original_mode:
        try:
            bpy.ops.object.mode_set(mode=original_mode)
        except RuntimeError:
            pass


class PBR_BAKER_OT_toggle_cage(Operator):
    """切换罩体状态，开启时自动创建罩体对象，关闭时自动删除"""
    bl_idname = "pbr_baker.toggle_cage"
    bl_label = "罩体"
    bl_options = {'REGISTER', 'UNDO'}

    @classmethod
    def poll(cls, context):
        return context.active_object and context.active_object.type == 'MESH'

    def execute(self, context):
        props = context.scene.pbr_baker

        # 如果已经启用罩体，则关闭并删除罩体
        if props.use_cage:
            cage_obj = props.cage_object

            # 删除罩体对象
            if cage_obj and cage_obj.name in bpy.data.objects:
                bpy.data.objects.remove(cage_obj, do_unlink=True)

            props.use_cage = False
            props.cage_object = None
            self.report({'INFO'}, "已关闭罩体并删除罩体对象")
            return {'FINISHED'}

        # 开启罩体并自动创建
        active_obj = context.active_object
        if not active_obj or active_obj.type != 'MESH':
            self.report({'ERROR'}, "请先选择一个网格对象作为活动物体")
            return {'CANCELLED'}

        original_name = active_obj.name

        # 复制活动物体
        bpy.ops.object.select_all(action='DESELECT')
        active_obj.select_set(True)
        context.view_layer.objects.active = active_obj
        bpy.ops.object.duplicate()
        cage_obj = context.active_object

        # 重命名为"xx罩体"
        cage_obj.name = f"{original_name}罩体"

        # 将罩体设置为活动物体的子对象
        cage_obj.parent = active_obj
        cage_obj.matrix_parent_inverse = active_obj.matrix_world.inverted()

        # 自动计算合理的初始缩放值（基于模型包围盒大小）
        bbox_min = [float('inf')] * 3
        bbox_max = [float('-inf')] * 3
        for v in active_obj.data.vertices:
            co = v.co
            for i in range(3):
                bbox_min[i] = min(bbox_min[i], co[i])
                bbox_max[i] = max(bbox_max[i], co[i])
        bbox_size = [bbox_max[i] - bbox_min[i] for i in range(3)]
        avg_size = sum(bbox_size) / 3.0
        # 初始缩放设为包围盒平均尺寸的 5%
        initial_scale = avg_size * 0.05
        initial_scale = max(0.001, min(initial_scale, 1.0))

        # 直接应用膨胀到网格数据（关键！这样 bake 才能正确使用）
        _apply_cage_inflation(cage_obj, initial_scale)

        # 同步缩放值到场景属性
        props.cage_scale = initial_scale

        # 将罩体设置为当前罩体对象
        props.cage_object = cage_obj
        props.use_cage = True

        self.report({'INFO'}, f"已创建罩体: {cage_obj.name}（缩放={initial_scale:.4f}）")
        return {'FINISHED'}

class PBR_BAKER_UL_bake_objects(UIList):
    """烘焙对象列表 - 参考 Blender 原生顶点组/UV贴图 UI 风格"""
    
    def draw_item(self, context, layout, data, item, icon, active_data, active_propname, index):
        # 创建一行，类似顶点组列表的布局
        row = layout.row(align=True)
        
        # 左侧：启用复选框
        row.prop(item, "enabled", text="")
        
        # 中间：对象名称（使用 label 显示，稳定可靠）
        name = item.obj_name if item.obj_name else (item.obj_ptr.name if item.obj_ptr else "未知对象")
        row.label(text=name, icon='OBJECT_DATA')
        
        # 右侧：快速选择按钮（类似顶点组的锁定/显示按钮）
        op = row.operator("pbr_baker.select_bake_object", text="", icon='RESTRICT_SELECT_OFF', emboss=False)
        op.index = index


# Channel preset definitions: (preset_id, display_name, channel_ids)
CHANNEL_PRESETS = [
    ('metallic_roughness', 'Metallic-Roughness', [
        'base_color', 'metallic', 'roughness', 'normal', 'ao', 'emission', 'alpha',
    ]),
    ('specular_glossiness', 'Specular-Glossiness', [
        'base_color', 'specular', 'glossiness', 'normal', 'ao', 'emission', 'alpha',
    ]),
    ('standard_pbr', '标准PBR', [
        'base_color', 'metallic', 'roughness', 'normal', 'ao', 'height', 'emission', 'alpha',
    ]),
    ('transparent', '透明材质', [
        'base_color', 'normal', 'ao', 'alpha', 'refraction',
    ]),
    ('emission', '自发光', [
        'base_color', 'emission', 'normal', 'ao',
    ]),
    ('clearcoat', '清漆', [
        'base_color', 'metallic', 'roughness', 'normal', 'ao', 'clearcoat', 'clearcoat_roughness',
    ]),
    ('anisotropic', '各向异性', [
        'base_color', 'metallic', 'roughness', 'normal', 'ao', 'anisotropic', 'anisotropic_direction',
    ]),
    ('sss', '次表面散射', [
        'base_color', 'normal', 'ao', 'sss_weight', 'sss_radius', 'emission', 'roughness',
    ]),
    ('displacement', '置换/视差', [
        'base_color', 'normal', 'height', 'ao', 'displacement',
    ]),
    ('full_pbr', '完整PBR', [
        'base_color', 'metallic', 'roughness', 'normal', 'ao', 'height',
        'emission', 'alpha', 'specular', 'glossiness', 'diffuse', 'refraction',
        'clearcoat', 'clearcoat_roughness', 'anisotropic', 'anisotropic_direction',
        'sss_weight', 'sss_radius', 'subsurface', 'ior',
    ]),
]

class PBR_BAKER_PT_main_panel(Panel):
    """PBR Baker主控制面板"""
    bl_label = "PBR Baker"
    bl_idname = "PBR_BAKER_PT_main_panel"
    bl_space_type = 'VIEW_3D'
    bl_region_type = 'UI'
    bl_category = "PBR Baker"
    
    def draw(self, context):
        layout = self.layout
        props = context.scene.pbr_baker
        
        from ..core.channels import init_channel_enables
        init_channel_enables(props)
        
        # === Action Buttons ===
        if props.is_baking:
            layout.operator("pbr_baker.cancel_bake", text="取消烘焙", icon='CANCEL')
        else:
            row = layout.row(align=True)
            row.scale_y = 1.5
            row.operator("pbr_baker.bake_selected", text="烘焙", icon='RENDER_STILL')
        
        layout.separator()
        
        # === 烘焙对象提示 ===
        box = layout.box()
        row = box.row()
        row.label(text="烘焙对象", icon='OBJECT_DATA')
        
        # 显示当前选中的对象
        selected_meshes = [obj for obj in context.selected_objects if obj.type == 'MESH']
        if selected_meshes:
            col = box.column(align=True)
            for obj in selected_meshes:
                row = col.row()
                row.label(text=obj.name, icon='MESH_DATA')
            box.label(text=f"共 {len(selected_meshes)} 个对象", icon='INFO')
        else:
            box.label(text="请在大纲视图中选择要烘焙的对象", icon='INFO')
        
        # === 所选物体 -> 活动物体 ===
        box = layout.box()
        row = box.row()
        row.prop(props, "selected_to_active", text="所选物体 -> 活动物体", icon='MOD_BOOLEAN')
        
        if props.selected_to_active:
            col = box.column(align=True)
            # 使用operator替代prop，点击时自动创建罩体
            row = col.row()
            icon = 'CHECKBOX_HLT' if props.use_cage else 'CHECKBOX_DEHLT'
            row.operator("pbr_baker.toggle_cage", text="罩体", icon=icon)
            if props.use_cage:
                col.prop(props, "cage_object", text="")
                # 罩体缩放控制
                col.prop(props, "cage_scale", text="缩放")
                # 应用按钮：将缩放值写入罩体网格数据
                if props.cage_object:
                    # 三个可见性按钮：视图显示() / 视图可选(🖥) / 渲染(📷)
                    row = col.row(align=True)
                    cage = props.cage_object
                    row.operator(
                        "pbr_baker.toggle_cage_viewport",
                        text="",
                        icon='HIDE_OFF' if not cage.hide_get() else 'HIDE_ON',
                    )
                    row.operator(
                        "pbr_baker.toggle_cage_viewport_disable",
                        text="",
                        icon='RESTRICT_VIEW_OFF' if not cage.hide_viewport else 'RESTRICT_VIEW_ON',
                    )
                    row.operator(
                        "pbr_baker.toggle_cage_render_disable",
                        text="",
                        icon='RESTRICT_RENDER_OFF' if not cage.hide_render else 'RESTRICT_RENDER_ON',
                    )
                # 使用罩体时，挤出和最大光线距离禁用
                sub = col.column()
                sub.enabled = not props.use_cage
                sub.prop(props, "cage_extrusion")
                sub.prop(props, "cage_max_ray_distance", text="最大光线距离")
            else:
                col.prop(props, "cage_extrusion")
                col.prop(props, "cage_max_ray_distance", text="最大光线距离")
        
        # === Channel Presets ===
        box = layout.box()
        row = box.row(align=True)
        row.label(text="通道预设", icon='PRESET')
        preset_name = "选择预设"
        for preset in CHANNEL_PRESETS:
            if preset[0] == props.selected_channel_preset:
                preset_name = preset[1]
                break
        row.menu("PBR_BAKER_MT_channel_preset_menu", text=preset_name, icon='DOWNARROW_HLT')
        
        # === Channel Selection ===
        box = layout.box()
        row = box.row()
        row.prop(props, "show_channels", text="", icon='TRIA_DOWN' if props.show_channels else 'TRIA_RIGHT')
        row.label(text="烘焙通道选择", icon='IMAGE_DATA')
        
        if props.show_channels:
            # 确保通道已初始化 / 增量补齐（处理插件升级后老 .blend 缺少新通道的情况）
            from ..core.channels import init_channel_enables
            init_channel_enables(props)

            col = box.column(align=True)

            # Channel checkboxes in 2 columns
            channels = list(props.channel_enables)
            for i in range(0, len(channels), 2):
                row = col.row(align=True)
                if i < len(channels):
                    ch = channels[i]
                    row.prop(ch, "enabled", text=ch.display_name)
                if i + 1 < len(channels):
                    ch = channels[i + 1]
                    row.prop(ch, "enabled", text=ch.display_name)
            
            # Quick buttons
            row = box.row(align=True)
            row.operator("pbr_baker.auto_detect_channels", text="智能检测", icon='VIEWZOOM')
            row.operator("pbr_baker.select_all_channels", text="全选", icon='CHECKBOX_HLT')
            row.operator("pbr_baker.deselect_all_channels", text="清空", icon='CHECKBOX_DEHLT')
        
        # === Quality Control ===
        box = layout.box()
        row = box.row()
        row.prop(props, "show_quality", text="", icon='TRIA_DOWN' if props.show_quality else 'TRIA_RIGHT')
        row.label(text="质量控制", icon='PREFERENCES')
        
        if props.show_quality:
            col = box.column(align=True)
            col.prop(props, "quality_preset", text="预设")
            col.separator()
            col.prop(props, "resolution", text="分辨率")
            col.prop(props, "samples", text="采样数")
            col.prop(props, "anti_aliasing", text="抗锯齿")
            col.prop(props, "margin_size", text="边缘扩展")
            col.prop(props, "margin_type", text="边缘方式")
            
            # Advanced options
            if props.show_advanced:
                col.separator()
                col.prop(props, "output_format", text="格式")
                col.prop(props, "color_depth", text="位深度")
                col.separator()
                col.prop(props, "bake_device", text="烘焙设备")
                col.prop(props, "use_denoise", text="启用降噪")
                col.prop(props, "use_udim", text="UDIM Tiles")
            
            row = box.row()
            row.prop(props, "show_advanced", text="高级选项" if not props.show_advanced else "隐藏高级", 
                     icon='PREFERENCES')
        
        # === Output Settings ===
        box = layout.box()
        row = box.row()
        row.prop(props, "show_output", text="", icon='TRIA_DOWN' if props.show_output else 'TRIA_RIGHT')
        row.label(text="输出设置", icon='FILE_FOLDER')
        
        if props.show_output:
            col = box.column(align=True)
            col.prop(props, "output_path", text="路径")
            
            # 显示实际输出路径
            if props.output_path:
                actual_path = bpy.path.abspath(props.output_path)
            elif bpy.data.filepath:
                import os
                blend_dir = os.path.dirname(bpy.data.filepath)
                actual_path = os.path.join(blend_dir, "baked_textures")
            else:
                actual_path = None
            
            if actual_path:
                box.label(text=f"实际路径: {actual_path}", icon='INFO')
            else:
                box.label(text="请先保存 blend 文件", icon='ERROR')
            
            col.prop(props, "naming_rule", text="命名")
            
            # 显示命名预览
            sample_mat = "Material"
            sample_obj = "Cube"
            sample_size = props.resolution
            sample_channel = "base_color"
            
            try:
                preview_name = props.naming_rule.format(
                    set_name=sample_mat,
                    object=sample_obj,
                    size=sample_size,
                    type_short=sample_channel
                )
                box.label(text=f"预览: {preview_name}.png", icon='FILE_IMAGE')
            except (KeyError, AttributeError):
                box.label(text="命名模板无效", icon='ERROR')
            
            col.prop(props, "overwrite_existing", text="覆盖已有")
            col.prop(props, "auto_create_material", text="自动创建材质")
        
# Channel preset menu
class PBR_BAKER_MT_channel_preset_menu(bpy.types.Menu):
    """通道预设下拉菜单"""
    bl_idname = "PBR_BAKER_MT_channel_preset_menu"
    bl_label = "通道预设"
    
    def draw(self, context):
        layout = self.layout
        for preset in CHANNEL_PRESETS:
            layout.operator("pbr_baker.apply_channel_preset", text=preset[1]).preset_id = preset[0]


# Operator to apply channel presets
class PBR_BAKER_OT_apply_channel_preset(bpy.types.Operator):
    """应用通道预设"""
    bl_idname = "pbr_baker.apply_channel_preset"
    bl_label = "应用预设"
    
    preset_id: bpy.props.StringProperty()
    
    def execute(self, context):
        props = context.scene.pbr_baker

        # Find the preset
        target_channels = None
        for preset in CHANNEL_PRESETS:
            if preset[0] == self.preset_id:
                target_channels = preset[2]
                break

        if target_channels is None:
            self.report({'WARNING'}, f"未知预设: {self.preset_id}")
            return {'CANCELLED'}

        # 增量补齐（处理插件升级后老 .blend 缺少新通道的情况）
        from ..core.channels import init_channel_enables
        init_channel_enables(props)

        # Apply preset
        channel_ids = set(target_channels)
        for ch in props.channel_enables:
            ch.enabled = ch.channel_id in channel_ids

        props.selected_channel_preset = self.preset_id

        self.report({'INFO'}, f"已应用预设: {self.preset_id}")
        return {'FINISHED'}

# Additional small operators for channel selection
class PBR_BAKER_OT_select_all_channels(bpy.types.Operator):
    """全选所有通道"""
    bl_idname = "pbr_baker.select_all_channels"
    bl_label = "全选通道"
    
    def execute(self, context):
        for ch in context.scene.pbr_baker.channel_enables:
            ch.enabled = True
        return {'FINISHED'}

class PBR_BAKER_OT_deselect_all_channels(bpy.types.Operator):
    """清空所有通道"""
    bl_idname = "pbr_baker.deselect_all_channels"
    bl_label = "清空通道"
    
    def execute(self, context):
        for ch in context.scene.pbr_baker.channel_enables:
            ch.enabled = False
        return {'FINISHED'}
