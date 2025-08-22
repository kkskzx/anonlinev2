import numpy as np
import matplotlib.pyplot as plt
from matplotlib.colors import LinearSegmentedColormap
import matplotlib.cm as cm
import matplotlib.font_manager as fm
import platform
import os
import re

# 设置matplotlib不显示图形界面
plt.ioff()  # 关闭交互模式
import matplotlib
matplotlib.use('Agg')  # 使用非交互式后端

def extract_system_from_signal(signal_type):
    """
    从信号类型中提取系统代码
    自适应识别各种GNSS系统
    """
    if not signal_type:
        return None
    
    # 常见的GNSS系统前缀（按长度排序，避免误匹配）
    known_systems = ['QZSS', 'GPS', 'GAL', 'GLO', 'BDS', 'IRNSS', 'SBAS']
    
    for system in known_systems:
        if signal_type.startswith(system):
            return system
    
    # 如果没有匹配到已知系统，尝试提取前3-4个字符作为系统代码
    for length in [4, 3]:
        if len(signal_type) >= length:
            potential_system = signal_type[:length]
            if potential_system.isalpha():
                return potential_system
    
    return None

def detect_multipath_signals(file_path):
    """
    自动检测文件中包含的所有多路径信号类型
    
    参数:
    file_path (str): 输入文件的路径
    
    返回:
    dict: 包含检测到的信号类型的字典，格式为 {系统: [信号列表]}
    """
    signals = {}
    data_started = False
    
    try:
        with open(file_path, 'r') as file:
            for line in file:
                line = line.strip()
                
                if line.startswith("#====== Code multipath"):
                    data_started = True
                    continue
                
                if line.startswith("#====== Signal to noise ratio"):
                    break
                
                if data_started and not line.startswith("#") and not line.startswith("="):
                    if line and len(line.split()) > 0:
                        signal_type = line.split()[0].strip()
                        
                        # 检查是否是多路径信号（以M结尾的信号类型）
                        if 'M' in signal_type and len(signal_type) >= 4:
                            # 使用新的函数提取系统名称
                            system = extract_system_from_signal(signal_type)
                            
                            if system:
                                if system not in signals:
                                    signals[system] = []
                                if signal_type not in signals[system]:
                                    signals[system].append(signal_type)
    
    except Exception as e:
        print(f"检测多路径信号时出错: {e}")
        return {}
    
    return signals

def read_elevation_data(file_path, system):
    """
    读取指定系统的高度角数据
    """
    data_list = [[] for _ in range(61)]
    time_list = []
    
    found_gnsele = False
    start_collecting = False
    column_indices = {}
    target_prefix = f"{system}ELE"
    
    try:
        with open(file_path, 'r') as file:
            for line in file:
                line = line.strip()
                
                if start_collecting and not line:
                    break
                
                if line.startswith("#GNSELE"):
                    found_gnsele = True
                    parts = line.split()
                    
                    for i, col_name in enumerate(parts[3:]):
                        if col_name == "Mean":
                            column_indices[i] = 60
                        else:
                            try:
                                index = int(col_name[1:]) - 1
                                column_indices[i] = index
                            except ValueError:
                                pass
                    continue
                
                if found_gnsele and line.startswith(target_prefix):
                    start_collecting = True
                    parts = line.split()
                    
                    time_str = f"{parts[1]} {parts[2]}"
                    time_list.append(time_str)
                    
                    for i, value in enumerate(parts[3:]):
                        if i in column_indices:
                            row_index = column_indices[i]
                            
                            if value == "-":
                                data_list[row_index].append(None)
                            else:
                                try:
                                    data_list[row_index].append(int(value))
                                except ValueError:
                                    data_list[row_index].append(None)
    
    except Exception as e:
        print(f"解析{system}高度角数据时出错: {e}")
        return [], []
    
    return data_list, time_list

