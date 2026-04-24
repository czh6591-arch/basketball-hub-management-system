from flask import Flask, render_template, request, redirect, url_for, flash, jsonify
from flask_login import LoginManager, login_user, logout_user, login_required, current_user
from werkzeug.security import generate_password_hash, check_password_hash
from datetime import datetime
from config import Config
from models import db, User, Event, Participation

app = Flask(__name__)
app.config.from_object(Config)
db.init_app(app)

login_manager = LoginManager(app)
login_manager.login_view = 'login'
login_manager.login_message = '请先登录以访问此页面'

@login_manager.user_loader
def load_user(user_id):
    return User.query.get(int(user_id))

@app.route('/')
def index():
    if current_user.is_authenticated:
        return redirect(url_for('dashboard'))
    return redirect(url_for('login'))

@app.route('/register', methods=['GET', 'POST'])
def register():
    if current_user.is_authenticated:
        return redirect(url_for('dashboard'))
    
    if request.method == 'POST':
        email = request.form.get('email')
        password = request.form.get('password')
        
        if not email or not password:
            flash('请填写所有必填字段', 'error')
            return redirect(url_for('register'))
        
        if len(password) < 8:
            flash('密码长度至少为8位', 'error')
            return redirect(url_for('register'))
        
        if User.query.filter_by(email=email).first():
            flash('该邮箱已被注册', 'error')
            return redirect(url_for('register'))
        
        user = User(
            email=email,
            password=generate_password_hash(password),
            role='member'
        )
        db.session.add(user)
        db.session.commit()
        
        flash('注册成功，请登录', 'success')
        return redirect(url_for('login'))
    
    return render_template('register.html')

@app.route('/login', methods=['GET', 'POST'])
def login():
    if current_user.is_authenticated:
        return redirect(url_for('dashboard'))
    
    if request.method == 'POST':
        email = request.form.get('email')
        password = request.form.get('password')
        
        if not email or not password:
            flash('请填写所有必填字段', 'error')
            return redirect(url_for('login'))
        
        user = User.query.filter_by(email=email).first()
        
        if not user or not check_password_hash(user.password, password):
            flash('邮箱或密码错误', 'error')
            return redirect(url_for('login'))
        
        login_user(user)
        flash('登录成功', 'success')
        return redirect(url_for('dashboard'))
    
    return render_template('login.html')

@app.route('/logout')
@login_required
def logout():
    logout_user()
    flash('已退出登录', 'success')
    return redirect(url_for('login'))

@app.route('/dashboard')
@login_required
def dashboard():
    events = Event.query.order_by(Event.start_time).all()
    my_participations = Participation.query.filter_by(user_id=current_user.id).all()
    my_event_ids = [p.event_id for p in my_participations]
    
    return render_template(
        'dashboard.html',
        events=events,
        my_event_ids=my_event_ids,
        datetime=datetime
    )

@app.route('/my-events')
@login_required
def my_events():
    participations = Participation.query.filter_by(user_id=current_user.id).all()
    events = [p.event for p in participations]
    events.sort(key=lambda x: x.start_time)
    
    return render_template(
        'my_events.html',
        events=events,
        current_user=current_user,
        datetime=datetime
    )

@app.route('/create-event', methods=['GET', 'POST'])
@login_required
def create_event():
    if not current_user.is_leader():
        flash('只有组长或管理员可以创建活动', 'error')
        return redirect(url_for('dashboard'))
    
    if request.method == 'POST':
        title = request.form.get('title')
        description = request.form.get('description')
        start_time_str = request.form.get('start_time')
        end_time_str = request.form.get('end_time')
        
        if not title or not start_time_str or not end_time_str:
            flash('请填写所有必填字段', 'error')
            return redirect(url_for('create_event'))
        
        try:
            start_time = datetime.strptime(start_time_str, '%Y-%m-%dT%H:%M')
            end_time = datetime.strptime(end_time_str, '%Y-%m-%dT%H:%M')
        except ValueError:
            flash('时间格式错误', 'error')
            return redirect(url_for('create_event'))
        
        if start_time >= end_time:
            flash('结束时间必须晚于开始时间', 'error')
            return redirect(url_for('create_event'))
        
        my_participations = Participation.query.filter_by(user_id=current_user.id).all()
        my_events = [p.event for p in my_participations]
        
        for my_event in my_events:
            if (start_time < my_event.end_time and end_time > my_event.start_time):
                flash(f'活动时间与您已报名的活动 "{my_event.title}" 冲突，无法创建', 'error')
                return redirect(url_for('create_event'))
        
        event = Event(
            title=title,
            description=description,
            start_time=start_time,
            end_time=end_time,
            creator_id=current_user.id
        )
        db.session.add(event)
        db.session.commit()
        
        participation = Participation(user_id=current_user.id, event_id=event.id)
        db.session.add(participation)
        db.session.commit()
        
        flash('活动创建成功', 'success')
        return redirect(url_for('dashboard'))
    
    return render_template('create_event.html')

