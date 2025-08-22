from flask_sqlalchemy import SQLAlchemy
from flask_login import UserMixin

# 创建数据库实例（将在app.py中初始化）
db = SQLAlchemy()

# 数据库模型
class User(UserMixin, db.Model):
    id = db.Column(db.Integer, primary_key=True)
    username = db.Column(db.String(100), unique=True, nullable=False)
    password = db.Column(db.String(100), nullable=False)

def init_user_loader(login_manager):
    """初始化用户加载器"""
    @login_manager.user_loader
    def load_user(user_id):
        return User.query.get(int(user_id))