def read_azimuth_data(file_path, system):
    """
    读取指定系统的方位角数据
    """
    data_list = [[] for _ in range(61)]
    time_list = []
    
    found_gnsazi = False
    start_collecting = False
    column_indices = {}
    target_prefix = f"{system}AZI"
    
    try:
        with open(file_path, 'r') as file:
            for line in file:
                line = line.strip()
                
                if start_collecting and not line:
                    break
                
                if line.startswith("#GNSAZI"):
                    found_gnsazi = True
                    parts = line.split()
                    
                    for i, col_name in enumerate(parts[3:]):
                        if col_name == "Mean":
                            column_indices[i] = 60
                        else:
                            try:
                                index = int(col_name[1:]) - 1
                                column_indices[i] = index
                            except ValueError:
                                pass
                    continue
                
                if found_gnsazi and line.startswith(target_prefix):
                    start_collecting = True
                    parts = line.split()
                    
                    time_str = f"{parts[1]} {parts[2]}"
                    time_list.append(time_str)
                    
                    for i, value in enumerate(parts[3:]):
                        if i in column_indices:
                            row_index = column_indices[i]
                            
                            if value == "-":
                                data_list[row_index].append(None)
                            else:
                                try:
                                    data_list[row_index].append(int(value))
                                except ValueError:
                                    data_list[row_index].append(None)
    
    except Exception as e:
        print(f"解析{system}方位角数据时出错: {e}")
        return [], []
    
    return data_list, time_list

def read_multipath_data_by_signal(file_path, signal_type):
    """
    读取指定信号类型的多路径数据
    
    参数:
    file_path (str): 输入文件的路径
    signal_type (str): 信号类型，如 'GPSM1C', 'GALM5Q' 等
    
    返回:
    dict: 包含该信号多路径数据的字典
    """
    result = {
        'data': [[] for _ in range(61)],
        'time': []
    }
    data_started = False
    
    try:
        with open(file_path, 'r') as file:
            for line in file:
                line = line.strip()
                
                if line.startswith("#====== Code multipath"):
                    data_started = True
                    continue
                
                if line.startswith("#====== Signal to noise ratio"):
                    break
                
                if data_started:
                    if line.startswith("#"):
                        continue
                    
                    parts = line.split()
                    if not parts:
                        continue
                    
                    if parts[0].startswith("="):
                        continue
                    
                    data_type = parts[0].strip()
                    
                    # 只处理指定的信号类型
                    if data_type == signal_type:
                        date_time = f"{parts[1]} {parts[2]}"
                        result['time'].append(date_time)
                        
                        values = parts[3:]
                        
                        # 第一个值是均值（索引60）
                        if values[0] != "-":
                            result['data'][60].append(float(values[0]))
                        else:
                            result['data'][60].append(None)
                        
                        # 后续值是各卫星的数据（索引0-59）
                        for i, val in enumerate(values[1:], 0):
                            if i < 60:
                                if val != "-":
                                    result['data'][i].append(float(val))
                                else:
                                    result['data'][i].append(None)
        
        return result
    
    except Exception as e:
        print(f"处理{signal_type}多路径数据时发生错误: {e}")
        return None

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

