import os
import re
import ftplib
import gzip
import shutil
from urllib.parse import urlparse
from datetime import datetime, timedelta

def get_observation_time_range(o_file_path: str) -> tuple:
    """
    从O文件中读取第一个和最后一个观测时间戳
    返回: (first_time, last_time) 格式为 "YYYY-MM-DD HH:MM:SS"
    """
    try:
        first_time = None
        last_time = None
        
        # 读取第一个时间戳（从头开始）
        with open(o_file_path, 'r', encoding='utf-8', errors='ignore') as f:
            header_end = False
            for line in f:
                if 'END OF HEADER' in line:
                    header_end = True
                    continue
                
                if header_end and line.startswith('>'):
                    try:
                        parts = line.strip().split()
                        if len(parts) >= 7:
                            year = int(parts[1])
                            month = int(parts[2])
                            day = int(parts[3])
                            hour = int(parts[4])
                            minute = int(parts[5])
                            second = float(parts[6])
                            
                            first_time = datetime(year, month, day, hour, minute, int(second))
                            first_time += timedelta(seconds=second - int(second))
                            break
                    except (ValueError, IndexError):
                        continue
        
        # 读取最后一个时间戳（从尾部开始）
        with open(o_file_path, 'r', encoding='utf-8', errors='ignore') as f:
            lines = f.readlines()
            
        # 从文件末尾向前查找最后一个历元行
        for line in reversed(lines):
            if line.startswith('>'):
                try:
                    parts = line.strip().split()
                    if len(parts) >= 7:
                        year = int(parts[1])
                        month = int(parts[2])
                        day = int(parts[3])
                        hour = int(parts[4])
                        minute = int(parts[5])
                        second = float(parts[6])
                        
                        last_time = datetime(year, month, day, hour, minute, int(second))
                        last_time += timedelta(seconds=second - int(second))
                        break
                except (ValueError, IndexError):
                    continue
        
        if first_time and last_time:
            first_time_str = first_time.strftime("%Y-%m-%d %H:%M:%S")
            last_time_str = last_time.strftime("%Y-%m-%d %H:%M:%S")
            print(f"DEBUG: 从O文件读取时间范围: {first_time_str} 到 {last_time_str}")
            return (first_time_str, last_time_str)
        else:
            print("WARNING: 无法从O文件读取时间戳，使用默认时间范围")
            return (None, None)
            
    except Exception as e:
        print(f"ERROR: 读取O文件时间范围失败: {e}")
        return (None, None)

def check_navigation_file_exists(folder_path: str, expected_nav_filename: str) -> bool:
    """
    检查文件夹中是否存在指定的导航文件
    """
    nav_file_path = os.path.join(folder_path, expected_nav_filename)
    return os.path.exists(nav_file_path)

def doy_to_date(year: int, doy: int) -> datetime:
    """
    将年积日转换为具体的日期
    """
    try:
        # 创建该年的第一天
        first_day = datetime(year, 1, 1)
        # 加上年积日-1天（因为第一天是1，不是0）
        target_date = first_day + timedelta(days=doy - 1)
        return target_date
    except Exception as e:
        print(f"ERROR: 日期转换失败 - {e}")
        return None

def read_and_modify_o_file_header(file_path: str, new_marker_name: str) -> (bool, str):
    """
    读取O文件头部，修改MARKER NAME，并保存
    RINEX格式：前60个字符是数据，第61-71个字符是"MARKER NAME"
    """
    try:
        # 读取文件内容
        with open(file_path, 'r', encoding='utf-8', errors='ignore') as f:
            lines = f.readlines()
        
        # 查找并修改MARKER NAME行
        modified = False
        for i, line in enumerate(lines):
            if 'MARKER NAME' in line:
                # RINEX格式：前60个字符是数据区域，后面是"MARKER NAME"
                # 将新的MARKER NAME左对齐（顶格），用空格填充到60个字符
                data_part = f"{new_marker_name:<60}"
                lines[i] = f"{data_part}MARKER NAME\n"
                modified = True
                break
        
        if not modified:
            return (False, "未找到MARKER NAME行")
        
        # 写回文件
        with open(file_path, 'w', encoding='utf-8') as f:
            f.writelines(lines)
        
        return (True, f"MARKER NAME已修改为: {new_marker_name}")
        
    except Exception as e:
        return (False, f"修改文件失败: {str(e)}")

