import matplotlib.pyplot as plt
import matplotlib.font_manager as fm
import numpy as np
import os
from collections import OrderedDict

# ==============================================================================
# --- 用户配置区 ---
# 请在这里直接修改您的输入文件路径和输出文件夹名称
# ==============================================================================

# 1. 输入的报告文件路径
INPUT_FILE_PATH = r"test01test1670.25.xtr"

# 2. 输出图表保存的文件夹名称
OUTPUT_DIRECTORY = "多路径图表输出"

# ==============================================================================
# --- 脚本主代码 (通常无需修改以下部分) ---
# ==============================================================================

def find_chinese_font():
    """查找并设置支持中文的字体"""
    import matplotlib.font_manager as fm
    
    # 按优先级尝试中文字体
    chinese_fonts = [
        'WenQuanYi Zen Hei',
        'WenQuanYi Micro Hei', 
        'Noto Sans CJK SC',
        'SimHei',
        'Microsoft YaHei'
    ]
    
    available_fonts = [f.name for f in fm.fontManager.ttflist]
    
    for font in chinese_fonts:
        if font in available_fonts:
            plt.rcParams['font.sans-serif'] = [font, 'DejaVu Sans', 'sans-serif']
            plt.rcParams['axes.unicode_minus'] = False
            print(f"中文字体已设置为: {font}")
            return
    
    # 如果没找到中文字体，使用默认
    plt.rcParams['font.sans-serif'] = ['DejaVu Sans', 'sans-serif']
    plt.rcParams['axes.unicode_minus'] = False
    print("未找到中文字体，使用默认字体")

def parse_multipath_data(file_path):
    """
    解析ANUBIS报告文件，专门提取#GNSSUM部分的多路径数据。
    """
    if not os.path.exists(file_path):
        print(f"错误：输入文件 '{file_path}' 不存在。")
        return None

    # 使用有序字典保持GPS, GAL, GLO, BDS的顺序
    multipath_data = OrderedDict()
    gnssum_markers = ["=GPSSUM", "=GALSUM", "=GLOSUM", "=BDSSUM"]
    
    try:
        with open(file_path, 'r', encoding='utf-8') as f:
            for line in f:
                for marker in gnssum_markers:
                    if line.startswith(marker):
                        parts = line.split()
                        system_name = marker.replace("=", "").replace("SUM", "") # 提取系统名
                        
                        # 多路径值通常是最后8个字段
                        if len(parts) >= 8:
                            mp_values_str = parts[-8:]
                            mp_values_float = []
                            for val in mp_values_str:
                                try:
                                    # 将-替换为NaN（Not a Number），这样绘图时会自动忽略
                                    mp_values_float.append(float(val))
                                except ValueError:
                                    mp_values_float.append(np.nan)
                            
                            multipath_data[system_name] = mp_values_float
                        break # 找到匹配的marker后，处理下一行
                        
    except Exception as e:
        print(f"解析文件时发生错误: {e}")
        return None
        
    return multipath_data

def generate_multipath_plot(data, output_dir, base_filename):
    """根据解析的多路径数据，生成分组柱状图"""
    if not data:
        print("解析完成，但未找到任何有效的多路径数据用于绘图。")
        return

    os.makedirs(output_dir, exist_ok=True)
    print(f"\n图表将保存到文件夹: '{output_dir}'")

    systems = list(data.keys())
    mp_labels = ['mp1', 'mp2', 'mp3', 'mpx', 'mp5', 'mp6', 'mp7', 'mp8']
    
    x = np.arange(len(systems))  # 系统分组的x轴位置
    num_mp_types = len(mp_labels)
    total_width = 0.8  # 每个系统分组的总宽度
    single_bar_width = total_width / num_mp_types
    
    fig, ax = plt.subplots(figsize=(14, 8))

    # 为每种mp类型（mp1, mp2...）绘制一组柱
    for i, mp_label in enumerate(mp_labels):
        # 提取当前mp类型在所有系统中的值
        values = [data[system][i] for system in systems]
        
        # 计算每个柱的偏移量
        offset = (i - num_mp_types / 2) * single_bar_width + single_bar_width / 2
        
        # 只绘制有有效值的柱
        if not all(np.isnan(v) for v in values):
            ax.bar(x + offset, values, width=single_bar_width, label=mp_label)

    # 设置图表标题和标签
    ax.set_title('各GNSS系统码多路径RMS值', fontsize=16, pad=20)
    ax.set_ylabel('多路径 RMS [cm]', fontsize=12)
    ax.set_xlabel('卫星系统', fontsize=12)
    
    # 设置x轴刻度和标签
    ax.set_xticks(x)
    ax.set_xticklabels(systems)
    
    ax.legend(title="多路径类型")
    ax.grid(axis='y', linestyle='--', alpha=0.7)
    
    fig.tight_layout()
    
    # 构建完整输出路径并保存
    output_filename = f"多路径rms_multipath.png"
    full_output_path = os.path.join(output_dir, output_filename)
    
    plt.savefig(full_output_path, dpi=150)
    print(f"多路径图表已成功保存: '{full_output_path}'")
    plt.close(fig)

if __name__ == '__main__':
    find_chinese_font()
    parsed_data = parse_multipath_data(INPUT_FILE_PATH)
    if parsed_data:
        base_name = os.path.splitext(os.path.basename(INPUT_FILE_PATH))[0]
        generate_multipath_plot(parsed_data, OUTPUT_DIRECTORY, base_name)