def plot_polar_heatmap(azimuth_list, elevation_list, value_list, signal_name, save_path=None):
    """
    绘制极坐标热图并保存（不显示窗口）
    """
    # 设置中文字体 - 替换原来的硬编码设置
    find_chinese_font()
    
    azimuth = np.array(azimuth_list)
    elevation = np.array(elevation_list)
    values = np.array(value_list)
    
    r_resolution = 30
    theta_resolution = 36
    
    theta_edges = np.linspace(0, 2*np.pi, theta_resolution+1)
    r_edges = np.linspace(0, 90, r_resolution+1)
    
    grid_values = np.zeros((r_resolution, theta_resolution))
    grid_counts = np.zeros((r_resolution, theta_resolution))
    
    for az, el, val in zip(azimuth, elevation, values):
        if az is None or el is None or val is None:
            continue
            
        try:
            az_float = float(az)
            el_float = float(el)
            val_float = float(val)
        except (TypeError, ValueError):
            continue
            
        theta_rad = np.radians(az_float)
        
        theta_idx = np.searchsorted(theta_edges, theta_rad) - 1
        if theta_idx == theta_resolution:
            theta_idx = 0
        
        r_idx = np.searchsorted(r_edges, el_float) - 1
        if r_idx >= r_resolution:
            r_idx = r_resolution - 1
        
        grid_values[r_idx, theta_idx] += val_float
        grid_counts[r_idx, theta_idx] += 1
    
    with np.errstate(divide='ignore', invalid='ignore'):
        grid_avg = np.divide(grid_values, grid_counts)
        grid_avg[np.isnan(grid_avg)] = 0
    
    mask = grid_avg == 0
    
    fig, ax = plt.subplots(figsize=(10, 10), subplot_kw={'projection': 'polar'})
    
    theta = np.linspace(0, 2*np.pi, theta_resolution, endpoint=False)
    r = np.linspace(0, 90, r_resolution)
    
    theta_grid, r_grid = np.meshgrid(theta, r)
    r_display = 90 - r_grid
    
    colors = [(0, 0, 0.8), (0, 0.8, 1), (0, 1, 0.8), (0.8, 1, 0), (1, 0.8, 0), (0.8, 0, 0)]
    custom_cmap = LinearSegmentedColormap.from_list('custom_jet', colors, N=256)
    
    masked_data = np.ma.array(grid_avg, mask=mask)
    
    cax = ax.pcolormesh(theta, r_display, masked_data, cmap=custom_cmap, vmin=0, vmax=40)
    
    ax.set_thetagrids(np.arange(0, 360, 30), 
                      labels=['0°', '30°', '60°', '90°', '120°', '150°', '180°', 
                             '210°', '240°', '270°', '300°', '330°'])
    
    ax.set_rgrids([60, 30, 0], ['30°', '60°', '90°'])
    
    cbar = fig.colorbar(cax, ax=ax, pad=0.1, orientation='vertical')
    cbar.set_label(f'{signal_name}信号多路径值空间分布 (cm)')
    
    ax.grid(True, alpha=0.3, linestyle='--')
    ax.tick_params(axis='y', labelsize=8)
    
    plt.title(f'{signal_name}信号多路径值空间分布图', pad=20, fontsize=14)
    
    plt.tight_layout()
    
    # 只保存图片，不显示
    if save_path:
        plt.savefig(save_path, dpi=300, bbox_inches='tight')
        print(f"图像已保存至: {save_path}")
    else:
        print("警告: 未指定保存路径，图像将不会保存")
    
    # 关闭图形以释放内存
    plt.close(fig)

def merge_lists(list1, list2, list3):
    """
    合并三个二维列表，基于第二行字符串的匹配
    """
    values1, strings1 = list1[0], list1[1]
    values2, strings2 = list2[0], list2[1]
    values3, strings3 = list3[0], list3[1]
    
    string_to_index1 = {s: i for i, s in enumerate(strings1)}
    string_to_index2 = {s: i for i, s in enumerate(strings2)}
    string_to_index3 = {s: i for i, s in enumerate(strings3)}
    
    common_strings = set(strings1) & set(strings2) & set(strings3)
    
    row1 = []
    row2 = []
    row3 = []
    
    for string in common_strings:
        idx1 = string_to_index1[string]
        idx2 = string_to_index2[string]
        idx3 = string_to_index3[string]
        
        row1.append(values1[idx1])
        row2.append(values2[idx2])
        row3.append(values3[idx3])
    
    result = [row1, row2, row3]
    return result

def get_system_chinese_name(system_code):
    """
    自适应获取系统的中文名称
    """
    if not system_code:
        return system_code
    
    # 已知系统的中文名称映射
    known_systems = {
        'BDS': '北斗',
        'GPS': 'GPS', 
        'GLO': 'GLONASS',
        'GAL': 'Galileo',
        'QZSS': 'QZSS',
        'IRNSS': 'IRNSS',
        'SBAS': 'SBAS'
    }
    
    return known_systems.get(system_code, system_code)

