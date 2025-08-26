from flask import Flask, render_template, request, redirect, send_from_directory, url_for, session, flash, jsonify
from flask_sqlalchemy import SQLAlchemy
import os
import json
import random
import time
from werkzeug.security import generate_password_hash, check_password_hash
from werkzeug.utils import secure_filename
from flask_mail import Mail, Message
from flask_socketio import SocketIO, emit
from datetime import datetime, timezone, timedelta

app = Flask(__name__)
app.config['SQLALCHEMY_DATABASE_URI'] = 'sqlite:///portfolio.db'
app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False
app.config['UPLOAD_FOLDER'] = 'static/uploads'
app.secret_key = os.getenv('FLASK_SECRET_KEY', os.urandom(24))

app.config['MAIL_SERVER'] = os.getenv('MAIL_SERVER', 'smtp.example.com')
app.config['MAIL_PORT'] = int(os.getenv('MAIL_PORT', 587))
app.config['MAIL_USE_TLS'] = os.getenv('MAIL_USE_TLS', 'True') == 'True'
app.config['MAIL_USERNAME'] = os.getenv('MAIL_USERNAME', 'your_email@example.com')
app.config['MAIL_PASSWORD'] = os.getenv('MAIL_PASSWORD', 'your_password')
app.config['MAIL_DEFAULT_SENDER'] = os.getenv('MAIL_DEFAULT_SENDER', 'your_email@example.com')

db = SQLAlchemy(app)
mail = Mail(app)
socketio = SocketIO(app)

active_sessions = {}

