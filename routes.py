import os
import re
import time
import subprocess
import zipfile
from io import BytesIO
from flask import Blueprint, render_template, request, redirect, url_for, flash, jsonify, make_response, current_app
from flask_login import login_user, logout_user, login_required, current_user
from werkzeug.utils import secure_filename

from models import User, db
from utils import (
    check_navigation_file_exists, doy_to_date, read_and_modify_o_file_header,
    download_and_process_ftp_file, generate_config_file, format_file_size
)

# 创建蓝图
routes_bp = Blueprint('routes', __name__)

@routes_bp.route('/')
@login_required
def home():
    """主页 - 现代化仪表板"""
    user_folder = os.path.join(current_app.config['UPLOAD_FOLDER'], str(current_user.id))
    gnss_folders = []
    
    # 统计信息
    stats = {
        'total_tasks': 0,
        'completed_tasks': 0,
        'pending_tasks': 0,
        'failed_tasks': 0
    }
    
    if os.path.exists(user_folder):
        for folder_name in os.listdir(user_folder):
            folder_path = os.path.join(user_folder, folder_name)
            if os.path.isdir(folder_path):
                # 统计文件夹中的文件数量
                file_count = len([f for f in os.listdir(folder_path) if os.path.isfile(os.path.join(folder_path, f))])
                
                # 检查各种文件状态
                nav_exists = False
                config_exists = False
                xtr_exists = False
                log_exists = False
                
                try:
                    # 检查导航文件
                    match = re.match(r'^([a-zA-Z]{4})([0-9]{4})\.([0-9]{2})$', folder_name)
                    if match:
                        numbers = match.group(2)
                        year_short = match.group(3)
                        nav_filename = f"brdc{numbers}.{year_short}n"
                        nav_exists = check_navigation_file_exists(folder_path, nav_filename)
                    
                    # 检查配置文件
                    config_filename = f"{current_user.username}{folder_name}.cfg"
                    config_exists = os.path.exists(os.path.join(folder_path, config_filename))
                    
                    # 检查XTR文件（完成状态）
                    xtr_filename = f"{current_user.username}{folder_name}.xtr"
                    xtr_exists = os.path.exists(os.path.join(folder_path, xtr_filename))
                    
                    # 检查LOG文件（处理中状态）
                    log_filename = f"{current_user.username}{folder_name}.log"
                    log_exists = os.path.exists(os.path.join(folder_path, log_filename))
                    
                except Exception as e:
                    print(f"ERROR: 检查文件状态失败 - {e}")
                
                # 确定任务状态
                if xtr_exists:
                    task_status = 'completed'
                    stats['completed_tasks'] += 1
                elif log_exists:
                    task_status = 'processing'
                    stats['pending_tasks'] += 1
                elif config_exists and nav_exists:
                    task_status = 'ready'
                    stats['pending_tasks'] += 1
                elif nav_exists:
                    task_status = 'partial'
                    stats['pending_tasks'] += 1
                else:
                    task_status = 'incomplete'
                    stats['pending_tasks'] += 1
                
                stats['total_tasks'] += 1
                
                # 获取文件创建时间
                try:
                    create_time = os.path.getctime(folder_path)
                    create_time_str = time.strftime('%Y-%m-%d %H:%M:%S', time.localtime(create_time))
                except:
                    create_time_str = '-'
                
                gnss_folders.append({
                    'name': folder_name,
                    'file_count': file_count,
                    'nav_exists': nav_exists,
                    'config_exists': config_exists,
                    'xtr_exists': xtr_exists,
                    'log_exists': log_exists,
                    'task_status': task_status,
                    'create_time': create_time_str,
                    'obs_file_exists': True,  # 如果文件夹存在，说明有观测文件
                })

    # 按文件夹名称排序
    gnss_folders.sort(key=lambda x: x['name'])
    
    return render_template('index.html', gnss_folders=gnss_folders, stats=stats)

@routes_bp.route('/dashboard')
@login_required
def dashboard():
    """仪表板概览页面"""
    return redirect(url_for('routes.home'))

@routes_bp.route('/tasks')
@login_required
def tasks():
    """任务管理页面"""
    return redirect(url_for('routes.home'))