def get_signal_chinese_name(signal_type):
    """
    自适应获取信号的中文描述名称
    根据信号类型的命名规律自动生成中文名称
    
    命名规律: [系统名]M[频段][信号代码]
    例如: GPSM1C -> GPS L1C, GALM5Q -> Galileo E5aQ
    """
    if not signal_type or len(signal_type) < 5:
        return signal_type
    
    # 提取系统名称
    if signal_type.startswith('GPS'):
        system_name = 'GPS'
        system_prefix = 'GPS'
        freq_prefix = 'L'
    elif signal_type.startswith('GAL'):
        system_name = 'Galileo'
        system_prefix = 'GAL'
        freq_prefix = 'E'
    elif signal_type.startswith('GLO'):
        system_name = 'GLONASS'
        system_prefix = 'GLO'
        freq_prefix = 'G'
    elif signal_type.startswith('BDS'):
        system_name = '北斗'
        system_prefix = 'BDS'
        freq_prefix = 'B'
    else:
        # 未知系统，返回原始名称
        return signal_type
    
    # 提取频段和信号代码部分
    # 格式: [系统]M[频段][信号代码]
    if signal_type.startswith(system_prefix + 'M'):
        remaining = signal_type[len(system_prefix) + 1:]  # 去掉系统名和M
        
        if len(remaining) >= 2:
            # 提取频段号（可能是1位或2位数字）
            freq_part = ''
            signal_code = ''
            
            for i, char in enumerate(remaining):
                if char.isdigit():
                    freq_part += char
                else:
                    signal_code = remaining[i:]
                    break
            
            if freq_part and signal_code:
                # 特殊处理某些频段的命名
                if system_prefix == 'GAL' and freq_part == '5':
                    freq_display = f"{freq_prefix}{freq_part}a"
                elif system_prefix == 'GAL' and freq_part == '7':
                    freq_display = f"{freq_prefix}5b"
                else:
                    freq_display = f"{freq_prefix}{freq_part}"
                
                return f"{system_name} {freq_display}{signal_code}"
    
    # 如果解析失败，返回原始名称
    return signal_type

