import matplotlib.pyplot as plt
import matplotlib.font_manager as fm
import matplotlib.dates as mdates
from matplotlib.ticker import MaxNLocator # 导入用于设置整数刻度的模块
import numpy as np
import os
from collections import defaultdict
from datetime import datetime

# ==============================================================================
# --- 用户配置区 ---
# 请在这里直接修改您的输入文件路径和输出文件夹名称
# ==============================================================================

# 1. 输入的报告文件路径
INPUT_FILE_PATH = r"test01test1670.25.xtr" # 请确保这个文件包含您提供的数据

# 2. 输出图表保存的文件夹名称
OUTPUT_DIRECTORY = "DOP卫星数图表输出"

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

def parse_dop_nsat_data(file_path):
    """
    解析ANUBIS报告文件，提取POSGNS部分的数据。
    """
    if not os.path.exists(file_path):
        print(f"错误：输入文件 '{file_path}' 不存在。")
        return None

    parsed_data = defaultdict(lambda: defaultdict(list))
    
    try:
        with open(file_path, 'r', encoding='utf-8') as f:
            start_parsing = False
            for line in f:
                if '#====== Estimated values (v.9)' in line:
                    start_parsing = True
                    continue
                if not start_parsing:
                    continue
                if '#====== Observation types (v.9)' in line:
                    print("\n信息: 已到达 #====== Observation types 数据块，文件读取结束。")
                    break
                
                if line.strip().startswith('POS'):
                    parts = line.split()
                    try:
                        system = parts[0][3:]
                        time_str = parts[1] + " " + parts[2]
                        time_obj = datetime.strptime(time_str, '%Y-%m-%d %H:%M:%S')
                        
                        gdop = float(parts[9])
                        pdop = float(parts[10])
                        hdop = float(parts[11])
                        vdop = float(parts[12])
                        nsat = int(parts[14])
                        
                        parsed_data[system]['time'].append(time_obj)
                        parsed_data[system]['gdop'].append(gdop)
                        parsed_data[system]['pdop'].append(pdop)
                        parsed_data[system]['hdop'].append(hdop)
                        parsed_data[system]['vdop'].append(vdop)
                        parsed_data[system]['nsat'].append(nsat)

                    except (ValueError, IndexError):
                        continue
    except Exception as e:
        print(f"解析文件时发生错误: {e}")
        return None
        
    return parsed_data

def generate_dop_nsat_plots(data, output_dir, base_filename):
    """根据解析的数据，为每个卫星系统生成DOP和NSAT图表"""
    if not data:
        print("解析完成，但未找到任何有效的POS数据用于绘图。")
        return

    os.makedirs(output_dir, exist_ok=True)
    print(f"图表将保存到文件夹: '{output_dir}'")

    for system, records in data.items():
        if not records['time']:
            continue
            
        fig, (ax1, ax2) = plt.subplots(2, 1, figsize=(10, 7), sharex=True)
        
        # --- 绘制上半部分：DOP值 ---
        ax1.plot(records['time'], records['gdop'], color='black', label='GDOP')
        ax1.plot(records['time'], records['pdop'], color='red', label='PDOP')
        ax1.plot(records['time'], records['hdop'], color='lime', label='HDOP')
        ax1.plot(records['time'], records['vdop'], color='blue', label='VDOP')
        
        ax1.set_ylabel('DOP', fontsize=12)
        # --- 修改1：调整图例位置以适应无标题的布局 ---
        ax1.legend(loc='upper center', bbox_to_anchor=(0.5, 1.1), ncol=4, frameon=False)
        ax1.grid(True, linestyle='--', alpha=0.6)
        # --- 修改2：移除顶部的独立标题 ---
        # ax1.set_title(...) # 此行已删除

        # --- 绘制下半部分：卫星数量 ---
        ax2.plot(records['time'], records['nsat'], color='black', label='NSAT')
        ax2.set_ylabel('NSAT', fontsize=12)
        ax2.legend(loc='upper left')
        ax2.grid(True, linestyle='--', alpha=0.6)
        # --- 修改3：设置Y轴刻度为整数 ---
        ax2.yaxis.set_major_locator(MaxNLocator(integer=True))
        
        # --- 格式化共享的X轴 (现在是唯一的图名) ---
        ax2.set_xlabel(f'TIME (h) - {system}', fontsize=12)
        ax2.xaxis.set_major_formatter(mdates.DateFormatter('%H:%M'))
        fig.autofmt_xdate()

        plt.tight_layout()
        
        # --- 保存图像 ---
        output_filename = f"DOP_NSAT_{system}.png"
        full_output_path = os.path.join(output_dir, output_filename)
        
        plt.savefig(full_output_path, dpi=150)
        print(f"图表已成功保存: '{full_output_path}'")
        plt.close(fig)

if __name__ == '__main__':
    find_chinese_font()
    parsed_data = parse_dop_nsat_data(INPUT_FILE_PATH)
    if parsed_data:
        base_name = os.path.splitext(os.path.basename(INPUT_FILE_PATH))[0]
        generate_dop_nsat_plots(parsed_data, OUTPUT_DIRECTORY, base_name)
