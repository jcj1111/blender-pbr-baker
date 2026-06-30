"""烘焙操作符 - 使用 Blender 原生进度显示系统"""
import bpy
import os
from bpy.types import Operator


class PBR_BAKER_OT_bake_selected(Operator):
    """烘焙选中的对象 - 使用 Blender 原生进度显示"""
    bl_idname = "pbr_baker.bake_selected"
    bl_label = "烘焙选中对象"
    bl_description = "烘焙当前选中的对象的PBR贴图"
    bl_options = {'REGISTER'}

    _engine = None
    _timer = None

    @classmethod
    def poll(cls, context):
        return (context.scene is not None and
                len([o for o in context.selected_objects if o.type == 'MESH']) > 0 and
                not context.scene.pbr_baker.is_baking)

    def invoke(self, context, event):
        import importlib
        from .. import core
        importlib.reload(core.baker)
        from ..core.baker import BakeEngine, BakeSettings

        props = context.scene.pbr_baker

        # Build settings from scene properties
        settings = BakeSettings()
        settings.engine = props.render_engine
        settings.resolution = int(props.resolution)
        settings.samples = props.samples
        settings.margin_type = props.margin_type
        settings.margin_size = props.margin_size
        settings.output_format = props.output_format
        settings.color_depth = int(props.color_depth)
        settings.output_path = props.output_path
        settings.naming_rule = props.naming_rule
        settings.overwrite_existing = props.overwrite_existing
        settings.auto_create_material = props.auto_create_material
        settings.anti_aliasing = props.anti_aliasing
        settings.selected_to_active = props.selected_to_active
        settings.use_cage = props.use_cage
        settings.cage_object = props.cage_object
        settings.cage_extrusion = props.cage_extrusion
        settings.cage_max_ray_distance = props.cage_max_ray_distance
        settings.enabled_channels = props.get_enabled_channels()
        settings.bake_device = getattr(props, 'bake_device', 'GPU')
        settings.use_denoise = getattr(props, 'use_denoise', False)
        settings.use_udim = getattr(props, 'use_udim', False)

        # Validate
        engine = BakeEngine()
        engine.settings = settings
        result = engine.validate(context)

        if not result.is_valid:
            for error, ctx in result.errors:
                self.report({'ERROR'}, f"{error.code}: {error.message} - {ctx}")
            return {'CANCELLED'}

        for warning, ctx in result.warnings:
            self.report({'WARNING'}, f"{warning.code}: {warning.message} - {ctx}")

        # Initialize engine
        engine.init_bake(context)

        props.is_baking = True
        self._engine = engine

        # Prepare first bake step
        prepare_result = engine.prepare_next_step(context)

        if prepare_result == 'FINISHED':
            # No channels to bake
            self._finish_bake(context)
            return {'FINISHED'}
        elif prepare_result == 'CANCELLED':
            self._cancel_bake(context)
            return {'CANCELLED'}

        # Add timer for modal execution
        self._timer = context.window_manager.event_timer_add(0.1, window=context.window)
        context.window_manager.modal_handler_add(self)

        # Execute first bake step directly from invoke() - this shows native progress UI
        # Calling from invoke() (not from modal/timer) allows Blender to handle events properly
        engine.execute_bake_step(context)

        return {'RUNNING_MODAL'}

    def modal(self, context, event):
        props = context.scene.pbr_baker

        # Check for cancellation via ESC
        if event.type == 'ESC' and event.value == 'PRESS':
            self._cancel_bake(context)
            return {'CANCELLED'}

        # Check if cancelled via UI button
        if not props.is_baking:
            self._cancel_bake(context)
            return {'CANCELLED'}

        if event.type == 'TIMER':
            # Check if a bake job is currently running
            if bpy.app.is_job_running('OBJECT_BAKE'):
                # Bake is in progress, let events pass through to keep UI responsive
                return {'PASS_THROUGH'}

            # Bake step completed, handle completion
            self._engine.on_bake_step_complete()

            # Prepare next step
            result = self._engine.prepare_next_step(context)

            if result == 'FINISHED':
                # All steps completed
                self._finish_bake(context)
                return {'FINISHED'}
            elif result == 'CANCELLED':
                self._cancel_bake(context)
                return {'CANCELLED'}
            elif result == 'READY':
                # Execute next bake step from modal TIMER event
                # This is the key: calling INVOKE_DEFAULT from modal TIMER allows
                # Blender to show native progress UI while keeping UI responsive
                self._engine.execute_bake_step(context)
                return {'PASS_THROUGH'}

        # Let events pass through to keep UI responsive
        return {'PASS_THROUGH'}

    def _cancel_bake(self, context):
        """取消烘焙"""
        props = context.scene.pbr_baker
        props.is_baking = False

        if self._engine:
            self._engine.cancel()
            # 取消时也需要恢复视图状态和清理资源
            self._engine.finish_bake(context)

        self._cleanup(context)
        self.report({'INFO'}, "烘焙已取消")

    def _finish_bake(self, context):
        """完成烘焙"""
        props = context.scene.pbr_baker

        if self._engine:
            self._engine.finish_bake(context)
            image_count = len(self._engine._baked_images)
            self.report({'INFO'}, f"烘焙完成！共生成 {image_count} 张贴图")

        props.is_baking = False
        self._cleanup(context)

    def _cleanup(self, context):
        """清理资源"""
        if self._timer:
            context.window_manager.event_timer_remove(self._timer)
            self._timer = None

        self._engine = None