@routes_bp.route('/api/search_tasks')
@login_required
def search_tasks():
    """搜索任务API"""
    query = request.args.get('q', '').lower()
    user_folder = os.path.join(current_app.config['UPLOAD_FOLDER'], str(current_user.id))
    results = []
    
    if os.path.exists(user_folder) and query:
        for folder_name in os.listdir(user_folder):
            if query in folder_name.lower():
                folder_path = os.path.join(user_folder, folder_name)
                if os.path.isdir(folder_path):
                    results.append({
                        'name': folder_name,
                        'url': url_for('routes.home') + f'#{folder_name}'
                    })
    
    return jsonify(results)

@routes_bp.route('/api/task_stats')
@login_required
def task_stats():
    """获取任务统计信息API"""
    user_folder = os.path.join(current_app.config['UPLOAD_FOLDER'], str(current_user.id))
    stats = {
        'total': 0,
        'completed': 0,
        'processing': 0,
        'pending': 0,
        'failed': 0
    }
    
    if os.path.exists(user_folder):
        for folder_name in os.listdir(user_folder):
            folder_path = os.path.join(user_folder, folder_name)
            if os.path.isdir(folder_path):
                stats['total'] += 1
                
                # 检查XTR文件（完成）
                xtr_filename = f"{current_user.username}{folder_name}.xtr"
                if os.path.exists(os.path.join(folder_path, xtr_filename)):
                    stats['completed'] += 1
                else:
                    # 检查LOG文件（处理中）
                    log_filename = f"{current_user.username}{folder_name}.log"
                    if os.path.exists(os.path.join(folder_path, log_filename)):
                        stats['processing'] += 1
                    else:
                        stats['pending'] += 1
    
    return jsonify(stats)

@routes_bp.route('/api/batch_delete', methods=['POST'])
@login_required
def batch_delete():
    """批量删除任务"""
    try:
        data = request.get_json()
        folder_names = data.get('folders', [])
        
        if not folder_names:
            return jsonify(success=False, message='未选择要删除的任务'), 400
        
        deleted_count = 0
        user_folder = os.path.join(current_app.config['UPLOAD_FOLDER'], str(current_user.id))
        
        for folder_name in folder_names:
            folder_path = os.path.join(user_folder, folder_name)
            if os.path.exists(folder_path) and os.path.isdir(folder_path):
                try:
                    import shutil
                    shutil.rmtree(folder_path)
                    deleted_count += 1
                    print(f"已删除文件夹: {folder_path}")
                except Exception as e:
                    print(f"删除文件夹失败: {folder_path} - {e}")
        
        return jsonify(
            success=True, 
            message=f'成功删除 {deleted_count} 个任务',
            deleted_count=deleted_count
        )
        
    except Exception as e:
        print(f"ERROR: 批量删除异常: {e}")
        return jsonify(success=False, message=f'删除失败: {str(e)}'), 500

@routes_bp.route('/api/batch_process', methods=['POST'])
@login_required
def batch_process():
    """批量处理任务"""
    try:
        data = request.get_json()
        folder_names = data.get('folders', [])
        
        if not folder_names:
            return jsonify(success=False, message='未选择要处理的任务'), 400
        
        results = []
        for folder_name in folder_names:
            # 这里可以调用单个任务的处理逻辑
            # 暂时返回模拟结果
            results.append({
                'folder': folder_name,
                'status': 'queued',
                'message': '已加入处理队列'
            })
        
        return jsonify(
            success=True,
            message=f'已将 {len(folder_names)} 个任务加入处理队列',
            results=results
        )
        
    except Exception as e:
        print(f"ERROR: 批量处理异常: {e}")
        return jsonify(success=False, message=f'批量处理失败: {str(e)}'), 500

