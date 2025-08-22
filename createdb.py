# 在 python shell 内部
from test import app, db
with app.app_context():
    db.create_all()
exit()

#.\.venv\Scripts\Activate   pip install flask flask-sqlalchemy flask-login  gunicorn --workers 4 --bind 0.0.0.0:8080 test:app waitress-serve --host 0.0.0.0 --port=8080 test:app
#  waitress-serve --host 0.0.0.0 --port=8080 app:app 默认支持四个用户
# waitress-serve --threads=10 --host 0.0.0.0 --port=8080 app:app 这样能支持十个用户同时 

# Linux启动命令:
# source .venv/bin/activate  # 不是 .venv\Scripts\Activate
# pip install flask flask-sqlalchemy flask-login gunicorn matplotlib numpy
# gunicorn --workers 4 --bind 0.0.0.0:8080 app:app
# gunicorn --workers 8 --bind 0.0.0.0:8080 app:app  # 支持更多用户