def download_and_process_ftp_file(
    ftp_url: str,
    local_save_dir: str,
    target_filename: str = None,
    decompress: bool = True,
    delete_original_after_decompress: bool = True
) -> (bool, str):
    """
    从FTP URL下载文件，并可选择性地解压。
    新增功能：可以指定目标文件名，下载后重命名文件。
    """
    # 1. 解析 FTP URL
    try:
        parsed_url = urlparse(ftp_url)
        if parsed_url.scheme.lower() != 'ftp':
            return (False, f"错误: 无效的 FTP URL 协议: {parsed_url.scheme}")
        
        ftp_host = parsed_url.hostname
        remote_dir, filename = os.path.split(parsed_url.path)

        if not ftp_host or not filename:
            return (False, "错误: 无法从URL中解析主机名或文件名。")

    except Exception as e:
        return (False, f"错误: URL 解析失败 - {e}")

    # 2. 确保本地目录存在
    try:
        os.makedirs(local_save_dir, exist_ok=True)
    except OSError as e:
        return (False, f"错误: 创建本地目录失败 - {e}")

    # 3. 执行 FTP 下载操作
    ftp = None
    local_filepath = os.path.join(local_save_dir, filename)

    try:
        ftp = ftplib.FTP(ftp_host, timeout=60)
        ftp.login() # 匿名登录
        ftp.cwd(remote_dir)
        
        with open(local_filepath, 'wb') as local_file:
            ftp.retrbinary(f'RETR {filename}', local_file.write)
        
        # 4. 检查并执行解压操作
        if decompress and (filename.endswith('.gz') or filename.endswith('.Z')):
            # 如果指定了目标文件名，使用目标文件名，否则使用原始解压逻辑
            if target_filename:
                decompressed_filepath = os.path.join(local_save_dir, target_filename)
            else:
                decompressed_filepath = local_filepath[:-3] if filename.endswith('.gz') else local_filepath[:-2]

            try:
                with gzip.open(local_filepath, 'rb') as f_in:
                    with open(decompressed_filepath, 'wb') as f_out:
                        shutil.copyfileobj(f_in, f_out)

                if delete_original_after_decompress:
                    os.remove(local_filepath)
                
                return (True, f"文件下载并解压成功: {os.path.basename(decompressed_filepath)}")

            except Exception as e:
                return (False, f"错误: 解压失败 - {e}")
        
        # 如果不需要解压但指定了目标文件名，进行重命名
        elif target_filename:
            target_filepath = os.path.join(local_save_dir, target_filename)
            try:
                os.rename(local_filepath, target_filepath)
                return (True, f"文件下载并重命名成功: {target_filename}")
            except Exception as e:
                return (False, f"错误: 文件重命名失败 - {e}")
        
        return (True, f"文件下载成功: {filename}")

    except ftplib.all_errors as e:
        if os.path.exists(local_filepath): os.remove(local_filepath)
        return (False, f"错误: FTP 操作失败 - {e}。请检查文件是否存在或网络连接。")
    except Exception as e:
        if os.path.exists(local_filepath): os.remove(local_filepath)
        return (False, f"错误: 发生未知错误 - {e}")
    finally:
        if ftp:
            ftp.quit()