@routes_bp.route('/upload', methods=['POST'])
@login_required
def upload_file():
    """优化的文件上传处理"""
    start_time = time.time()
    
    try:
        # 1. 快速验证请求
        if 'file' not in request.files:
            return jsonify(success=False, message='没有文件部分'), 400
        
        file = request.files['file']
        if file.filename == '':
            return jsonify(success=False, message='未选择文件'), 400
        
        # 2. 预先验证文件名（避免无效文件的后续处理）
        filename_pattern = re.compile(r'^[a-zA-Z]{4}[0-9]{4}\.[0-9]{2}o$')
        if not filename_pattern.match(file.filename):
            return jsonify(success=False, message='文件名格式不正确！必须为：四个字母+四个数字+.+两个数字+o'), 400
        
        # 3. 准备文件路径（使用更安全的文件名处理）
        filename = secure_filename(file.filename)
        file_basename = filename[:-1] if filename.endswith('o') else os.path.splitext(filename)[0]
        file_specific_folder = os.path.join(current_app.config['UPLOAD_FOLDER'], str(current_user.id), file_basename)
        file_path = os.path.join(file_specific_folder, filename)
        
        # 4. 快速检查文件是否已存在
        if os.path.exists(file_path):
            return jsonify(success=False, message='文件已存在，请重命名后再上传。'), 409
        
        # 5. 确保目录存在
        try:
            os.makedirs(file_specific_folder, exist_ok=True)
        except OSError as e:
            print(f"ERROR: 创建目录失败: {e}")
            return jsonify(success=False, message='创建存储目录失败'), 500
        
        # 6. 保存文件
        try:
            file.save(file_path)
        except Exception as e:
            print(f"ERROR: 文件保存失败: {e}")
            # 清理可能创建的空目录
            try:
                if os.path.exists(file_specific_folder) and not os.listdir(file_specific_folder):
                    os.rmdir(file_specific_folder)
            except:
                pass
            return jsonify(success=False, message='文件保存失败'), 500
        
        # 7. 记录处理时间
        process_time = time.time() - start_time
        print(f"INFO: 文件上传成功: {filename}, 处理时间: {process_time:.2f}秒")
        
        return jsonify(
            success=True, 
            message=f'文件上传成功！处理时间: {process_time:.1f}秒',
            folder_name=file_basename
        )
        
    except Exception as e:
        print(f"ERROR: 上传处理异常: {e}")
        return jsonify(success=False, message='服务器内部错误'), 500

@routes_bp.route('/get_folder_files/<folder_name>')
@login_required
def get_folder_files(folder_name):
    """获取指定文件夹中的所有文件"""
    try:
        folder_path = os.path.join(current_app.config['UPLOAD_FOLDER'], str(current_user.id), folder_name)
        
        if not os.path.exists(folder_path):
            return jsonify(success=False, message='文件夹不存在'), 404
        
        files = []
        for filename in os.listdir(folder_path):
            file_path = os.path.join(folder_path, filename)
            if os.path.isfile(file_path):
                file_size = os.path.getsize(file_path)
                file_modified = os.path.getmtime(file_path)
                files.append({
                    'name': filename,
                    'size': file_size,
                    'size_formatted': format_file_size(file_size),
                    'modified': time.strftime('%Y-%m-%d %H:%M:%S', time.localtime(file_modified))
                })
        
        # 按文件名排序
        files.sort(key=lambda x: x['name'])
        
        return jsonify(success=True, files=files)
        
    except Exception as e:
        return jsonify(success=False, message=str(e)), 500

@routes_bp.route('/check_nav_file/<folder_name>')
@login_required
def check_nav_file(folder_name):
    """检查指定文件夹中是否存在导航文件"""
    try:
        # 解析文件夹名称以获取导航文件名
        match = re.match(r'^([a-zA-Z]{4})([0-9]{4})\.([0-9]{2})$', folder_name)
        if not match:
            return jsonify(exists=False, message="无法解析文件夹名称")
        
        numbers = match.group(2)
        year_short = match.group(3)
        nav_filename = f"brdc{numbers}.{year_short}n"
        
        folder_path = os.path.join(current_app.config['UPLOAD_FOLDER'], str(current_user.id), folder_name)
        exists = check_navigation_file_exists(folder_path, nav_filename)
        
        return jsonify(exists=exists, nav_filename=nav_filename)
        
    except Exception as e:
        return jsonify(exists=False, message=str(e))

@routes_bp.route('/download_folder/<folder_name>')
@login_required
def download_folder(folder_name):
    """下载整个文件夹的所有文件，打包成ZIP"""
    folder_path = os.path.join(current_app.config['UPLOAD_FOLDER'], str(current_user.id), folder_name)
    
    if not os.path.exists(folder_path):
        return jsonify(success=False, message='文件夹不存在'), 404
    
    # 创建内存中的ZIP文件
    memory_file = BytesIO()
    with zipfile.ZipFile(memory_file, 'w', zipfile.ZIP_DEFLATED) as zip_file:
        for root, dirs, files in os.walk(folder_path):
            for file in files:
                file_path = os.path.join(root, file)
                # 使用相对路径添加到ZIP中
                arcname = os.path.relpath(file_path, folder_path)
                zip_file.write(file_path, arcname)
    
    memory_file.seek(0)
    
    # 创建响应
    response = make_response(memory_file.read())
    response.headers['Content-Type'] = 'application/zip'
    response.headers['Content-Disposition'] = f'attachment; filename={folder_name}.zip'
    
    return response