class PBR_BAKER_OT_bake_all(Operator):
    """烘焙场景中所有网格对象"""
    bl_idname = "pbr_baker.bake_all"
    bl_label = "烘焙所有对象"
    bl_description = "烘焙场景中所有网格对象的PBR贴图"
    bl_options = {'REGISTER', 'UNDO'}

    @classmethod
    def poll(cls, context):
        return (context.scene is not None and
                len([o for o in context.scene.objects if o.type == 'MESH']) > 0 and
                not context.scene.pbr_baker.is_baking)

    def execute(self, context):
        # Select all mesh objects
        bpy.ops.object.select_all(action='DESELECT')
        for obj in context.scene.objects:
            if obj.type == 'MESH' and obj.pbr_baker.include_in_batch:
                obj.select_set(True)

        context.view_layer.objects.active = context.selected_objects[0] if context.selected_objects else None

        # Call bake_selected
        return bpy.ops.pbr_baker.bake_selected('INVOKE_DEFAULT')


class PBR_BAKER_OT_cancel_bake(Operator):
    """取消当前烘焙"""
    bl_idname = "pbr_baker.cancel_bake"
    bl_label = "取消烘焙"
    bl_description = "取消正在进行的烘焙操作"

    @classmethod
    def poll(cls, context):
        return context.scene.pbr_baker.is_baking

    def execute(self, context):
        context.scene.pbr_baker.is_baking = False
        self.report({'INFO'}, "烘焙已取消")
        return {'FINISHED'}


class PBR_BAKER_OT_quick_bake(Operator):
    """一键烘焙 - 使用推荐参数"""
    bl_idname = "pbr_baker.quick_bake"
    bl_label = "一键烘焙"
    bl_description = "使用推荐参数快速烘焙当前材质"
    bl_options = {'REGISTER', 'UNDO'}

    @classmethod
    def poll(cls, context):
        obj = context.active_object
        return (obj is not None and obj.type == 'MESH' and
                obj.active_material is not None and
                not context.scene.pbr_baker.is_baking)

    def execute(self, context):
        props = context.scene.pbr_baker

        # Apply quality preset
        props.apply_quality_preset()

        # Execute bake
        return bpy.ops.pbr_baker.bake_selected('INVOKE_DEFAULT')


class PBR_BAKER_OT_auto_detect_channels(Operator):
    """自动检测需要烘焙的通道"""
    bl_idname = "pbr_baker.auto_detect_channels"
    bl_label = "智能检测通道"
    bl_description = "根据材质节点自动检测需要烘焙的通道"

    @classmethod
    def poll(cls, context):
        obj = context.active_object
        return obj is not None and obj.type == 'MESH' and obj.active_material is not None

    def execute(self, context):
        props = context.scene.pbr_baker
        mat = context.active_object.active_material

        # Auto-detect channels from material nodes
        channel_ids = set()

        if mat and mat.node_tree:
            for node in mat.node_tree.nodes:
                if node.type == 'BSDF_PRINCIPLED':
                    input_checks = {
                        'Base Color': 'base_color',
                        'Metallic': 'metallic',
                        'Roughness': 'roughness',
                        'Emission Color': 'emission',
                        'Alpha': 'alpha',
                        'Coat Weight': 'clearcoat',
                        'Coat Roughness': 'clearcoat_roughness',
                        'Anisotropic': 'anisotropic',
                        'Subsurface Weight': 'subsurface',
                        'Transmission Weight': 'refraction',
                        'IOR': 'ior',
                        'Normal': 'normal',
                    }

                    for input_name, channel_id in input_checks.items():
                        if input_name in node.inputs:
                            inp = node.inputs[input_name]
                            if inp.is_linked:
                                channel_ids.add(channel_id)
                    break

        # Update channel enables
        for ch in props.channel_enables:
            ch.enabled = ch.channel_id in channel_ids

        self.report({'INFO'}, f"检测到 {len(channel_ids)} 个通道")
        return {'FINISHED'}