@app.route('/join-event/<int:event_id>', methods=['POST'])
@login_required
def join_event(event_id):
    event = Event.query.get_or_404(event_id)
    
    if Participation.query.filter_by(user_id=current_user.id, event_id=event_id).first():
        flash('您已经报名了该活动', 'error')
        return redirect(url_for('dashboard'))
    
    my_participations = Participation.query.filter_by(user_id=current_user.id).all()
    my_events = [p.event for p in my_participations]
    
    for my_event in my_events:
        if (event.start_time < my_event.end_time and event.end_time > my_event.start_time):
            flash(f'活动时间与您已报名的活动 "{my_event.title}" 冲突', 'error')
            return redirect(url_for('dashboard'))
    
    participation = Participation(user_id=current_user.id, event_id=event_id)
    db.session.add(participation)
    db.session.commit()
    
    flash('报名成功', 'success')
    return redirect(url_for('dashboard'))

@app.route('/cancel-event/<int:event_id>', methods=['POST'])
@login_required
def cancel_event(event_id):
    event = Event.query.get_or_404(event_id)
    
    if event.creator_id == current_user.id:
        flash('您是活动创建者，无法取消报名', 'error')
        return redirect(url_for('my_events'))
    
    participation = Participation.query.filter_by(user_id=current_user.id, event_id=event_id).first()
    
    if not participation:
        flash('您未报名该活动', 'error')
        return redirect(url_for('my_events'))
    
    db.session.delete(participation)
    db.session.commit()
    
    flash('已取消报名', 'success')
    return redirect(url_for('my_events'))

@app.route('/admin/users')
@login_required
def admin_users():
    if not current_user.is_admin():
        flash('只有管理员可以访问此页面', 'error')
        return redirect(url_for('dashboard'))
    
    users = User.query.order_by(User.created_at).all()
    return render_template('admin_users.html', users=users)

@app.route('/admin/change-role/<int:user_id>', methods=['POST'])
@login_required
def change_role(user_id):
    if not current_user.is_admin():
        flash('只有管理员可以修改用户角色', 'error')
        return redirect(url_for('dashboard'))
    
    user = User.query.get_or_404(user_id)
    new_role = request.form.get('role')
    
    if new_role not in ['member', 'leader']:
        flash('无效的角色', 'error')
        return redirect(url_for('admin_users'))
    
    if user.is_admin():
        flash('无法修改管理员角色', 'error')
        return redirect(url_for('admin_users'))
    
    user.role = new_role
    db.session.commit()
    
    flash(f'用户 {user.email} 角色已更改为 {"组长" if new_role == "leader" else "成员"}', 'success')
    return redirect(url_for('admin_users'))

@app.template_filter('datetime')
def format_datetime(value, format='%Y-%m-%d %H:%M'):
    if value is None:
        return ''
    return value.strftime(format)

def create_admin_user():
    admin_email = 'admin@email.com'
    admin_password = 'pwd12345678'
    
    if not User.query.filter_by(email=admin_email).first():
        admin = User(
            email=admin_email,
            password=generate_password_hash(admin_password),
            role='admin'
        )
        db.session.add(admin)
        db.session.commit()
        print('管理员用户已创建')

with app.app_context():
    db.create_all()
    create_admin_user()

if __name__ == '__main__':
    app.run(debug=True, port=5000)