@routes_bp.route('/download_selected_files', methods=['POST'])
@login_required
def download_selected_files():
    """下载用户选择的文件，打包成ZIP"""
    try:
        data = request.get_json()
        folder_name = data.get('folder_name')
        selected_files = data.get('files', [])
        
        if not folder_name or not selected_files:
            return jsonify(success=False, message='参数缺失'), 400
        
        folder_path = os.path.join(current_app.config['UPLOAD_FOLDER'], str(current_user.id), folder_name)
        
        if not os.path.exists(folder_path):
            return jsonify(success=False, message='文件夹不存在'), 404
        
        # 创建内存中的ZIP文件
        memory_file = BytesIO()
        with zipfile.ZipFile(memory_file, 'w', zipfile.ZIP_DEFLATED) as zip_file:
            for filename in selected_files:
                file_path = os.path.join(folder_path, filename)
                if os.path.exists(file_path) and os.path.isfile(file_path):
                    zip_file.write(file_path, filename)
        
        memory_file.seek(0)
        
        # 创建响应
        response = make_response(memory_file.read())
        response.headers['Content-Type'] = 'application/zip'
        response.headers['Content-Disposition'] = f'attachment; filename={folder_name}_selected.zip'
        
        return response
        
    except Exception as e:
        return jsonify(success=False, message=str(e)), 500

@routes_bp.route('/run_process', methods=['POST'])
@login_required
def run_process():
    """获取星历文件"""
    try:
        data = request.get_json()
        if not data:
            return jsonify(success=False, message="错误：未收到JSON数据。"), 400
            
        folder_name = data.get('folder_name')
        if not folder_name:
            return jsonify(success=False, message="错误：未提供文件夹名称。"), 400

        folder_name = folder_name.strip()
        
        # 验证文件夹是否存在
        folder_path = os.path.join(current_app.config['UPLOAD_FOLDER'], str(current_user.id), folder_name)
        if not os.path.exists(folder_path):
            return jsonify(success=False, message=f"错误：文件夹 '{folder_name}' 不存在。"), 400

        # 解析文件夹名称
        match = re.match(r'^([a-zA-Z]{4})([0-9]{4})\.([0-9]{2})$', folder_name)
        if not match:
            return jsonify(success=False, message=f"错误：无法解析文件夹名称 '{folder_name}'。期望格式：4个字母+4个数字+点+2个数字（如：test1670.25）"), 400
        
        site_code = match.group(1)
        numbers = match.group(2)
        year_short = match.group(3)
        
        # 解析年积日
        if len(numbers) == 4:
            potential_doy1 = numbers[1:]  # "670"
            potential_doy2 = numbers[:3]  # "167"
            
            doy = None
            if 1 <= int(potential_doy2) <= 366:
                doy = potential_doy2
            elif 1 <= int(potential_doy1) <= 366:
                doy = potential_doy1
            else:
                return jsonify(success=False, message=f"错误：无法从数字 '{numbers}' 中解析出有效的年积日（1-366）。"), 400
        else:
            return jsonify(success=False, message=f"错误：数字部分长度不正确，期望4位，实际{len(numbers)}位。"), 400
        
        year = f"20{year_short}"
        
        print(f"DEBUG: 解析结果 - 站点: {site_code}, 年积日: {doy}, 年份: {year}")

        # 构建文件名和URL
        nav_filename = f"BRDC00GOP_R_{year}{doy}0000_01D_MN.rnx.gz"
        target_filename = f"brdc{numbers}.{year_short}n"
        ftp_url = f"ftp://ftp.pecny.cz/LDC/orbits_brd/gop3/{year}/{nav_filename}"
        
        print(f"DEBUG: FTP URL: {ftp_url}")
        print(f"DEBUG: 目标文件名: {target_filename}")

        # 下载和处理文件
        success, message = download_and_process_ftp_file(
            ftp_url, 
            folder_path, 
            target_filename=target_filename,
            decompress=True,
            delete_original_after_decompress=True
        )

        return jsonify(success=success, message=message)
        
    except Exception as e:
        print(f"ERROR: run_process异常: {e}")
        return jsonify(success=False, message=f"服务器内部错误: {str(e)}"), 500

