import os
from flask import Flask
from flask_login import LoginManager

# 导入扩展实例
from models import db, init_user_loader

# 创建登录管理器
login_manager = LoginManager()

def create_app():
    """应用工厂函数"""
    app = Flask(__name__)
    
    # 基础配置 - 支持环境变量
    app.config['SECRET_KEY'] = os.environ.get('SECRET_KEY', 'a-super-secret-key')
    app.config['SQLALCHEMY_DATABASE_URI'] = os.environ.get('SQLALCHEMY_DATABASE_URI', 'sqlite:///users.db')
    app.config['UPLOAD_FOLDER'] = os.environ.get('UPLOAD_FOLDER', 'uploads')
    app.config['MAX_CONTENT_LENGTH'] = int(os.environ.get('MAX_CONTENT_LENGTH', 104857600))  # 100MB
    
    # 初始化扩展
    db.init_app(app)
    login_manager.init_app(app)
    login_manager.login_view = 'routes.login'  # type: ignore  # 如果用户未登录就访问受保护页面，将跳转到登录页
    
    # 初始化用户加载器
    init_user_loader(login_manager)
    
    # 确保上传根文件夹存在
    os.makedirs(app.config['UPLOAD_FOLDER'], exist_ok=True)
    
    # 注册蓝图
    from routes import routes_bp
    app.register_blueprint(routes_bp)
    
    return app

# 创建应用实例供WSGI服务器使用
app = create_app()

# 初始化数据库
with app.app_context():
    db.create_all()

if __name__ == '__main__':
    # 开发环境直接运行
    port = int(os.environ.get('PORT', 8080))
    debug = os.environ.get('FLASK_DEBUG', 'False').lower() == 'true'
    app.run(host='0.0.0.0', port=port, debug=debug)