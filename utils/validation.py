"""验证工具"""
import bpy
import bmesh

def check_uv_overlaps(obj):
    """检查对象的UV是否存在重叠"""
    if obj.type != 'MESH' or not obj.data.uv_layers:
        return False, "无UV数据"
    
    # Use bmesh for UV analysis
    bm = bmesh.new()
    bm.from_mesh(obj.data)
    
    uv_layer = bm.loops.layers.uv.active
    if not uv_layer:
        bm.free()
        return False, "无活动UV层"
    
    # Simple overlap detection using bounding boxes
    faces_data = []
    for face in bm.faces:
        uvs = [loop[uv_layer].uv for loop in face.loops]
        if uvs:
            min_u = min(uv[0] for uv in uvs)
            max_u = max(uv[0] for uv in uvs)
            min_v = min(uv[1] for uv in uvs)
            max_v = max(uv[1] for uv in uvs)
            faces_data.append((min_u, min_v, max_u, max_v))
    
    bm.free()
    
    # Check for overlaps (simplified - checks bounding box overlaps)
    overlap_count = 0
    for i in range(len(faces_data)):
        for j in range(i + 1, len(faces_data)):
            a = faces_data[i]
            b = faces_data[j]
            
            # Check AABB overlap
            if (a[0] < b[2] and a[2] > b[0] and 
                a[1] < b[3] and a[3] > b[1]):
                overlap_count += 1
    
    has_overlap = overlap_count > 0
    message = f"发现 {overlap_count} 个潜在UV重叠" if has_overlap else "UV无重叠"
    return has_overlap, message

def validate_material_nodes(material):
    """验证材质节点设置是否支持烘焙"""
    errors = []
    warnings = []
    
    if not material:
        errors.append("材质为空")
        return errors, warnings
    
    if not material.use_nodes:
        errors.append("材质未启用节点系统")
        return errors, warnings
    
    # Check for Principled BSDF
    has_principled = False
    has_output = False
    
    for node in material.node_tree.nodes:
        if node.type == 'BSDF_PRINCIPLED':
            has_principled = True
        if node.type == 'OUTPUT_MATERIAL':
            has_output = True
    
    if not has_output:
        errors.append("缺少Material Output节点")
    
    if not has_principled:
        warnings.append("未找到Principled BSDF节点，某些通道可能无法正确烘焙")
    
    # Check for unsupported nodes
    for node in material.node_tree.nodes:
        if node.type == 'GROUP' and node.node_tree:
            if node.node_tree.name.startswith("NodeGroup"):
                warnings.append(f"节点组 '{node.name}' 可能影响烘焙结果")
    
    return errors, warnings

def validate_bake_setup(context):
    """完整验证烘焙设置"""
    from ..core.validation import BakeValidator
    
    validator = BakeValidator()
    return validator.validate(context, context.scene.pbr_baker)