@routes_bp.route('/generate_config', methods=['POST'])
@login_required
def generate_config():
    """生成配置文件"""
    try:
        data = request.get_json()
        if not data:
            return jsonify(success=False, message="错误：未收到JSON数据。"), 400
            
        folder_name = data.get('folder_name')
        config_params = data.get('config', {})
        
        if not folder_name:
            return jsonify(success=False, message="错误：缺少文件夹名称。"), 400

        folder_name = folder_name.strip()
        
        # 验证文件夹是否存在
        folder_path = os.path.join(current_app.config['UPLOAD_FOLDER'], str(current_user.id), folder_name)
        if not os.path.exists(folder_path):
            return jsonify(success=False, message=f"错误：文件夹 '{folder_name}' 不存在。"), 400

        # 检查是否存在导航文件
        try:
            match = re.match(r'^([a-zA-Z]{4})([0-9]{4})\.([0-9]{2})$', folder_name)
            if not match:
                return jsonify(success=False, message="错误：无法解析文件夹名称。"), 400
            
            numbers = match.group(2)
            year_short = match.group(3)
            nav_filename = f"brdc{numbers}.{year_short}n"
            
            if not check_navigation_file_exists(folder_path, nav_filename):
                return jsonify(success=False, message="错误：请先获取星历文件！"), 400
        except:
            return jsonify(success=False, message="错误：检查导航文件时发生错误。"), 400

        # 修改O文件的MARKER NAME
        o_filename = f"{folder_name}o"
        o_file_path = os.path.join(folder_path, o_filename)
        
        if os.path.exists(o_file_path):
            site_code = folder_name[:4].upper()
            modify_success, modify_message = read_and_modify_o_file_header(o_file_path, site_code)
            
            if not modify_success:
                print(f"WARNING: 修改O文件MARKER NAME失败: {modify_message}")
            else:
                print(f"INFO: {modify_message}")

        # 生成配置文件内容
        try:
            print(f"DEBUG: 开始生成配置文件，文件夹路径: {folder_path}")
            config_content = generate_config_file(folder_name, config_params, current_user.username, folder_path)
        except ValueError as e:
            return jsonify(success=False, message=f"错误：{str(e)}"), 400

        # 保存配置文件
        config_filename = f"{current_user.username}{folder_name}.cfg"
        config_file_path = os.path.join(folder_path, config_filename)

        try:
            with open(config_file_path, 'w', encoding='utf-8', newline='\n') as f:
                f.write(config_content)
            
            print(f"DEBUG: 配置文件已生成: {config_file_path}")
            return jsonify(success=True, message=f"配置文件 '{config_filename}' 生成成功！观测间隔已自动识别。")
            
        except Exception as e:
            print(f"ERROR: 保存配置文件失败: {e}")
            return jsonify(success=False, message=f"保存配置文件失败：{str(e)}"), 500
        
    except Exception as e:
        print(f"ERROR: generate_config异常: {e}")
        return jsonify(success=False, message=f"服务器内部错误: {str(e)}"), 500

