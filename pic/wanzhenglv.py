import matplotlib.pyplot as plt
import matplotlib.font_manager as fm
import numpy as np
import os
import re
from collections import defaultdict

# ==============================================================================
# --- 用户配置区 ---
# ==============================================================================
INPUT_FILE_PATH = r"test01test1670.25.xtr"
OUTPUT_DIRECTORY = "完整率输出"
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

def parse_anubis_report(file_path):
    """
    解析ANUBIS报告文件，从'#====== Summary statistics (v.9)'开始，
    到'#SKYxxx'结束。
    """
    if not os.path.exists(file_path):
        print(f"错误：输入文件 '{file_path}' 不存在。")
        return None

    parsed_data = defaultdict(list)
    
    try:
        with open(file_path, 'r', encoding='utf-8') as f:
            start_parsing = False
            in_gnsxxx_block = False
            for line_num, line in enumerate(f, 1):
                if '#====== Summary statistics (v.9)' in line:
                    start_parsing = True
                    continue
                
                if not start_parsing: continue

                # ==================================================
                # --- 优化：根据您的建议，在这里增加停止条件 ---
                if line.startswith('#SKYxxx'):
                    print("\n信息: 已到达 #SKYxxx 数据块，文件读取结束。")
                    break # 停止读取文件
                # --- 优化结束 ---
                # ==================================================

                if line.startswith('#GNSxxx'):
                    in_gnsxxx_block = True
                    continue
                if not in_gnsxxx_block: continue

                if line.startswith('='):
                    parts = line.split()
                    try:
                        full_signal_name = parts[0].replace("=", "")
                        system = full_signal_name[:3]
                        
                        match = re.search(r'\d', full_signal_name)
                        if match:
                            first_digit_index = match.start()
                            signal_code = full_signal_name[first_digit_index - 1:]
                        else:
                            signal_code = full_signal_name[3:]
                        
                        nsat = int(parts[3])
                        ratio_all = float(parts[6])
                        ratio_gt10 = float(parts[9])
                        
                        parsed_data[system].append({
                            'code': signal_code,
                            'nsat': nsat,
                            'ratio_all': ratio_all,
                            'ratio_gt10': ratio_gt10
                        })
                    except (ValueError, IndexError):
                        print(f"警告: 跳过格式错误的行 {line_num}: {line.strip()}")
                        continue
    except Exception as e:
        print(f"解析文件时发生错误: {e}")
        return None
        
    return parsed_data

def generate_plots(data, output_dir, base_filename):
    """根据解析的数据，为每个卫星系统生成图表"""
    if not data or all(not v for v in data.values()):
        print("解析完成，但未找到任何有效的数据用于绘图。")
        return

    os.makedirs(output_dir, exist_ok=True)
    print(f"图表将保存到文件夹: '{output_dir}'")

    for system, records in data.items():
        if not records:
            continue
            
        labels = [r['code'] for r in records]
        ratio_all_vals = [r['ratio_all'] for r in records]
        ratio_gt10_vals = [r['ratio_gt10'] for r in records]
        nsat_vals = [r['nsat'] for r in records]

        x = np.arange(len(labels))
        width = 0.35

        fig, (ax1, ax2) = plt.subplots(2, 1, figsize=(12, 8), sharex=True, 
                                       gridspec_kw={'height_ratios': [3, 1]})
        
        ax1.bar(x - width/2, ratio_all_vals, width, label='数据完整率', color='red')
        ax1.bar(x + width/2, ratio_gt10_vals, width, label='数据完整率 (高度角>10°)', color='lime')
        ax1.set_ylabel('数据完整率', fontsize=12)
        ax1.set_title(f'卫星信号-数据完整率-Nsat ({system})', fontsize=16, pad=20)
        ax1.set_ylim(0, 110)
        ax1.set_yticks([0, 33, 66, 99])
        ax1.set_yticklabels(['0%', '33%', '66%', '99%'])
        ax1.legend(loc='upper left')
        ax1.grid(axis='y', linestyle='--', alpha=0.7)

        ax2.bar(x, nsat_vals, width*2, color='red', label='Nsat')
        ax2.set_ylabel('Nsat (颗)', fontsize=12)
        ax2.set_xlabel(f'卫星信号-{system}', fontsize=12, labelpad=10)
        ax2.grid(axis='y', linestyle='--', alpha=0.7)
        max_nsat = max(nsat_vals) if nsat_vals else 0
        ax2.set_yticks(np.arange(0, max_nsat + 4, 3))

        plt.xticks(x, labels, rotation=45, ha="right")
        fig.tight_layout()
        
        output_filename = f"数据完整率_{system}.png"
        full_output_path = os.path.join(output_dir, output_filename)
        
        plt.savefig(full_output_path, dpi=150)
        print(f"图表已成功保存: '{full_output_path}'")
        plt.close(fig)

if __name__ == '__main__':
    find_chinese_font()
    parsed_data = parse_anubis_report(INPUT_FILE_PATH)
    if parsed_data:
        base_name = os.path.splitext(os.path.basename(INPUT_FILE_PATH))[0]
        generate_plots(parsed_data, OUTPUT_DIRECTORY, base_name)
