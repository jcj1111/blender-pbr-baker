"""Ucupaint 兼容性模块

处理与 Ucupaint 纹理绘制插件的兼容，确保能够正确烘焙 Ucupaint 管理的材质。

Ucupaint 使用组节点系统，每个通道（Diffuse、Metallic、Roughness 等）
都有对应的组节点输出。我们需要从这些输出中提取特定通道进行烘焙。
"""
import bpy


# PBR 烘焙通道 -> Ucupaint 组节点输出名称映射
# 注意：Ucupaint 的通道名称是动态的，用户可以自定义
# 这里提供的是常见的默认名称，实际使用时需要动态匹配
UCUPAINT_CHANNEL_MAP = {
    'base_color': ['Diffuse', 'Base Color', 'Color', 'Albedo'],
    'metallic': ['Metallic', 'Metal'],
    'roughness': ['Roughness', 'Rough'],
    'normal': ['Normal', 'Bump'],
    'emission': ['Emission', 'Emissive', 'Glow'],
    'alpha': ['Alpha', 'Opacity', 'Transparency'],
    'ao': ['AO', 'Ambient Occlusion', 'Occlusion'],
    'height': ['Height', 'Displacement', 'Displace'],
    'clearcoat': ['Clearcoat', 'Clear Coat'],
    'clearcoat_roughness': ['Clearcoat Roughness', 'Clear Coat Roughness', 'Clearcoat Glossiness'],
    'anisotropic': ['Anisotropic', 'Aniso'],
    'anisotropic_direction': ['Anisotropic Rotation', 'Anisotropic Direction', 'Aniso Rotation'],
    'sss_weight': ['Subsurface', 'SSS', 'Subsurface Weight'],
    'subsurface': ['Subsurface', 'SSS', 'Subsurface Weight', 'SSS Weight'],
    'refraction': ['Transmission', 'Refraction'],
    'ior': ['IOR', 'Index of Refraction'],
    'specular': ['Specular', 'Spec'],
    'diffuse': ['Diffuse', 'Diffuse Color'],
    'glossiness': ['Glossiness', 'Gloss'],
}


def is_ucupaint_material(material):
    """检测材质是否由 Ucupaint 管理"""
    if not material or not material.node_tree:
        return False
    
    for node in material.node_tree.nodes:
        if node.type == 'GROUP' and node.node_tree:
            if hasattr(node.node_tree, 'yp') and hasattr(node.node_tree.yp, 'is_ypaint_node'):
                if node.node_tree.yp.is_ypaint_node:
                    return True
    
    return False


def get_ucupaint_node(material):
    """获取材质中的 Ucupaint 组节点"""
    if not material or not material.node_tree:
        return None
    
    for node in material.node_tree.nodes:
        if node.type == 'GROUP' and node.node_tree:
            if hasattr(node.node_tree, 'yp') and hasattr(node.node_tree.yp, 'is_ypaint_node'):
                if node.node_tree.yp.is_ypaint_node:
                    return node
    
    return None


def get_ucupaint_channels(material):
    """获取 Ucupaint 材质中定义的通道"""
    yp_node = get_ucupaint_node(material)
    if not yp_node or not yp_node.node_tree:
        return []
    
    channels = []
    yp = yp_node.node_tree.yp
    
    if hasattr(yp, 'channels'):
        for i, channel in enumerate(yp.channels):
            channels.append({
                'name': channel.name,
                'type': getattr(channel, 'type', 'RGB'),
                'index': i,
            })
    
    return channels


def create_ucupaint_extraction_material(source_material, channel):
    """为 Ucupaint 材质创建提取材质
    
    从 Ucupaint 组节点的输出中提取特定通道，
    通过 Emission 节点输出以便烘焙。
    
    Args:
        source_material: 源材质（Ucupaint 管理的材质）
        channel: BakeChannel 枚举值
        
    Returns:
        tuple: (temp_material, cleanup_callback)
    """
    from .channels import BakeChannel
    
    yp_node = get_ucupaint_node(source_material)
    if not yp_node:
        return source_material, lambda: None
    
    # 创建临时材质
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
            return source_material, lambda: None
        
        if channel.cycles_bake_type == 'AO':
            diffuse_node = nodes.new('ShaderNodeBsdfDiffuse')
            diffuse_node.inputs['Color'].default_value = (1, 1, 1, 1)
            links.new(diffuse_node.outputs['BSDF'], output_node.inputs['Surface'])
            return temp_mat, lambda: None
        
        # 其他原生类型（ROUGHNESS, DIFFUSE）：返回源材质
        if source_material and source_material.node_tree:
            return source_material, lambda: None
    
    # 创建 Emission 节点作为输出
    emit_node = nodes.new('ShaderNodeEmission')
    emit_node.location = (0, 0)
    links.new(emit_node.outputs['Emission'], output_node.inputs['Surface'])
    
    # 查找 Ucupaint 组节点对应的输出
    target_output_name = UCUPAINT_CHANNEL_MAP.get(channel.id)
    
    connected = False
    if target_output_name:
        # 尝试精确匹配
        if target_output_name in yp_node.outputs:
            links.new(yp_node.outputs[target_output_name], emit_node.inputs['Color'])
            connected = True
        else:
            # 尝试模糊匹配（大小写不敏感）
            target_lower = target_output_name.lower()
            for out in yp_node.outputs:
                if target_lower in out.name.lower():
                    links.new(out, emit_node.inputs['Color'])
                    connected = True
                    break
    
    # 如果没找到对应通道，使用组的第一个输出
    if not connected and yp_node.outputs:
        links.new(yp_node.outputs[0], emit_node.inputs['Color'])
    
    return temp_mat, lambda: None


def setup_ucupaint_for_bake(material, image):
    """设置 Ucupaint 材质进行烘焙
    
    在材质中创建并选中 Image Texture 节点作为烘焙目标。
    
    Args:
        material: 目标材质
        image: 目标图像
        
    Returns:
        bpy.types.ShaderNodeTexImage: 创建的 Image Texture 节点
    """
    if not material or not material.node_tree:
        return None
    
    nodes = material.node_tree.nodes
    
    # 查找或创建 Image Texture 节点
    image_node = None
    for node in nodes:
        if node.type == 'TEX_IMAGE' and node.image == image:
            image_node = node
            break
    
    if not image_node:
        image_node = nodes.new('ShaderNodeTexImage')
        image_node.location = (200, -200)
    
    image_node.image = image
    
    # 取消所有节点选择，然后只选择这个图像节点
    for node in nodes:
        node.select = False
    image_node.select = True
    
    nodes.active = image_node
    
    return image_node