@routes_bp.route('/run_anubis', methods=['POST'])
@login_required
def run_anubis():
    """运行Anubis处理"""
    try:
        data = request.get_json()
        if not data:
            return jsonify(success=False, message="错误：未收到JSON数据。"), 400
            
        folder_name = data.get('folder_name')
        if not folder_name:
            return jsonify(success=False, message="错误：未提供文件夹名称。"), 400

        folder_name = folder_name.strip()
        
        # 验证文件夹是否存在
        folder_path = os.path.join(current_app.config['UPLOAD_FOLDER'], str(current_user.id), folder_name)
        if not os.path.exists(folder_path):
            return jsonify(success=False, message=f"错误：文件夹 '{folder_name}' 不存在。"), 400

        # 检查配置文件是否存在
        config_filename = f"{current_user.username}{folder_name}.cfg"
        config_file_path = os.path.join(folder_path, config_filename)
        if not os.path.exists(config_file_path):
            return jsonify(success=False, message="错误：请先生成配置文件！"), 400

        # 构建相对路径
        relative_config_path = os.path.join("uploads", str(current_user.id), folder_name, config_filename)
        
        try:
            # 构建命令
            cmd = f"./anubis -x {relative_config_path}"
            print(f"DEBUG: 执行命令: {cmd}")
            
            # 执行命令（同步执行，增加超时时间）
            result = subprocess.run(cmd, shell=True, capture_output=True, text=True, timeout=900)  # 15分钟超时
            
            print(f"DEBUG: 返回码: {result.returncode}")
            print(f"DEBUG: 标准输出: {result.stdout}")
            print(f"DEBUG: 标准错误: {result.stderr}")
            
            # 检查是否生成了xtr文件
            xtr_filename = f"{current_user.username}{folder_name}.xtr"
            xtr_file_path = os.path.join(folder_path, xtr_filename)
            
            if os.path.exists(xtr_file_path):
                # 删除log文件
                log_filename = f"{current_user.username}{folder_name}.log"
                log_file_path = os.path.join(folder_path, log_filename)
                if os.path.exists(log_file_path):
                    os.remove(log_file_path)
                    print(f"DEBUG: 已删除log文件: {log_file_path}")
                
                return jsonify(success=True, message="Anubis处理完成！XTR文件已生成。")
            else:
                # 检查返回码，提供更详细的错误信息
                if result.returncode == 6:
                    return jsonify(success=False, message="处理失败：配置文件或数据文件可能有问题，请检查文件格式。")
                elif result.returncode != 0:
                    error_msg = result.stderr.strip() if result.stderr.strip() else "未知错误"
                    return jsonify(success=False, message=f"处理失败（返回码：{result.returncode}）：{error_msg}")
                else:
                    return jsonify(success=False, message="处理完成但未生成XTR文件，请检查数据质量。")
                
        except subprocess.TimeoutExpired:
            return jsonify(success=False, message="处理超时（超过15分钟），请检查数据文件大小或稍后重试。")
        except Exception as e:
            print(f"ERROR: 执行Anubis命令异常: {e}")
            return jsonify(success=False, message=f"执行命令失败：{str(e)}")
        
    except Exception as e:
        print(f"ERROR: run_anubis异常: {e}")
        return jsonify(success=False, message=f"服务器内部错误: {str(e)}"), 500

@routes_bp.route('/check_processing_status/<folder_name>')
@login_required
def check_processing_status(folder_name):
    """检查处理状态"""
    try:
        folder_path = os.path.join(current_app.config['UPLOAD_FOLDER'], str(current_user.id), folder_name)
        
        if not os.path.exists(folder_path):
            return jsonify(success=False, message='文件夹不存在'), 404
        
        # 检查XTR文件是否存在
        xtr_filename = f"{current_user.username}{folder_name}.xtr"
        xtr_file_path = os.path.join(folder_path, xtr_filename)
        
        if os.path.exists(xtr_file_path):
            return jsonify(success=True, status='completed', message='处理已完成，XTR文件已生成')
        
        # 检查LOG文件是否存在（表示正在处理）
        log_filename = f"{current_user.username}{folder_name}.log"
        log_file_path = os.path.join(folder_path, log_filename)
        
        if os.path.exists(log_file_path):
            return jsonify(success=True, status='processing', message='正在处理中...')
        
        return jsonify(success=True, status='not_started', message='尚未开始处理')
        
    except Exception as e:
        return jsonify(success=False, message=str(e)), 500