def get_observation_interval(o_file_path: str) -> float:
    """
    从O文件中自动识别观测间隔
    1. 优先从文件头的INTERVAL行读取
    2. 如果没有INTERVAL行，则计算前两个观测历元的时间差
    """
    try:
        with open(o_file_path, 'r', encoding='utf-8', errors='ignore') as f:
            lines = f.readlines()
        
        # 方法1：从文件头查找INTERVAL行
        header_end = False
        for line in lines:
            if 'INTERVAL' in line and not header_end:
                # INTERVAL行格式："    30.000                                                  INTERVAL"
                try:
                    interval_part = line[:60].strip()  # 前60个字符是数据部分
                    interval = float(interval_part)
                    print(f"DEBUG: 从INTERVAL行读取到观测间隔: {interval}秒")
                    return interval
                except ValueError:
                    print(f"WARNING: 无法解析INTERVAL行: {line.strip()}")
                    continue
            
            # 检查是否到达头部结束
            if 'END OF HEADER' in line:
                header_end = True
                break
        
        # 方法2：如果没有找到INTERVAL行，分析前两个历元的时间戳
        print("DEBUG: 未找到INTERVAL行，分析历元时间戳...")
        
        epoch_times = []
        for line in lines:
            # 查找历元行：以">"开头
            if line.startswith('>'):
                try:
                    # 解析历元行格式："> YYYY MM DD HH MM SS.SSSSSSS  F NN"
                    parts = line.strip().split()
                    if len(parts) >= 7:
                        year = int(parts[1])
                        month = int(parts[2])
                        day = int(parts[3])
                        hour = int(parts[4])
                        minute = int(parts[5])
                        second = float(parts[6])
                        
                        # 转换为datetime对象
                        epoch_time = datetime(year, month, day, hour, minute, int(second))
                        # 添加小数秒
                        epoch_time += timedelta(seconds=second - int(second))
                        
                        epoch_times.append(epoch_time)
                        
                        # 只需要前两个历元
                        if len(epoch_times) >= 2:
                            break
                            
                except (ValueError, IndexError) as e:
                    print(f"WARNING: 解析历元行失败: {line.strip()} - {e}")
                    continue
        
        # 计算时间差
        if len(epoch_times) >= 2:
            time_diff = epoch_times[1] - epoch_times[0]
            interval = time_diff.total_seconds()
            print(f"DEBUG: 从历元时间戳计算观测间隔: {interval}秒")
            print(f"DEBUG: 第一个历元: {epoch_times[0]}")
            print(f"DEBUG: 第二个历元: {epoch_times[1]}")
            return interval
        else:
            print("WARNING: 未找到足够的历元数据，使用默认间隔30秒")
            return 30.0
            
    except Exception as e:
        print(f"ERROR: 读取观测间隔失败: {e}")
        return 30.0  # 默认值