class Admin(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    username = db.Column(db.String(100), unique=True, nullable=False)
    password = db.Column(db.String(200), nullable=False)

class PortfolioItem(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    title = db.Column(db.String(200), nullable=False)
    description = db.Column(db.Text, nullable=False)
    image = db.Column(db.String(200), nullable=False)
    disciplines = db.Column(db.String(200), nullable=False)
    industries = db.Column(db.String(200), nullable=False)
    tags = db.Column(db.String(200), nullable=False)
    nda = db.Column(db.Boolean, default=False)
    project_url = db.Column(db.String(200), nullable=True)
    github_url = db.Column(db.String(200), nullable=True)
    year = db.Column(db.Integer, nullable=True)
    status = db.Column(db.String(50), default='completed')

class SiteContent(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    logo_text = db.Column(db.String(100), default='rantilini')
    name = db.Column(db.String(100), default='Rantilini S. Samaratunga')
    tagline = db.Column(db.String(200), default='Researcher | Engineer | Designer')
    about = db.Column(db.Text, default='')
    contact_email = db.Column(db.String(100), default='contact@rantilini.com')
    contact_phone = db.Column(db.String(50), default='+44 1234 567890')
    contact_location = db.Column(db.String(200), default='London, UK')
    linkedin_url = db.Column(db.String(200), default='https://www.linkedin.com/in/rantilini')
    github_url = db.Column(db.String(200), default='https://github.com/rantilini')
    twitter_url = db.Column(db.String(200), default='')
    website_url = db.Column(db.String(200), default='')
    footer_text = db.Column(db.String(200), default='© 2025 Rantilini S. Samaratunga. All rights reserved.')
    hero_background = db.Column(db.String(200), default='')
    resume_url = db.Column(db.String(200), default='')

class Discipline(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(100), unique=True, nullable=False)
    display_name = db.Column(db.String(100), nullable=False)
    color = db.Column(db.String(7), default='#3b82f6')

class Industry(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(100), unique=True, nullable=False)
    display_name = db.Column(db.String(100), nullable=False)
    color = db.Column(db.String(7), default='#10b981')

class ChatMessage(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    session_id = db.Column(db.String(100), nullable=False)
    message = db.Column(db.Text, nullable=False)
    is_bot = db.Column(db.Boolean, default=False)
    timestamp = db.Column(db.DateTime, default=db.func.current_timestamp())

class Visitor(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    ip_address = db.Column(db.String(50))
    user_agent = db.Column(db.String(200))
    referrer = db.Column(db.String(200))
    path = db.Column(db.String(200))
    timestamp = db.Column(db.DateTime, default=db.func.current_timestamp())
    is_unique = db.Column(db.Boolean, default=True)
    screen_width = db.Column(db.Integer)
    screen_height = db.Column(db.Integer)
    scroll_depth = db.Column(db.Float)
    session_duration = db.Column(db.Float)
    session_id = db.Column(db.String(100))
    is_active = db.Column(db.Boolean, default=True)

def create_admin():
    with app.app_context():
        if not Admin.query.filter_by(username='admin').first():
            admin = Admin(username='admin', password=generate_password_hash(os.getenv('ADMIN_PASSWORD', 'admin123')))
            db.session.add(admin)
            db.session.commit()

def create_default_content():
    with app.app_context():
        if not SiteContent.query.first():
            db.session.add(SiteContent())
            db.session.commit()
        if not Discipline.query.first():
            for d in [
                {'name': 'robotics', 'display_name': 'Robotics', 'color': '#ef4444'},
                {'name': 'ai', 'display_name': 'AI/ML', 'color': '#3b82f6'},
                {'name': 'electronics', 'display_name': 'Electronics', 'color': '#f59e0b'},
                {'name': 'software', 'display_name': 'Software Development', 'color': '#10b981'},
                {'name': 'research', 'display_name': 'Research', 'color': '#8b5cf6'}
            ]: db.session.add(Discipline(**d))
            db.session.commit()
        if not Industry.query.first():
            for i in [
                {'name': 'healthcare', 'display_name': 'Healthcare', 'color': '#dc2626'},
                {'name': 'surgery', 'display_name': 'Surgery', 'color': '#059669'},
                {'name': 'metrology', 'display_name': 'Metrology', 'color': '#7c3aed'},
                {'name': 'agriculture', 'display_name': 'Agriculture', 'color': '#65a30d'},
                {'name': 'xr', 'display_name': 'AR/VR', 'color': '#ea580c'},
                {'name': 'automotive', 'display_name': 'Automotive', 'color': '#0891b2'},
                {'name': 'aerospace', 'display_name': 'Aerospace', 'color': '#be185d'}
            ]: db.session.add(Industry(**i))
            db.session.commit()

@app.before_request
def track_visitor():
    if request.path.startswith('/static') or request.path.startswith('/admin'):
        return
    
    ip = request.remote_addr
    user_agent = request.user_agent.string
    referrer = request.referrer
    path = request.path
    
    session_id = session.get('session_id')
    if not session_id:
        session_id = os.urandom(16).hex()
        session['session_id'] = session_id
    
    last_visit = Visitor.query.filter(
        Visitor.ip_address == ip,
        Visitor.timestamp >= db.func.datetime('now', '-1 day')
    ).first()
    
    visitor = Visitor(
        ip_address=ip,
        user_agent=user_agent,
        referrer=referrer,
        path=path,
        is_unique=not bool(last_visit),
        screen_width=request.args.get('sw', default=None, type=int),
        screen_height=request.args.get('sh', default=None, type=int),
        session_id=session_id,
        is_active=True
    )
    
    db.session.add(visitor)
    db.session.commit()
    
    session['visitor_id'] = visitor.id
    session['visit_start'] = datetime.now(timezone.utc).timestamp()
    active_sessions[session_id] = datetime.now(timezone.utc)
    
    if 'admin_logged_in' in session:
        update_visitor_stats()

def update_visitor_stats():
    active_visitors = Visitor.query.filter_by(is_active=True).count()
    total_visitors = Visitor.query.count()
    unique_visitors = Visitor.query.filter_by(is_unique=True).count()
    today_visitors = Visitor.query.filter(Visitor.timestamp >= db.func.date('now')).count()
    
    socketio.emit('visitor_update', {
        'total': total_visitors,
        'unique': unique_visitors,
        'today': today_visitors,
        'active': active_visitors
    }, namespace='/')

def check_inactive_visitors():
    with app.app_context():
        inactive_threshold = datetime.now(timezone.utc) - timedelta(minutes=5)
        inactive_visitors = Visitor.query.filter(
            Visitor.is_active == True,
            Visitor.timestamp < inactive_threshold
        ).all()
        
        for visitor in inactive_visitors:
            visitor.is_active = False
            db.session.commit()
        
        active_count = Visitor.query.filter_by(is_active=True).count()
        socketio.emit('visitor_update', {
            'active': active_count
        }, namespace='/')

@app.route('/')
def index():
    content = SiteContent.query.first()
    portfolio_items = PortfolioItem.query.all()
    disciplines = Discipline.query.all()
    industries = Industry.query.all()
    return render_template('index.html', content=content, portfolio_items=portfolio_items, disciplines=disciplines, industries=industries)

@app.route('/portfolio/<int:id>')
def portfolio_detail(id):
    item = PortfolioItem.query.get_or_404(id)
    content = SiteContent.query.first()
    return render_template('portfolio_detail.html', item=item, content=content)

@app.route('/api/portfolio')
def api_portfolio():
    items = PortfolioItem.query.all()
    return jsonify([{
        'id': item.id,
        'title': item.title,
        'description': item.description,
        'image': item.image,
        'disciplines': json.loads(item.disciplines) if item.disciplines else [],
        'industries': json.loads(item.industries) if item.industries else [],
        'tags': json.loads(item.tags) if item.tags else [],
        'nda': item.nda,
        'project_url': item.project_url,
        'github_url': item.github_url,
        'year': item.year,
        'status': item.status
    } for item in items])

@app.route('/api/chat', methods=['POST'])
def chat():
    data = request.json
    message = data.get('message')
    session_id = data.get('session_id')
    if not message: 
        return jsonify({'error': 'Message is required'}), 400
    
    try:
        bot_response = "I'm a simple chatbot. For a more advanced version, enable the AI integration."
        
        db.session.add(ChatMessage(session_id=session_id, message=message, is_bot=False))
        db.session.add(ChatMessage(session_id=session_id, message=bot_response, is_bot=True))
        db.session.commit()
        
        return jsonify({'response': bot_response, 'session_id': session_id})
    except Exception as e: 
        app.logger.error(f"Chat error: {str(e)}")
        return jsonify({'error': "Sorry, I'm having trouble responding right now."}), 500

@app.route('/api/chat_history', methods=['GET'])
def chat_history():
    session_id = request.args.get('session_id')
    if not session_id: 
        return jsonify({'error': 'Session ID is required'}), 400
    
    messages = ChatMessage.query.filter_by(session_id=session_id).order_by(ChatMessage.timestamp.asc()).all()
    return jsonify([{
        'message': msg.message,
        'is_bot': msg.is_bot,
        'timestamp': msg.timestamp.isoformat()
    } for msg in messages])

@app.route('/api/analytics')
def get_analytics():
    if 'admin_logged_in' not in session:
        return jsonify({'error': 'Unauthorized'}), 401
    
    trends = db.session.execute(
        db.select(
            db.func.strftime('%Y-%m-%d', Visitor.timestamp).label('date'),
            db.func.count().label('count')
        )
        .filter(Visitor.timestamp >= db.func.date('now', '-7 days'))
        .group_by(db.func.strftime('%Y-%m-%d', Visitor.timestamp))
        .order_by(db.func.strftime('%Y-%m-%d', Visitor.timestamp))
    ).all()
    
    device_breakdown = db.session.query(
        db.func.substr(Visitor.user_agent, 1, 50).label('device'),
        db.func.count().label('count')
    ).group_by(
        db.func.substr(Visitor.user_agent, 1, 50)
    ).order_by(
        db.func.count().desc()
    ).limit(5).all()
    
    referrer_sources = db.session.query(
        db.func.substr(Visitor.referrer, 1, 50).label('source'),
        db.func.count().label('count')
    ).filter(
        Visitor.referrer.isnot(None)
    ).group_by(
        db.func.substr(Visitor.referrer, 1, 50)
    ).order_by(
        db.func.count().desc()
    ).limit(5).all()
    
    scroll_depth_stats = db.session.query(
        db.func.avg(Visitor.scroll_depth).label('avg_scroll'),
        db.func.max(Visitor.scroll_depth).label('max_scroll'),
        db.func.min(Visitor.scroll_depth).label('min_scroll'),
        db.func.avg(Visitor.session_duration).label('avg_duration')
    ).first()
    
    active_visitors = Visitor.query.filter_by(is_active=True).count()
    
    return jsonify({
        'trends': [{'date': trend.date, 'count': trend.count} for trend in trends],
        'devices': [{'device': device.device, 'count': device.count} for device in device_breakdown],
        'referrers': [{'source': ref.source, 'count': ref.count} for ref in referrer_sources],
        'scroll_stats': {
            'avg_scroll': scroll_depth_stats.avg_scroll or 0,
            'max_scroll': scroll_depth_stats.max_scroll or 0,
            'min_scroll': scroll_depth_stats.min_scroll or 0,
            'avg_duration': scroll_depth_stats.avg_duration or 0
        },
        'total_visitors': Visitor.query.count(),
        'unique_visitors': Visitor.query.filter_by(is_unique=True).count(),
        'today_visitors': Visitor.query.filter(Visitor.timestamp >= db.func.date('now')).count(),
        'active_visitors': active_visitors
    })

@app.route('/api/recent_visitors')
def recent_visitors():
    if 'admin_logged_in' not in session:
        return jsonify({'error': 'Unauthorized'}), 401
    
    visitors = Visitor.query.order_by(Visitor.timestamp.desc()).limit(10).all()
    
    return jsonify([{
        'ip_address': visitor.ip_address,
        'user_agent': visitor.user_agent,
        'path': visitor.path,
        'timestamp': visitor.timestamp.isoformat(),
        'session_duration': visitor.session_duration,
        'is_active': visitor.is_active
    } for visitor in visitors])

@app.route('/api/track', methods=['POST'])
def track_activity():
    if 'visitor_id' in session:
        data = request.json
        visitor = Visitor.query.get(session['visitor_id'])
        if visitor:
            if 'scroll_depth' in data:
                visitor.scroll_depth = data['scroll_depth']
            if 'session_duration' in data:
                visitor.session_duration = data['session_duration']
            visitor.is_active = True
            db.session.commit()
    return jsonify({'status': 'success'})

@app.route('/admin')
def admin():
    if 'admin_logged_in' in session:
        content = SiteContent.query.first()
        disciplines = Discipline.query.all()
        industries = Industry.query.all()
        
        scroll_depth_stats = db.session.query(
            db.func.avg(Visitor.scroll_depth).label('avg_scroll'),
            db.func.max(Visitor.scroll_depth).label('max_scroll'),
            db.func.min(Visitor.scroll_depth).label('min_scroll'),
            db.func.avg(Visitor.session_duration).label('avg_duration')
        ).first()
        
        recent_visitors = Visitor.query.order_by(Visitor.timestamp.desc()).limit(5).all()
        
        return render_template('admin.html', 
                             content=content, 
                             disciplines=disciplines, 
                             industries=industries, 
                             active_tab='content',
                             scroll_depth_stats=scroll_depth_stats,
                             recent_visitors=recent_visitors)
    return redirect(url_for('admin_login'))

@app.route('/admin/portfolio')
def admin_portfolio():
    if 'admin_logged_in' in session:
        content = SiteContent.query.first()
        portfolio_items = PortfolioItem.query.all()
        scroll_depth_stats = db.session.query(
            db.func.avg(Visitor.scroll_depth).label('avg_scroll'),
            db.func.max(Visitor.scroll_depth).label('max_scroll'),
            db.func.min(Visitor.scroll_depth).label('min_scroll'),
            db.func.avg(Visitor.session_duration).label('avg_duration')
        ).first()
        recent_visitors = Visitor.query.order_by(Visitor.timestamp.desc()).limit(5).all()
        return render_template('admin.html', 
                            content=content, 
                            portfolio_items=portfolio_items, 
                            active_tab='portfolio',
                            scroll_depth_stats=scroll_depth_stats,
                            recent_visitors=recent_visitors)
    return redirect(url_for('admin_login'))

@app.route('/admin/options')
def admin_options():
    if 'admin_logged_in' in session:
        content = SiteContent.query.first()
        disciplines = Discipline.query.all()
        industries = Industry.query.all()
        scroll_depth_stats = db.session.query(
            db.func.avg(Visitor.scroll_depth).label('avg_scroll'),
            db.func.max(Visitor.scroll_depth).label('max_scroll'),
            db.func.min(Visitor.scroll_depth).label('min_scroll'),
            db.func.avg(Visitor.session_duration).label('avg_duration')
        ).first()
        recent_visitors = Visitor.query.order_by(Visitor.timestamp.desc()).limit(5).all()
        return render_template('admin.html', 
                            content=content, 
                            disciplines=disciplines, 
                            industries=industries, 
                            active_tab='options',
                            scroll_depth_stats=scroll_depth_stats,
                            recent_visitors=recent_visitors)
    return redirect(url_for('admin_login'))

@app.route('/admin/analytics')
def admin_analytics():
    if 'admin_logged_in' not in session:
        return redirect(url_for('admin_login'))
    
    content = SiteContent.query.first()
    total_visitors = Visitor.query.count()
    unique_visitors = Visitor.query.filter_by(is_unique=True).count()
    today_visitors = Visitor.query.filter(Visitor.timestamp >= db.func.date('now')).count()
    active_visitors = Visitor.query.filter_by(is_active=True).count()
    
    trends = db.session.execute(
        db.select(
            db.func.strftime('%Y-%m-%d', Visitor.timestamp).label('date'),
            db.func.count().label('count')
        )
        .filter(Visitor.timestamp >= db.func.date('now', '-7 days'))
        .group_by(db.func.strftime('%Y-%m-%d', Visitor.timestamp))
        .order_by(db.func.strftime('%Y-%m-%d', Visitor.timestamp))
    ).all()
    
    scroll_depth_stats = db.session.query(
        db.func.avg(Visitor.scroll_depth).label('avg_scroll'),
        db.func.max(Visitor.scroll_depth).label('max_scroll'),
        db.func.min(Visitor.scroll_depth).label('min_scroll'),
        db.func.avg(Visitor.session_duration).label('avg_duration')
    ).first()
    
    device_breakdown = db.session.query(
        db.func.substr(Visitor.user_agent, 1, 50).label('device'),
        db.func.count().label('count')
    ).group_by(
        db.func.substr(Visitor.user_agent, 1, 50)
    ).order_by(
        db.func.count().desc()
    ).limit(5).all()
    
    trends_data = {
        'labels': [trend.date for trend in trends],
        'datasets': [{
            'label': 'Visitors',
            'data': [trend.count for trend in trends],
            'backgroundColor': 'rgba(99, 102, 241, 0.2)',
            'borderColor': 'rgba(99, 102, 241, 1)',
            'borderWidth': 2,
            'tension': 0.4,
            'fill': True
        }]
    }
    
    return render_template('admin.html', 
                         content=content,
                         active_tab='analytics',
                         total_visitors=total_visitors,
                         unique_visitors=unique_visitors,
                         today_visitors=today_visitors,
                         active_visitors=active_visitors,
                         trends_data=json.dumps(trends_data),
                         scroll_depth_stats=scroll_depth_stats,
                         device_breakdown=device_breakdown)

@app.route('/admin/add_discipline', methods=['POST'])
def add_discipline():
    if 'admin_logged_in' in session:
        name = request.form.get('name')
        display_name = request.form.get('display_name')
        color = request.form.get('color', '#3b82f6')
        if not name or not display_name:
            flash('Both name and display name are required', 'error')
            return redirect(url_for('admin_options'))
        if Discipline.query.filter_by(name=name).first():
            flash('Discipline with this name already exists', 'error')
            return redirect(url_for('admin_options'))
        discipline = Discipline(name=name, display_name=display_name, color=color)
        db.session.add(discipline)
        db.session.commit()
        flash('Discipline added successfully', 'success')
    return redirect(url_for('admin_options'))

@app.route('/admin/delete_discipline/<int:id>')
def delete_discipline(id):
    if 'admin_logged_in' in session:
        discipline = Discipline.query.get_or_404(id)
        db.session.delete(discipline)
        db.session.commit()
        flash('Discipline deleted successfully', 'success')
    return redirect(url_for('admin_options'))

@app.route('/admin/add_industry', methods=['POST'])
def add_industry():
    if 'admin_logged_in' in session:
        name = request.form.get('name')
        display_name = request.form.get('display_name')
        color = request.form.get('color', '#10b981')
        if not name or not display_name:
            flash('Both name and display name are required', 'error')
            return redirect(url_for('admin_options'))
        if Industry.query.filter_by(name=name).first():
            flash('Industry with this name already exists', 'error')
            return redirect(url_for('admin_options'))
        industry = Industry(name=name, display_name=display_name, color=color)
        db.session.add(industry)
        db.session.commit()
        flash('Industry added successfully', 'success')
    return redirect(url_for('admin_options'))

@app.route('/admin/delete_industry/<int:id>')
def delete_industry(id):
    if 'admin_logged_in' in session:
        industry = Industry.query.get_or_404(id)
        db.session.delete(industry)
        db.session.commit()
        flash('Industry deleted successfully', 'success')
    return redirect(url_for('admin_options'))

@app.route('/admin/login', methods=['GET', 'POST'])
def admin_login():
    if request.method == 'POST':
        username = request.form.get('username')
        password = request.form.get('password')
        admin = Admin.query.filter_by(username=username).first()
        if admin and check_password_hash(admin.password, password):
            session['admin_logged_in'] = True
            return redirect(url_for('admin'))
        flash('Invalid credentials', 'error')
    return render_template('admin_login.html')

@app.route('/admin/logout')
def admin_logout():
    session.pop('admin_logged_in', None)
    return redirect(url_for('admin_login'))

@app.route('/admin/update_content', methods=['POST'])
def update_content():
    if 'admin_logged_in' in session:
        content = SiteContent.query.first()
        content.logo_text = request.form.get('logo_text')
        content.name = request.form.get('name')
        content.tagline = request.form.get('tagline')
        content.about = request.form.get('about')
        content.contact_email = request.form.get('contact_email')
        content.contact_phone = request.form.get('contact_phone')
        content.contact_location = request.form.get('contact_location')
        content.linkedin_url = request.form.get('linkedin_url')
        content.github_url = request.form.get('github_url')
        content.twitter_url = request.form.get('twitter_url')
        content.website_url = request.form.get('website_url')
        content.footer_text = request.form.get('footer_text')
        content.resume_url = request.form.get('resume_url')
        
        if 'hero_background' in request.files and request.files['hero_background'].filename:
            file = request.files['hero_background']
            filename = secure_filename(file.filename)
            os.makedirs(app.config['UPLOAD_FOLDER'], exist_ok=True)
            file.save(os.path.join(app.config['UPLOAD_FOLDER'], filename))
            content.hero_background = filename
        
        db.session.commit()
        flash('Content updated successfully', 'success')
    return redirect(url_for('admin'))

@app.route('/admin/add_item_page')
def add_item_page():
    if 'admin_logged_in' in session:
        content = SiteContent.query.first()
        portfolio_items = PortfolioItem.query.all()
        disciplines = Discipline.query.all()
        industries = Industry.query.all()
        scroll_depth_stats = db.session.query(
            db.func.avg(Visitor.scroll_depth).label('avg_scroll'),
            db.func.max(Visitor.scroll_depth).label('max_scroll'),
            db.func.min(Visitor.scroll_depth).label('min_scroll'),
            db.func.avg(Visitor.session_duration).label('avg_duration')
        ).first()
        recent_visitors = Visitor.query.order_by(Visitor.timestamp.desc()).limit(5).all()
        return render_template('admin.html', 
                            content=content, 
                            portfolio_items=portfolio_items, 
                            disciplines=disciplines, 
                            industries=industries, 
                            form_action="/admin/add_item", 
                            active_tab='add',
                            scroll_depth_stats=scroll_depth_stats,
                            recent_visitors=recent_visitors)
    return redirect(url_for('admin_login'))

@app.route('/admin/edit_item/<int:id>')
def edit_item(id):
    if 'admin_logged_in' in session:
        item = PortfolioItem.query.get_or_404(id)
        content = SiteContent.query.first()
        portfolio_items = PortfolioItem.query.all()
        disciplines = Discipline.query.all()
        industries = Industry.query.all()
        scroll_depth_stats = db.session.query(
            db.func.avg(Visitor.scroll_depth).label('avg_scroll'),
            db.func.max(Visitor.scroll_depth).label('max_scroll'),
            db.func.min(Visitor.scroll_depth).label('min_scroll'),
            db.func.avg(Visitor.session_duration).label('avg_duration')
        ).first()
        recent_visitors = Visitor.query.order_by(Visitor.timestamp.desc()).limit(5).all()
        return render_template('admin.html', 
                            content=content, 
                            portfolio_items=portfolio_items, 
                            disciplines=disciplines, 
                            industries=industries, 
                            edit_item=item, 
                            active_tab='add',
                            scroll_depth_stats=scroll_depth_stats,
                            recent_visitors=recent_visitors)
    return redirect(url_for('admin_login'))

@app.route('/admin/add_item', methods=['POST'])
def add_item():
    if 'admin_logged_in' in session:
        filename = None
        if 'image' in request.files and request.files['image'].filename:
            file = request.files['image']
            filename = secure_filename(file.filename)
            os.makedirs(app.config['UPLOAD_FOLDER'], exist_ok=True)
            file.save(os.path.join(app.config['UPLOAD_FOLDER'], filename))
        
        item = PortfolioItem(
            title=request.form.get('title'),
            description=request.form.get('description'),
            image=filename or 'default.jpg',
            disciplines=json.dumps(request.form.getlist('disciplines')),
            industries=json.dumps(request.form.getlist('industries')),
            tags=json.dumps([tag.strip() for tag in request.form.get('tags', '').split(',') if tag.strip()]),
            nda=True if request.form.get('nda') else False,
            project_url=request.form.get('url'),
            github_url=request.form.get('github_url'),
            year=int(request.form.get('year')) if request.form.get('year') else None,
            status=request.form.get('status', 'completed')
        )
        
        db.session.add(item)
        db.session.commit()
        flash('Portfolio item added successfully', 'success')
    return redirect(url_for('admin_portfolio'))

@app.route('/admin/update_item/<int:id>', methods=['POST'])
def update_item(id):
    if 'admin_logged_in' in session:
        item = PortfolioItem.query.get_or_404(id)
        item.title = request.form.get('title')
        item.description = request.form.get('description')
        item.disciplines = json.dumps(request.form.getlist('disciplines'))
        item.industries = json.dumps(request.form.getlist('industries'))
        item.tags = json.dumps([tag.strip() for tag in request.form.get('tags', '').split(',') if tag.strip()])
        item.nda = True if request.form.get('nda') else False
        item.project_url = request.form.get('url')
        item.github_url = request.form.get('github_url')
        item.year = int(request.form.get('year')) if request.form.get('year') else None
        item.status = request.form.get('status', 'completed')
        
        if 'image' in request.files and request.files['image'].filename:
            file = request.files['image']
            filename = secure_filename(file.filename)
            os.makedirs(app.config['UPLOAD_FOLDER'], exist_ok=True)
            file.save(os.path.join(app.config['UPLOAD_FOLDER'], filename))
            item.image = filename
        
        db.session.commit()
        flash('Portfolio item updated successfully', 'success')
    return redirect(url_for('admin_portfolio'))

@app.route('/admin/delete_item/<int:id>')
def delete_item(id):
    if 'admin_logged_in' in session:
        item = PortfolioItem.query.get_or_404(id)
        if item.image and item.image != 'default.jpg':
            try: 
                os.remove(os.path.join(app.config['UPLOAD_FOLDER'], item.image))
            except: 
                pass
        db.session.delete(item)
        db.session.commit()
        flash('Portfolio item deleted successfully', 'success')
    return redirect(url_for('admin_portfolio'))

@app.route('/submit_contact', methods=['POST'])
def submit_contact():
    try:
        data = request.json
        content = SiteContent.query.first()
        msg = Message(
            subject=f"New Contact Form Submission: {data['subject']}",
            recipients=[content.contact_email],
            body=f"Name: {data['name']}\nEmail: {data['email']}\nSubject: {data['subject']}\nMessage: {data['message']}"
        )
        mail.send(msg)
        return jsonify({'success': True})
    except Exception as e: 
        return jsonify({'success': False, 'error': str(e)})

@app.route('/admin/change_password', methods=['POST'])
def change_password():
    if 'admin_logged_in' in session:
        current_password = request.form.get('current_password')
        new_password = request.form.get('new_password')
        confirm_password = request.form.get('confirm_password')
        admin = Admin.query.filter_by(username='admin').first()
        
        if not check_password_hash(admin.password, current_password):
            flash('Current password is incorrect', 'error')
            return redirect(url_for('admin_options'))
        
        if new_password != confirm_password:
            flash('New passwords do not match', 'error')
            return redirect(url_for('admin_options'))
        
        if len(new_password) < 6:
            flash('Password must be at least 6 characters long', 'error')
            return redirect(url_for('admin_options'))
        
        admin.password = generate_password_hash(new_password)
        db.session.commit()
        flash('Password changed successfully', 'success')
    return redirect(url_for('admin_options'))

@app.route('/admin/bulk_delete', methods=['POST'])
def bulk_delete():
    if 'admin_logged_in' in session:
        item_ids = request.form.getlist('item_ids')
        if item_ids:
            items = PortfolioItem.query.filter(PortfolioItem.id.in_(item_ids)).all()
            for item in items:
                if item.image and item.image != 'default.jpg':
                    try: 
                        os.remove(os.path.join(app.config['UPLOAD_FOLDER'], item.image))
                    except: 
                        pass
                db.session.delete(item)
            db.session.commit()
            flash(f'{len(items)} items deleted successfully', 'success')
        else: 
            flash('No items selected for deletion', 'error')
    return redirect(url_for('admin_portfolio'))

@app.template_filter('from_json')
def from_json_filter(value):
    try: 
        return json.loads(value) if value else []
    except (json.JSONDecodeError, TypeError): 
        return []

@app.template_filter('get_discipline_color')
def get_discipline_color(discipline_name):
    discipline = Discipline.query.filter_by(name=discipline_name).first()
    return discipline.color if discipline else '#3b82f6'

@app.template_filter('get_industry_color')
def get_industry_color(industry_name):
    industry = Industry.query.filter_by(name=industry_name).first()
    return industry.color if industry else '#10b981'

@app.template_filter('get_discipline_display')
def get_discipline_display(discipline_name):
    discipline = Discipline.query.filter_by(name=discipline_name).first()
    return discipline.display_name if discipline else discipline_name

@app.template_filter('get_industry_display')
def get_industry_display(industry_name):
    industry = Industry.query.filter_by(name=industry_name).first()
    return industry.display_name if industry else industry_name

@app.errorhandler(404)
def not_found_error(error): 
    return render_template('404.html'), 404

@app.errorhandler(500)
def internal_error(error):
    db.session.rollback()
    return render_template('500.html'), 500

@socketio.on('connect')
def handle_connect(auth):
    if 'admin_logged_in' in session:
        update_visitor_stats()

@socketio.on('disconnect')
def handle_disconnect():
    session_id = session.get('session_id')
    if session_id and session_id in active_sessions:
        del active_sessions[session_id]
    
    visitor_id = session.get('visitor_id')
    if visitor_id:
        visitor = Visitor.query.get(visitor_id)
        if visitor:
            visitor.is_active = False
            if 'visit_start' in session:
                visitor.session_duration = datetime.now(timezone.utc).timestamp() - session['visit_start']
            db.session.commit()
    
    if 'admin_logged_in' in session:
        update_visitor_stats()

if __name__ == '__main__':
    with app.app_context():
        db.create_all()
        create_admin()
        create_default_content()
    
    if not os.path.exists(app.config['UPLOAD_FOLDER']):
        os.makedirs(app.config['UPLOAD_FOLDER'])
    
    def run_check_inactive():
        while True:
            check_inactive_visitors()
            time.sleep(60)
    
    import threading
    thread = threading.Thread(target=run_check_inactive)
    thread.daemon = True
    thread.start()
    
    socketio.run(app, host='0.0.0.0', port=int(os.getenv('PORT', 5000)))