@routes_bp.route('/run_plotting', methods=['POST'])
@login_required
def run_plotting():
    """运行一键绘图功能"""
    try:
        data = request.get_json()
        if not data:
            return jsonify(success=False, message="错误：未收到JSON数据。"), 400
            
        folder_name = data.get('folder_name')
        if not folder_name:
            return jsonify(success=False, message="错误：未提供文件夹名称。"), 400

        folder_name = folder_name.strip()
        
        # 验证文件夹是否存在
        folder_path = os.path.join(current_app.config['UPLOAD_FOLDER'], str(current_user.id), folder_name)
        if not os.path.exists(folder_path):
            return jsonify(success=False, message=f"错误：文件夹 '{folder_name}' 不存在。"), 400

        # 检查XTR文件是否存在
        xtr_filename = f"{current_user.username}{folder_name}.xtr"
        xtr_file_path = os.path.join(folder_path, xtr_filename)
        if not os.path.exists(xtr_file_path):
            return jsonify(success=False, message="错误：请先运行Anubis处理生成XTR文件！"), 400

        # 构建绝对路径
        xtr_absolute_path = os.path.abspath(xtr_file_path)
        
        try:
            # 获取虚拟环境Python路径
            venv_python = os.path.join(os.getcwd(), '.venv', 'bin', 'python')
            if not os.path.exists(venv_python):
                return jsonify(success=False, message="错误：找不到虚拟环境Python。"), 500
            
            # 构建命令 - 切换到pic目录执行
            pic_dir = os.path.join(os.getcwd(), 'pic')
            togother_script = os.path.join(pic_dir, 'togother.py')
            
            if not os.path.exists(togother_script):
                return jsonify(success=False, message="错误：找不到绘图脚本。"), 500
            
            # 构建命令
            cmd = f'"{venv_python}" "{togother_script}" "{xtr_absolute_path}"'
            print(f"DEBUG: 执行绘图命令: {cmd}")
            
            # 执行命令（在pic目录下执行）
            result = subprocess.run(cmd, shell=True, capture_output=True, text=True, 
                                  timeout=300, cwd=pic_dir)
            
            print(f"DEBUG: 绘图返回码: {result.returncode}")
            print(f"DEBUG: 绘图标准输出: {result.stdout}")
            print(f"DEBUG: 绘图标准错误: {result.stderr}")
            
            if result.returncode == 0:
                # 检查是否生成了图片文件
                image_extensions = ['.png', '.jpg', '.jpeg', '.svg']
                generated_images = []
                
                for file in os.listdir(folder_path):
                    if any(file.lower().endswith(ext) for ext in image_extensions):
                        generated_images.append(file)
                
                if generated_images:
                    return jsonify(success=True, 
                                 message=f"绘图完成！生成了 {len(generated_images)} 张图片。",
                                 images=generated_images)
                else:
                    return jsonify(success=True, message="绘图脚本执行完成，但未检测到新生成的图片。")
            else:
                error_msg = result.stderr if result.stderr else "未知错误"
                return jsonify(success=False, message=f"绘图失败：{error_msg}")
                
        except subprocess.TimeoutExpired:
            return jsonify(success=False, message="绘图超时（超过5分钟），请检查数据文件大小。")
        except Exception as e:
            print(f"ERROR: 执行绘图命令异常: {e}")
            return jsonify(success=False, message=f"执行绘图命令失败：{str(e)}")
        
    except Exception as e:
        print(f"ERROR: run_plotting异常: {e}")
        return jsonify(success=False, message=f"服务器内部错误: {str(e)}"), 500

@routes_bp.route('/analysis')
@routes_bp.route('/analysis/<folder_filter>')
@login_required
def analysis(folder_filter=None):
    """结果分析页面，支持按文件夹过滤"""
    try:
        user_folder = os.path.join(current_app.config['UPLOAD_FOLDER'], str(current_user.id))
        analysis_data = []
        
        if os.path.exists(user_folder):
            folders_to_check = [folder_filter] if folder_filter else os.listdir(user_folder)
            
            for folder_name in folders_to_check:
                if folder_filter and folder_name != folder_filter:
                    continue
                    
                folder_path = os.path.join(user_folder, folder_name)
                if os.path.isdir(folder_path):
                    # 查找图片文件
                    images = []
                    image_extensions = ['.png', '.jpg', '.jpeg', '.gif', '.bmp', '.svg']
                    
                    for filename in os.listdir(folder_path):
                        file_path = os.path.join(folder_path, filename)
                        if os.path.isfile(file_path):
                            _, ext = os.path.splitext(filename.lower())
                            if ext in image_extensions:
                                display_name = generate_image_display_name(filename)
                                images.append({
                                    'filename': filename,
                                    'display_name': display_name,
                                    'file_path': file_path
                                })
                    
                    # 即使没有图片也添加到数据中
                    images.sort(key=lambda x: x['filename'])
                    analysis_data.append({
                        'folder_name': folder_name,
                        'images': images
                    })
        
        analysis_data.sort(key=lambda x: x['folder_name'])
        
        return render_template('analysis.html', 
                             analysis_data=analysis_data, 
                             folder_filter=folder_filter)
        
    except Exception as e:
        print(f"ERROR: 分析页面加载失败: {e}")
        return render_template('analysis.html', analysis_data=[], folder_filter=folder_filter)

