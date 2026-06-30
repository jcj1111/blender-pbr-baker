"""图像处理工具"""
import bpy
import os

def create_bake_image(name, width, height, color_space='sRGB', float_buffer=False):
    """创建烘焙目标图像"""
    if name in bpy.data.images:
        bpy.data.images.remove(bpy.data.images[name])
    
    image = bpy.data.images.new(
        name=name,
        width=width,
        height=height,
        alpha=True,
        float_buffer=float_buffer,
    )
    
    image.colorspace_settings.name = color_space
    return image

def save_image(image, filepath, file_format='PNG', color_depth=8):
    """保存图像到文件"""
    directory = os.path.dirname(filepath)
    if directory and not os.path.exists(directory):
        os.makedirs(directory)
    
    image.filepath_raw = filepath
    image.file_format = file_format
    
    image.save_render(filepath)
    return filepath

def get_image_statistics(image):
    """获取图像统计信息"""
    if not image or not image.has_data:
        return None
    
    pixels = image.pixels[:]
    total_pixels = len(pixels) // 4
    
    # Calculate average color
    r_sum = sum(pixels[0::4])
    g_sum = sum(pixels[1::4])
    b_sum = sum(pixels[2::4])
    a_sum = sum(pixels[3::4])
    
    return {
        'width': image.size[0],
        'height': image.size[1],
        'total_pixels': total_pixels,
        'avg_color': (r_sum / total_pixels, g_sum / total_pixels, b_sum / total_pixels),
        'avg_alpha': a_sum / total_pixels,
        'is_mostly_black': (r_sum + g_sum + b_sum) / (total_pixels * 3) < 0.01,
        'is_mostly_white': (r_sum + g_sum + b_sum) / (total_pixels * 3) > 0.99,
    }

def compare_images(image_a, image_b):
    """比较两张图像的差异"""
    if not image_a or not image_b:
        return None
    
    if image_a.size != image_b.size:
        return {'error': '尺寸不匹配'}
    
    pixels_a = image_a.pixels[:]
    pixels_b = image_b.pixels[:]
    
    total = len(pixels_a)
    diff_sum = sum(abs(a - b) for a, b in zip(pixels_a, pixels_b))
    avg_diff = diff_sum / total
    
    return {
        'average_difference': avg_diff,
        'similarity': 1.0 - avg_diff,
        'match_percentage': (1.0 - avg_diff) * 100,
    }
