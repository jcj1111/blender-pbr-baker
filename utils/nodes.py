"""节点操作工具"""
import bpy

def find_principled_bsdf(material):
    """在材质中查找Principled BSDF节点"""
    if material and material.node_tree:
        for node in material.node_tree.nodes:
            if node.type == 'BSDF_PRINCIPLED':
                return node
    return None

def find_output_material(material):
    """在材质中查找Material Output节点"""
    if material and material.node_tree:
        for node in material.node_tree.nodes:
            if node.type == 'OUTPUT_MATERIAL':
                return node
    return None

def create_temp_material(name, node_setup='white'):
    """创建临时烘焙材质"""
    mat = bpy.data.materials.new(name=f"_bake_temp_{name}")
    mat.use_nodes = True
    
    nodes = mat.node_tree.nodes
    links = mat.node_tree.links
    nodes.clear()
    
    output = nodes.new('ShaderNodeOutputMaterial')
    output.location = (400, 0)
    
    if node_setup == 'white':
        diffuse = nodes.new('ShaderNodeBsdfDiffuse')
        diffuse.inputs['Color'].default_value = (1, 1, 1, 1)
        diffuse.location = (0, 0)
        links.new(diffuse.outputs['BSDF'], output.inputs['Surface'])
    elif node_setup == 'emission':
        emission = nodes.new('ShaderNodeEmission')
        emission.inputs['Color'].default_value = (0, 0, 0, 1)
        emission.location = (0, 0)
        links.new(emission.outputs['Emission'], output.inputs['Surface'])
    
    return mat

def cleanup_temp_materials():
    """清理所有临时材质"""
    removed = 0
    for mat in list(bpy.data.materials):
        if mat.name.startswith("_bake_temp_"):
            bpy.data.materials.remove(mat)
            removed += 1
    return removed

def get_connected_nodes(node, direction='upstream', visited=None):
    """获取与节点相连的所有节点"""
    if visited is None:
        visited = set()
    
    if id(node) in visited:
        return visited
    
    visited.add(id(node))
    
    if direction in ('upstream', 'both'):
        for inp in node.inputs:
            for link in inp.links:
                from_node = link.from_node
                if id(from_node) not in visited:
                    get_connected_nodes(from_node, direction, visited)
    
    if direction in ('downstream', 'both'):
        for out in node.outputs:
            for link in out.links:
                to_node = link.to_node
                if id(to_node) not in visited:
                    get_connected_nodes(to_node, direction, visited)
    
    return visited

def detect_material_type(material):
    """自动检测材质类型"""
    if not material or not material.node_tree:
        return 'metallic_roughness'
    
    principled = find_principled_bsdf(material)
    if not principled:
        return 'metallic_roughness'
    
    # Check for special material properties
    has_sss = False
    has_clearcoat = False
    has_anisotropic = False
    has_transmission = False
    has_emission = False
    
    for inp in principled.inputs:
        if inp.name == 'Subsurface Weight' and (inp.is_linked or inp.default_value > 0):
            has_sss = True
        elif inp.name == 'Coat Weight' and (inp.is_linked or inp.default_value > 0):
            has_clearcoat = True
        elif inp.name == 'Anisotropic' and (inp.is_linked or inp.default_value > 0):
            has_anisotropic = True
        elif inp.name == 'Transmission Weight' and (inp.is_linked or inp.default_value > 0):
            has_transmission = True
        elif inp.name == 'Emission Color' and inp.is_linked:
            has_emission = True
    
    if has_sss:
        return 'sss'
    elif has_clearcoat:
        return 'clearcoat'
    elif has_anisotropic:
        return 'anisotropic'
    elif has_transmission:
        return 'transparent'
    elif has_emission:
        return 'emission'
    
    return 'metallic_roughness'