def generate_config_file(folder_name: str, config_params: dict, username: str, folder_path: str) -> str:
    """
    基于模板生成配置文件 (精进版)
    添加了正确的文件路径处理
    """
    # 从folder_name解析相关信息
    match = re.match(r'^([a-zA-Z]{4})([0-9]{4})\.([0-9]{2})$', folder_name)
    if not match:
        raise ValueError(f"无法解析文件夹名称: {folder_name}")
    
    site_code = match.group(1)
    numbers = match.group(2)
    year_short = match.group(3)
    
    # 解析年积日
    if len(numbers) == 4:
        potential_doy2 = numbers[:3]
        potential_doy1 = numbers[1:]
        
        if 1 <= int(potential_doy2) <= 366:
            doy = int(potential_doy2)
        elif 1 <= int(potential_doy1) <= 366:
            doy = int(potential_doy1)
        else:
            raise ValueError(f"无法解析年积日: {numbers}")
    else:
        raise ValueError(f"数字部分长度不正确: {numbers}")
    
    year = int(f"20{year_short}")
    
    # 将年积日转换为具体日期
    target_date = doy_to_date(year, doy)
    if target_date is None:
        raise ValueError(f"无法将年积日转换为日期: {year}-{doy}")
    
    # 格式化日期为配置文件需要的格式
    date_str = target_date.strftime("%Y-%m-%d")
    beg_time = f"{date_str} 00:00:00"
    end_time = f"{date_str} 23:59:59"
    
    # 构建文件名
    obs_filename = f"{folder_name}o"
    nav_filename = f"brdc{numbers}.{year_short}n"
    
    # 构建绝对路径用于检查文件是否存在
    obs_file_path_full = os.path.join(folder_path, obs_filename)
    nav_file_path_full = os.path.join(folder_path, nav_filename)
    
    # 确保文件存在
    if not os.path.exists(obs_file_path_full):
        raise ValueError(f"观测文件不存在: {obs_file_path_full}")
    if not os.path.exists(nav_file_path_full):
        raise ValueError(f"导航文件不存在: {nav_file_path_full}")
    
    # 自动识别观测间隔
    observation_interval = get_observation_interval(obs_file_path_full)
    print(f"DEBUG: 最终确定的观测间隔: {observation_interval}秒")
    
    # 从O文件读取实际的时间范围
    actual_beg_time, actual_end_time = get_observation_time_range(obs_file_path_full)
    
    if actual_beg_time and actual_end_time:
        beg_time = actual_beg_time
        end_time = actual_end_time
    else:
        # 如果无法读取实际时间，使用原来的逻辑作为备选
        date_str = target_date.strftime("%Y-%m-%d")
        beg_time = f"{date_str} 00:00:00"
        end_time = f"{date_str} 23:59:59"
        print("WARNING: 使用默认时间范围（全天）")
    
    # 确保观测间隔是合理的值（通常在0.1-3600秒之间）
    if observation_interval <= 0 or observation_interval > 3600:
        print(f"WARNING: 观测间隔值异常 ({observation_interval}秒)，使用默认值30秒")
        observation_interval = 30.0
    
    # 构建相对路径（从uploads开始）
    # 从folder_path中提取用户ID
    user_id = os.path.basename(os.path.dirname(folder_path))
    obs_file_path = os.path.join("uploads", user_id, folder_name, obs_filename).replace("\\", "/")
    nav_file_path = os.path.join("uploads", user_id, folder_name, nav_filename).replace("\\", "/")
    
    # 生成输出文件名前缀（相对路径）
    output_prefix = os.path.join("uploads", user_id, folder_name, f"{username}{folder_name}").replace("\\", "/")
    
    # 配置文件模板
    config_template = f'''<?xml version="1.0" encoding="UTF-8" standalone="yes" ?>
<!DOCTYPE config>

<config>

 <!-- general description:
   beg    .. beg time          (default: empty=all)
   end    .. end time          (default: empty=all)
   int    .. data sampling     (default: empty=30s)
   sys    .. GNSS system(s)    (default: empty=all)
   rec    .. receiver(s)       (default: empty=all)
   -->
 <gen>
   <beg> "{beg_time}" </beg> 
   <end> "{end_time}" </end> 
   <sys>  GPS BDS GLO GAL  </sys> 
   <rec>  {site_code} </rec>    .. windows上这里曾经必须是路径的开头四个 UPLO
   <int> {observation_interval} </int> 
 </gen>


 <!-- quality check description:
   sec_sum     [0-9]    .. summary statistics
   sec_hdr     [0-9]    .. header metadata check
   sec_obs     [0-9]    .. observation statistics
   sec_est     [0-9]    .. estimated values
   sec_gap     [0-9]    .. gap & pieces
   sec_bnd     [0-9]    .. observation bands
   sec_pre     [0-9]    .. cycle-slip, clock-jumps
   sec_ele     [0-9]    .. azimuth/elevation (if navigation)
   sec_mpx     [0-9]    .. multipath calculation
   sec_snr     [0-9]    .. signal-to-noise ratio
   sec_sat     [0-9]    .. satellite information
   int_stp     int[s]   .. interval for time-spacing
   int_gap     int[s]   .. interval for gap identification
   int_pcs     int[s]   .. interval for small pieces identification
   col_sat     int[#]   .. number of columns for sat-specific reporting
   mpx_nep     int[#]   .. number of epochs for multipath calculation
   mpx_lim     double   .. sigma-multiplicator for MP cycle-slip & outlier detection
   pos_kin     bool     .. kinematic receiver (true = kinematic)
   pos_int     int      .. positioning interval
   pos_cut     double   .. positioning elevation angle cut-off (degrees)
   ele_cut     double   .. user elevation cut-off (only for expt/have, degrees)
   sat_rec     bool     .. expected observations from satellites (true:all | false:with_signal)
   use_health  enum     .. use of satellite health (1:position|2:statistics|3:all)
  -->
 <qc 
   sec_sum="9" 
   sec_hdr="9" 
   sec_obs="9" 
   sec_est="9" 
   sec_gap="9" 
   sec_bnd="9" 
   sec_pre="9" 
   sec_ele="9" 
   sec_mpx="9"
   sec_snr="9" 
   sec_sat="9" 
   
   int_stp="{config_params.get('int_stp', '900')}" 
   int_gap="{config_params.get('int_gap', '600')}"
   int_pcs="{config_params.get('int_pcs', '1800')}"
   
   col_sat="{config_params.get('col_sat', '50')}" 
   mpx_nep="{config_params.get('mpx_nep', '15')}" 	
   mpx_lim="{config_params.get('mpx_lim', '5')}"  
   pos_kin="{config_params.get('pos_kin', '0')}"  
   pos_int="{config_params.get('pos_int', '900')}"
   pos_cut="{config_params.get('pos_cut', '5')}"  
   ele_cut="{config_params.get('ele_cut', '10')}" 
   sat_rec="{config_params.get('sat_rec', '0')}" 
   use_health="{config_params.get('use_health', '3')}" 
   dV_lim="5" 
   dH_lim="5" 
   dG_lim="6" 
 />


 <!-- inputs description:
   <decoder1> path1 path2 path3  </decoder1>  (path may include [file,tcp,ntrip])
   <decoder2> path1 path2 path3  </decoder2>  (path may include [file,tcp,ntrip])
   e.g. ...
   <rinexo> file://dir/name </rinexo>         (RINEX-OBS decoder)
   <rinexn> file://dir/name </rinexn>         (RINEX-NAV decoder)
   -->
 <inputs> 
 	<rinexo>{obs_file_path}</rinexo> 
  <rinexn>{nav_file_path}</rinexn>
 </inputs>
 
 <!-- outputs description:
   <encoder1> path1 </encoder1>   (path may include [file,tcp,ntrip])
   <encoder2> path2 </encoder2>   (path may include [file,tcp,ntrip])
   e.g. ...
   <log> file://dir/name </log>   (log output)
   -->
 <outputs append="0" verb="9"> 
    <log>{output_prefix}.log</log>
    <xtr>{output_prefix}.xtr</xtr> 
    <xml>{output_prefix}.xml</xml>
  </outputs>


 <!-- gnss observation definition:
   <sat>  .. list of satellites              (default:empty=all)
   <type> .. list of observation types       (default:empty=all)
   <band> .. list of observation bands/freqs (default:empty=all)
   <attr> .. lsit of observation attributes  (default:empty=all)
   <gobs> .. list (extended) of observations (default:empty=all)
   -->
 <gps>                            <!-- any GNSS constellation: GPS GLO GAL BDS SBS QZS -->
   <sat>  </sat>                  <!-- list of sys satellites: G01 G02 .. or empty(ALL) -->
   <type> </type>                 <!-- list of obs data types: C L D S P or empty(ALL)  -->
   <band> </band>                 <!-- list of obs data bands: 1 2 5 or empty(ALL) -->
   <attr> </attr>                 <!-- list of obs data attrs: A B C D I L M N P Q S W X Y Z or empty(ALL) -->
   <gobs> </gobs>                 <!-- list of extend signals: C1C C2C L1C L2C ... or empty(ALL) -->
 </gps>

 <glo>                            <!-- any GNSS constellation: GPS GLO GAL BDS SBS QZS -->
   <sat>  </sat>                  <!-- list of sys satellites: R01 R02 .. or empty(ALL) -->
   <type> </type>                 <!-- list of obs data types: C L D S P or empty(ALL)  -->
   <band> </band>                 <!-- list of obs data bands: 1 2 3 or empty(ALL) -->
   <attr> </attr>                 <!-- list of obs data attrs: A B C D I L M N P Q S W X Y Z or empty(ALL) -->
   <gobs> </gobs>                 <!-- list of extend signals: C1C C2C L1C L2C ... or empty(ALL) -->
 </glo>


 <!-- receiver description:
   id     .. ID name
   name   .. site name
   domes  .. site domes number
   desc   .. site full description
   ant    .. site antenna name
   rec    .. site receiver name
   X[YZ]  .. X,Y,Z-coordinate [m]
   dX[YZ] .. X,Y,Z-eccentricity [m]

   ... and special configuration within specific intervals (example below)
   <set beg="YEAR:MM:DD HR:MI:SC" end="YEAR:MM:DD HR:MI:SC" ....
  -->
 <rec id="{site_code.upper()}" name="{site_code.upper()}" domes="11502M002" desc="Geodetic Observatory Pecny, Czech Republic" >
   <set beg="{beg_time}" end="{end_time}" rec="TRIMBLE 4000SSE" ant="TRM14532.00     NONE"
     X="3979316.0" Y="1050312.0" Z="4857067.0" dX="0.0" dY="0.0" dZ="0.0" dN="0.0" dE="0.0" dU="0.0"   />
   <set beg="1997 06 11 00 00 00" end="1997 06 20 00 00 00" rec="SPP GEOTRACER100" ant="TRM14532.00     NONE"   />
   <set beg="1997 06 20 00 00 00" end="1999 11 04 00 00 00" rec="TRIMBLE 4000SSE" ant="TRM14532.00     NONE"   />
 </rec>
</config>'''

    return config_template

def format_file_size(bytes):
    """格式化文件大小"""
    if bytes == 0:
        return '0 B'
    
    units = ['B', 'KB', 'MB', 'GB']
    i = 0
    while bytes >= 1024 and i < len(units) - 1:
        bytes /= 1024
        i += 1
    
    return f"{bytes:.1f} {units[i]}"