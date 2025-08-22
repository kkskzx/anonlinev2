#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
ANUBIS数据分析主脚本
功能：一键生成DOP图表、多路径RMS图表、多路径天空图、数据完整率图表
使用方法：python togother.py xtr文件地址 [卫星开始编号] [卫星结束编号]
注意：python脚本和xtr文件可以在不同目录
"""

import sys
import os
import time
from pathlib import Path

# ==============================================================================
# --- 配置参数 ---
# ==============================================================================
# 多路径天空图卫星范围默认值（当未提供命令行参数时使用）
DEFAULT_SAT_BEGIN = 1      # 默认开始卫星编号
DEFAULT_SAT_END = 50       # 默认结束卫星编号
# ==============================================================================

def setup_script_path():
    """设置脚本路径，确保能导入其他模块"""
    script_dir = os.path.dirname(os.path.abspath(__file__))
    if script_dir not in sys.path:
        sys.path.insert(0, script_dir)
    return script_dir

def import_modules():
    """动态导入所需模块"""
    try:
        # DOP卫星数图表模块
        import dop
        
        # 多路径RMS图表模块  
        import duolujingrms
        
        # 多路径天空图模块
        import multtestplot
        
        # 数据完整率图表模块
        import wanzhenglv
        
        print("所有模块导入成功")
        return dop, duolujingrms, multtestplot, wanzhenglv
        
    except ImportError as e:
        print(f"模块导入失败: {e}")
        script_dir = os.path.dirname(os.path.abspath(__file__))
        print(f"请确保以下文件在脚本目录下 ({script_dir})：")
        print("  - dop.py")
        print("  - duolujingrms.py") 
        print("  - multtestplot.py")
        print("  - wanzhenglv.py")
        sys.exit(1)

def print_banner():
    """打印程序标题"""
    print("=" * 60)
    print("    ANUBIS数据分析工具 - 一键生成全部图表")
    print("=" * 60)
    print("使用方法:")
    print("   python anubis_analyzer.py <xtr文件路径>")
    print("   python anubis_analyzer.py <xtr文件路径> <开始卫星> <结束卫星>")
    print("示例:")
    print("   python anubis_analyzer.py test.xtr")
    print("   python anubis_analyzer.py test.xtr 1 30")
    print("=" * 60)

def validate_input_file(file_path):
    """验证输入文件"""
    if not os.path.exists(file_path):
        print(f"错误：文件 '{file_path}' 不存在")
        return False
        
    if not file_path.lower().endswith('.xtr'):
        print(f"警告：文件 '{file_path}' 不是.xtr文件")
        
    file_size = os.path.getsize(file_path) / (1024 * 1024)  # MB
    print(f"输入文件: {file_path}")
    print(f"文件大小: {file_size:.2f} MB")
    
    return True

def get_output_directory(file_path):
    """获取输出目录（xtr文件同目录）"""
    output_dir = os.path.dirname(os.path.abspath(file_path))
    if not output_dir:
        output_dir = os.getcwd()
    
    print(f"图片将直接保存到: {output_dir}")
    return output_dir

def generate_dop_charts(dop_module, file_path, output_dir):
    """生成DOP和卫星数图表"""
    print("\n正在生成DOP和卫星数图表...")
    try:
        dop_module.find_chinese_font()
        parsed_data = dop_module.parse_dop_nsat_data(file_path)
        
        if parsed_data:
            base_name = os.path.splitext(os.path.basename(file_path))[0]
            dop_module.generate_dop_nsat_plots(parsed_data, output_dir, base_name)
            print("DOP图表生成完成")
            return True
        else:
            print("DOP数据解析失败")
            return False
            
    except Exception as e:
        print(f"DOP图表生成出错: {e}")
        return False

def generate_multipath_rms_charts(multipath_module, file_path, output_dir):
    """生成多路径RMS图表"""
    print("\n正在生成多路径RMS图表...")
    try:
        multipath_module.find_chinese_font()
        parsed_data = multipath_module.parse_multipath_data(file_path)
        
        if parsed_data:
            base_name = os.path.splitext(os.path.basename(file_path))[0]
            multipath_module.generate_multipath_plot(parsed_data, output_dir, base_name)
            print("多路径RMS图表生成完成")
            return True
        else:
            print("多路径RMS数据解析失败")
            return False
            
    except Exception as e:
        print(f"多路径RMS图表生成出错: {e}")
        return False

def generate_multipath_sky_charts(skyplot_module, file_path, output_dir, sat_begin, sat_end):
    """生成多路径天空图"""
    print(f"\n正在生成多路径天空图... (卫星范围: {sat_begin}-{sat_end})")
    try:
        # 处理所有多路径信号，使用指定的卫星范围
        skyplot_module.process_all_multipath_signals(file_path, beg=sat_begin, end=sat_end, output_dir=output_dir)
        print("多路径天空图生成完成")
        return True
        
    except Exception as e:
        print(f"多路径天空图生成出错: {e}")
        return False

def generate_completeness_charts(completeness_module, file_path, output_dir):
    """生成数据完整率图表"""
    print("\n正在生成数据完整率图表...")
    try:
        completeness_module.find_chinese_font()
        parsed_data = completeness_module.parse_anubis_report(file_path)
        
        if parsed_data:
            base_name = os.path.splitext(os.path.basename(file_path))[0]
            completeness_module.generate_plots(parsed_data, output_dir, base_name)
            print("数据完整率图表生成完成")
            return True
        else:
            print("数据完整率数据解析失败")
            return False
            
    except Exception as e:
        print(f"数据完整率图表生成出错: {e}")
        return False

def count_generated_images(output_dir, start_time):
    """统计生成的图片数量"""
    image_extensions = ['.png', '.jpg', '.jpeg']
    image_count = 0
    
    for file in os.listdir(output_dir):
        file_path = os.path.join(output_dir, file)
        # 只统计生成时间在程序运行之后的图片
        if (os.path.isfile(file_path) and 
            any(file.lower().endswith(ext) for ext in image_extensions) and
            os.path.getmtime(file_path) >= start_time):
            image_count += 1
    
    return image_count

def main():
    """主函数"""
    print_banner()
    
    # 检查命令行参数
    if len(sys.argv) < 2 or len(sys.argv) > 4:
        print("使用方法错误！")
        print("正确用法:")
        print("   python anubis_analyzer.py <xtr文件路径>")
        print("   python anubis_analyzer.py <xtr文件路径> <开始卫星> <结束卫星>")
        print("示例:")
        print("   python anubis_analyzer.py C:\\data\\test01test1670.25.xtr")
        print("   python anubis_analyzer.py C:\\data\\test01test1670.25.xtr 1 30")
        print("注意: python脚本和xtr文件可以在不同目录")
        sys.exit(1)
    
    input_file = sys.argv[1]
    
    # 解析卫星范围参数
    if len(sys.argv) >= 4:
        try:
            sat_begin = int(sys.argv[2])
            sat_end = int(sys.argv[3])
            if sat_begin < 1 or sat_end < sat_begin or sat_end > 50:
                print("卫星编号范围错误！开始编号应>=1，结束编号应<=50且>=开始编号")
                sys.exit(1)
        except ValueError:
            print("卫星编号必须是整数！")
            sys.exit(1)
    else:
        sat_begin = DEFAULT_SAT_BEGIN
        sat_end = DEFAULT_SAT_END
    
    print(f"卫星范围: {sat_begin} - {sat_end}")
    
    # 设置脚本路径并导入模块
    script_dir = setup_script_path()
    dop_module, multipath_module, skyplot_module, completeness_module = import_modules()
    
    # 验证输入文件
    if not validate_input_file(input_file):
        sys.exit(1)
    
    # 获取输出目录（xtr文件同目录）
    output_dir = get_output_directory(input_file)
    
    # 记录开始时间
    start_time = time.time()
    
    print(f"脚本位置: {script_dir}")
    print(f"数据文件: {input_file}")
    print(f"输出位置: {output_dir}")
    
    # 生成各类图表
    results = {
        'DOP图表': generate_dop_charts(dop_module, input_file, output_dir),
        '多路径RMS图表': generate_multipath_rms_charts(multipath_module, input_file, output_dir),
        '多路径天空图': generate_multipath_sky_charts(skyplot_module, input_file, output_dir, sat_begin, sat_end),
        '数据完整率图表': generate_completeness_charts(completeness_module, input_file, output_dir)
    }
    
    # 计算耗时和生成的图片数量
    elapsed_time = time.time() - start_time
    image_count = count_generated_images(output_dir, start_time)
    
    # 输出结果汇总
    print("\n" + "=" * 60)
    print("生成结果汇总:")
    print("=" * 60)
    
    success_count = 0
    for chart_type, success in results.items():
        status = "成功" if success else "失败"
        print(f"  {chart_type:<12} {status}")
        if success:
            success_count += 1
    
    print(f"\n成功生成: {success_count}/4 类图表")
    print(f"图片数量: {image_count} 张")
    print(f"总耗时: {elapsed_time:.2f} 秒")
    print(f"所有图片已保存至: {output_dir}")
    
    if success_count == 4:
        print("\n所有图表生成完成！")
    elif success_count > 0:
        print(f"\n部分图表生成成功，请检查失败的图表类型")
    else:
        print(f"\n所有图表生成失败，请检查输入文件格式")
        sys.exit(1)

if __name__ == '__main__':
    main()