@routes_bp.route('/serve_image/<folder_name>/<path:filename>')
@login_required
def serve_image(folder_name, filename):
    """提供图片文件服务"""
    try:
        # URL解码文件名
        import urllib.parse
        filename = urllib.parse.unquote(filename)
        folder_name = urllib.parse.unquote(folder_name)
        
        print(f"DEBUG: 解码后的文件名: {filename}")
        print(f"DEBUG: 解码后的文件夹名: {folder_name}")
        
        # 安全检查：确保文件名安全（但保留中文字符）
        # 只移除危险的路径字符，保留中文
        dangerous_chars = ['..', '/', '\\', ':', '*', '?', '"', '<', '>', '|']
        for char in dangerous_chars:
            if char in filename or char in folder_name:
                return jsonify(success=False, message='文件名包含非法字符'), 400
        
        # 构建文件路径
        user_folder = os.path.join(current_app.config['UPLOAD_FOLDER'], str(current_user.id))
        file_path = os.path.join(user_folder, folder_name, filename)
        
        print(f"DEBUG: 尝试加载图片 {file_path}")
        
        # 检查文件是否存在且在用户目录内
        if not os.path.exists(file_path):
            print(f"ERROR: 文件不存在 {file_path}")
            # 列出目录中的所有文件用于调试
            try:
                folder_path = os.path.join(user_folder, folder_name)
                if os.path.exists(folder_path):
                    files = os.listdir(folder_path)
                    print(f"DEBUG: 目录中的文件: {files}")
            except:
                pass
            return jsonify(success=False, message='文件不存在'), 404
        
        # 安全检查：确保文件在用户目录内
        if not os.path.abspath(file_path).startswith(os.path.abspath(user_folder)):
            print(f"ERROR: 访问被拒绝 {file_path}")
            return jsonify(success=False, message='访问被拒绝'), 403
        
        # 检查是否为图片文件
        image_extensions = ['.png', '.jpg', '.jpeg', '.gif', '.bmp', '.svg', '.webp', '.tiff']
        _, ext = os.path.splitext(filename.lower())
        if ext not in image_extensions:
            print(f"ERROR: 不是图片文件 {filename}")
            return jsonify(success=False, message='不是有效的图片文件'), 400
        
        print(f"DEBUG: 成功加载图片 {file_path}")
        
        # 发送文件
        from flask import send_file
        return send_file(file_path)
        
    except Exception as e:
        print(f"ERROR: 图片服务失败: {e}")
        import traceback
        traceback.print_exc()
        return jsonify(success=False, message='图片加载失败'), 500

def generate_image_display_name(filename):
    """生成友好的图片显示名称 - 直接使用文件名"""
    # 移除文件扩展名，直接返回文件名作为显示名称
    name_without_ext = os.path.splitext(filename)[0]
    return name_without_ext

@routes_bp.route('/debug_images/<folder_name>')
@login_required
def debug_images(folder_name):
    """调试图片文件列表"""
    try:
        user_folder = os.path.join(current_app.config['UPLOAD_FOLDER'], str(current_user.id))
        folder_path = os.path.join(user_folder, folder_name)
        
        if not os.path.exists(folder_path):
            return jsonify(error="文件夹不存在")
        
        files = []
        for filename in os.listdir(folder_path):
            file_path = os.path.join(folder_path, filename)
            if os.path.isfile(file_path):
                files.append({
                    'filename': filename,
                    'encoded': urllib.parse.quote(filename),
                    'size': os.path.getsize(file_path),
                    'ext': os.path.splitext(filename)[1]
                })
        
        return jsonify(files=files)
        
    except Exception as e:
        return jsonify(error=str(e))

# 用户认证路由
@routes_bp.route('/login', methods=['GET', 'POST'])
def login():
    if request.method == 'POST':
        username = request.form['username']
        password = request.form['password']
        user = User.query.filter_by(username=username).first()
        if user and user.password == password:
            login_user(user)
            return redirect(url_for('routes.home'))
        flash('用户名或密码错误')
    return render_template('login.html')

@routes_bp.route('/register', methods=['GET', 'POST'])
def register():
    if request.method == 'POST':
        username = request.form['username']
        password = request.form['password']
        existing_user = User.query.filter_by(username=username).first()
        if existing_user:
            flash('用户名已存在！')
            return redirect(url_for('routes.register'))
        new_user = User(username=username, password=password)
        db.session.add(new_user)
        db.session.commit()
        flash('注册成功，请登录！')
        return redirect(url_for('routes.login'))
    return render_template('register.html')

@routes_bp.route('/logout')
@login_required
def logout():
    logout_user()
    return redirect(url_for('routes.login'))

@routes_bp.route('/static/style.css')
def serve_css():
    from flask import send_from_directory
    response = make_response(send_from_directory('static', 'style.css'))
    response.headers['Cache-Control'] = 'no-store, no-cache, must-revalidate, max-age=0'
    return response