def make_multipath_skyplot_for_signal(file_path, signal_type, beg, end, output_dir=None):
    """
    为指定信号类型生成多路径天空图
    
    参数:
    file_path (str): 文件路径
    signal_type (str): 信号类型，如 'GPSM1C', 'GALM5Q' 等
    beg (int): 开始卫星编号（从1开始）
    end (int): 结束卫星编号（最大50）
    output_dir (str): 输出目录（必须指定）
    
    返回:
    bool: 是否成功生成
    """
    try:
        # 使用新的函数从信号类型中提取系统名称
        system = extract_system_from_signal(signal_type)
        
        if not system:
            print(f"无法识别信号类型 {signal_type} 对应的系统")
            return False
        
        # 限制end的最大值为50（因为文件中最多只有x01-x50）
        end = min(end, 50)
        if beg < 1:
            beg = 1
        if end < beg:
            print(f"警告: 结束卫星编号{end}小于开始卫星编号{beg}")
            return False
            
        print(f"处理卫星范围: {beg} 到 {end}")
        
        # 读取数据
        ele_arr, ele_time = read_elevation_data(file_path, system)
        azi_arr, azi_time = read_azimuth_data(file_path, system)
        mult_data = read_multipath_data_by_signal(file_path, signal_type)
        
        # 检查多路径数据是否存在
        if not mult_data or not mult_data['data'][0]:
            print(f"警告: 未找到{signal_type}信号的多路径数据")
            return False
        
        # 检查数据是否为空
        if not ele_arr[0] or not azi_arr[0]:
            print(f"警告: {system}系统的高度角或方位角数据为空")
            return False
        
        # 合并数据 - 从索引beg-1开始（因为beg是从1开始计数的）
        start_idx = beg - 1  # 转换为0基索引
        merged_np = merge_lists([azi_arr[start_idx], azi_time], 
                               [ele_arr[start_idx], ele_time], 
                               [mult_data['data'][start_idx], mult_data['time']])
        
        # 处理后续卫星数据
        for sat_num in range(beg + 1, end + 1):
            i = sat_num - 1  # 转换为0基索引
            if (i < len(azi_arr) and i < len(ele_arr) and i < len(mult_data['data']) and
                azi_arr[i] and ele_arr[i] and mult_data['data'][i]):
                try:
                    merg = merge_lists([azi_arr[i], azi_time],
                                     [ele_arr[i], ele_time],
                                     [mult_data['data'][i], mult_data['time']])
                    if merg and len(merg) == 3 and len(merg[0]) > 0:  # 确保合并数据有效
                        merged_np = np.hstack((np.array(merged_np), np.array(merg)))
                except Exception as e:
                    print(f"警告: 处理卫星{sat_num}数据时出错: {e}")
                    continue
        # 检查是否有有效的合并数据
        if not hasattr(merged_np, 'shape') or merged_np.size == 0:
            print(f"警告: {signal_type}信号没有有效的合并数据")
            return False
        
        # 获取信号中文名称
        signal_name = get_signal_chinese_name(signal_type)
        
        # 设置保存路径（必须指定输出目录）
        if not output_dir:
            output_dir = "多路径天空图输出"  # 默认输出目录
        
        if not os.path.exists(output_dir):
            os.makedirs(output_dir)
        
        filename = f"{signal_name}多路径天空图.png"
        save_path = os.path.join(output_dir, filename)
        
        # 绘制图像
        plot_polar_heatmap(merged_np[0], merged_np[1], merged_np[2], signal_name, save_path)
        
        return True
        
    except Exception as e:
        print(f"处理{signal_type}信号时出错: {e}")
        return False

def process_all_multipath_signals(file_path, beg=1, end=30, output_dir=None):
    """
    处理文件中的所有多路径信号类型
    
    参数:
    file_path (str): 文件路径
    beg (int): 开始卫星编号
    end (int): 结束卫星编号
    output_dir (str): 输出目录（如果为None，则使用默认目录）
    """
    print(f"正在分析文件: {file_path}")
    
    # 设置默认输出目录
    if not output_dir:
        output_dir = "多路径天空图输出"
    
    # 检测所有多路径信号
    signals_dict = detect_multipath_signals(file_path)
    
    if not signals_dict:
        print("未检测到任何多路径信号数据")
        return
    
    total_signals = sum(len(signals) for signals in signals_dict.values())
    print(f"检测到 {total_signals} 种多路径信号:")
    
    for system, signals in signals_dict.items():
        system_name = get_system_chinese_name(system)
        print(f"  {system_name}系统: {', '.join(signals)}")
    
    print(f"\n开始生成天空图，将保存到目录: {output_dir}")
    
    # 为每种信号生成天空图
    success_count = 0
    total_count = 0
    
    for system, signals in signals_dict.items():
        system_name = get_system_chinese_name(system)
        for signal_type in signals:
            total_count += 1
            signal_name = get_signal_chinese_name(signal_type)
            print(f"\n正在处理 {signal_name} ({signal_type})...")
            
            if make_multipath_skyplot_for_signal(file_path, signal_type, beg, end, output_dir):
                success_count += 1
                print(f"{signal_name} 处理成功")
            else:
                print(f"{signal_name} 处理失败")
    
    print(f"\n处理完成! 成功生成 {success_count}/{total_count} 个信号的天空图")
    print(f"所有图片已保存到目录: {output_dir}")

# 使用示例
if __name__ == "__main__":
    # 处理单个文件，生成所有多路径信号的天空图
    file_path = r"test01test1670.25.xtr"
    output_directory = "多路径天空图输出"  # 输出目录
    
    process_all_multipath_signals(file_path, beg=1, end=50, output_dir=output_directory)
