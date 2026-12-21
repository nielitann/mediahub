from flask import Flask, render_template, request, jsonify, send_from_directory, session, redirect, url_for, flash
from flask_sqlalchemy import SQLAlchemy
try:
    import pymysql
    pymysql.install_as_MySQLdb()
except ImportError:
    pass
from werkzeug.security import generate_password_hash, check_password_hash
from werkzeug.utils import secure_filename
from functools import wraps
import os
import requests
from datetime import datetime, timedelta, timezone
import logging
import time
import random
from urllib.parse import urlparse
import re
import html
import secrets
import smtplib
from email.mime.text import MIMEText
from email.mime.multipart import MIMEMultipart
from email.utils import formatdate
import json
from config import Config

app = Flask(__name__)
app.config.from_object(Config)

ALLOWED_EXTENSIONS = {'png', 'jpg', 'jpeg', 'gif', 'webp'}
ALLOWED_IMAGE_EXTENSIONS = {'png', 'jpg', 'jpeg', 'gif', 'webp'}

logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s %(levelname)s %(name)s %(message)s',
    handlers=[
        logging.FileHandler('app.log'),
        logging.StreamHandler()
    ]
)
logger = logging.getLogger(__name__)

db = SQLAlchemy(app)

class AdminUser(db.Model):
    __tablename__ = 'admin_users'
    id = db.Column(db.Integer, primary_key=True)
    username = db.Column(db.String(80), unique=True, nullable=False)
    password_hash = db.Column(db.String(256), nullable=False)
    email = db.Column(db.String(120))
    full_name = db.Column(db.String(100))
    is_active = db.Column(db.Boolean, default=True)
    is_superadmin = db.Column(db.Boolean, default=False)
    created_at = db.Column(db.DateTime, default=lambda: datetime.now(timezone.utc).replace(tzinfo=None))
    last_login = db.Column(db.DateTime)
    
    def set_password(self, password):
        self.password_hash = generate_password_hash(password)
    
    def check_password(self, password):
        return check_password_hash(self.password_hash, password)

class VKPost(db.Model):
    __tablename__ = 'vk_posts'
    id = db.Column(db.Integer, primary_key=True)
    post_id = db.Column(db.Integer, unique=True, nullable=False)
    owner_id = db.Column(db.Integer, nullable=False)
    text = db.Column(db.Text)
    media_type = db.Column(db.String(50))
    media_urls = db.Column(db.Text, default='[]')
    local_media_files = db.Column(db.Text, default='[]')
    video_files = db.Column(db.Text, default='[]')
    video_player_urls = db.Column(db.Text, default='[]')
    date = db.Column(db.DateTime, nullable=False)
    views = db.Column(db.Integer, default=0)
    likes = db.Column(db.Integer, default=0)
    reposts = db.Column(db.Integer, default=0)
    comments = db.Column(db.Integer, default=0)
    is_active = db.Column(db.Boolean, default=True)
    created_at = db.Column(db.DateTime, default=lambda: datetime.now(timezone.utc).replace(tzinfo=None))
    updated_at = db.Column(db.DateTime, default=lambda: datetime.now(timezone.utc).replace(tzinfo=None), 
                          onupdate=lambda: datetime.now(timezone.utc).replace(tzinfo=None))
    
    def get_media_urls(self):
        return json.loads(self.media_urls) if self.media_urls else []
    
    def set_media_urls(self, value):
        self.media_urls = json.dumps(value) if value else '[]'
    
    def get_video_player_urls(self):
        return json.loads(self.video_player_urls) if self.video_player_urls else []
    
    def set_video_player_urls(self, value):
        self.video_player_urls = json.dumps(value) if value else '[]'

class Work(db.Model):
    __tablename__ = 'works'
    id = db.Column(db.Integer, primary_key=True)
    title = db.Column(db.String(200), nullable=False)
    description = db.Column(db.Text, nullable=False)
    image_filename = db.Column(db.String(200), nullable=False)
    created_at = db.Column(db.DateTime, default=lambda: datetime.now(timezone.utc).replace(tzinfo=None))
    updated_at = db.Column(db.DateTime, default=lambda: datetime.now(timezone.utc).replace(tzinfo=None))
    is_active = db.Column(db.Boolean, default=True)

class HeroSlide(db.Model):
    __tablename__ = 'hero_slides'
    id = db.Column(db.Integer, primary_key=True)
    title = db.Column(db.String(200))
    description = db.Column(db.Text)
    image_filename = db.Column(db.String(200), nullable=False)
    order = db.Column(db.Integer, default=0)
    is_active = db.Column(db.Boolean, default=True)
    created_at = db.Column(db.DateTime, default=lambda: datetime.now(timezone.utc).replace(tzinfo=None))

class Feedback(db.Model):
    __tablename__ = 'feedback'
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(100), nullable=False)
    phone = db.Column(db.String(20), nullable=False)
    ip_address = db.Column(db.String(45))
    user_agent = db.Column(db.Text)
    created_at = db.Column(db.DateTime, default=lambda: datetime.now(timezone.utc).replace(tzinfo=None))
    is_processed = db.Column(db.Boolean, default=False)
    email_sent = db.Column(db.Boolean, default=False)
    email_sent_at = db.Column(db.DateTime)

def admin_required(f):
    @wraps(f)
    def decorated_function(*args, **kwargs):
        if not session.get('admin_logged_in'):
            return redirect(url_for('admin_login'))
        return f(*args, **kwargs)
    return decorated_function

def superadmin_required(f):
    @wraps(f)
    def decorated_function(*args, **kwargs):
        if not session.get('admin_logged_in') or not session.get('is_superadmin'):
            flash('Требуются права суперадминистратора', 'error')
            return redirect(url_for('admin_dashboard'))
        return f(*args, **kwargs)
    return decorated_function

def allowed_file(filename, allowed_extensions=None):
    if allowed_extensions is None:
        allowed_extensions = ALLOWED_EXTENSIONS
    return '.' in filename and \
           filename.rsplit('.', 1)[1].lower() in allowed_extensions

def generate_unique_filename(original_filename, subfolder):
    name, ext = os.path.splitext(secure_filename(original_filename))
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S_%f")
    random_str = secrets.token_hex(4)
    return f"{subfolder}_{timestamp}_{random_str}{ext}"

def save_uploaded_file(file, subfolder):
    if file and allowed_file(file.filename):
        filename = generate_unique_filename(file.filename, subfolder)
        
        upload_path = os.path.join(app.config['UPLOAD_FOLDER'], subfolder)
        os.makedirs(upload_path, exist_ok=True)
        
        file_path = os.path.join(upload_path, filename)
        file.save(file_path)
        
        return filename
    return None

def delete_uploaded_file(filename, subfolder):
    if filename:
        file_path = os.path.join(app.config['UPLOAD_FOLDER'], subfolder, filename)
        if os.path.exists(file_path):
            os.remove(file_path)
            return True
    return False

def validate_name(name):
    if not name or len(name.strip()) < 2:
        return False
    if not re.match(r'^[a-zA-Zа-яА-ЯёЁ\s\-]{2,100}$', name.strip()):
        return False
    return True

def validate_phone(phone):
    if not phone:
        return False
    clean_phone = re.sub(r'\D', '', phone)
    if len(clean_phone) < 10:
        return False
    return True

def sanitize_input(text):
    if not text:
        return ''
    return html.escape(text.strip())

class EmailService:
    def __init__(self):
        self.mail_server = app.config['MAIL_SERVER']
        self.mail_port = app.config['MAIL_PORT']
        self.mail_username = app.config['MAIL_USERNAME']
        self.mail_password = app.config['MAIL_PASSWORD']
        self.mail_from_name = app.config['MAIL_FROM_NAME']
        self.mail_recipients = app.config['MAIL_RECIPIENTS']
        self.use_ssl = app.config['MAIL_USE_SSL']
        self.use_tls = app.config.get('MAIL_USE_TLS', False)
    
    def send_feedback_notification(self, feedback_data):
        try:
            subject = f"📝 Новая заявка с сайта Медиацентра - {feedback_data['name']}"
            
            html_content = f"""
            <!DOCTYPE html>
            <html>
            <head>
                <meta charset="utf-8">
                <style>
                    body {{ font-family: Arial, sans-serif; line-height: 1.6; color: #333; }}
                    .container {{ max-width: 600px; margin: 0 auto; padding: 20px; }}
                    .header {{ background: linear-gradient(135deg, #8a6eff, #6a45ff); color: white; padding: 20px; text-align: center; border-radius: 10px 10px 0 0; }}
                    .content {{ background: #f9f9f9; padding: 20px; border-radius: 0 0 10px 10px; }}
                    .info-item {{ margin-bottom: 15px; padding: 10px; background: white; border-radius: 5px; border-left: 4px solid #8a6eff; }}
                    .label {{ font-weight: bold; color: #6a45ff; }}
                    .footer {{ margin-top: 20px; text-align: center; color: #666; font-size: 12px; }}
                </style>
            </head>
            <body>
                <div class="container">
                    <div class="header">
                        <h1>🎬 Новая заявка с сайта</h1>
                        <p>Медиацентр Ногинский колледж</p>
                    </div>
                    <div class="content">
                        <div class="info-item">
                            <span class="label">👤 Имя:</span> {feedback_data['name']}
                        </div>
                        <div class="info-item">
                            <span class="label">📞 Телефон:</span> {feedback_data['phone']}
                        </div>
                        <div class="info-item">
                            <span class="label">🕒 Дата подачи:</span> {feedback_data['created_at']}
                        </div>
                        <div class="info-item">
                            <span class="label">🌐 IP-адрес:</span> {feedback_data.get('ip_address', 'Не указан')}
                        </div>
                    </div>
                    <div class="footer">
                        <p>Это автоматическое уведомление от системы сайта Медиацентра.</p>
                        <p>Не отвечайте на это письмо.</p>
                    </div>
                </div>
            </body>
            </html>
            """
            
            text_content = f"""
            Новая заявка с сайта Медиацентра Ногинский колледж
            
            Имя: {feedback_data['name']}
            Телефон: {feedback_data['phone']}
            Дата подачи: {feedback_data['created_at']}
            IP-адрес: {feedback_data.get('ip_address', 'Не указан')}
            
            Это автоматическое уведомление. Не отвечайте на это письмо.
            """
            
            success = self._send_email(
                subject=subject,
                html_content=html_content,
                text_content=text_content
            )
            
            if success:
                logger.info(f"Уведомление о заявке отправлено на {', '.join(self.mail_recipients)}")
                return True
            else:
                logger.error("Не удалось отправить уведомление о заявке")
                return False
                
        except Exception as e:
            logger.error(f"Ошибка при отправке email: {e}")
            return False
    
    def _send_email(self, subject, html_content, text_content):
        try:
            msg = MIMEMultipart('alternative')
            msg['Subject'] = subject
            msg['From'] = f"{self.mail_from_name} <{self.mail_username}>"
            msg['To'] = ', '.join(self.mail_recipients)
            msg['Date'] = formatdate(localtime=True)
            
            part1 = MIMEText(text_content, 'plain', 'utf-8')
            part2 = MIMEText(html_content, 'html', 'utf-8')
            
            msg.attach(part1)
            msg.attach(part2)
            
            if self.use_ssl:
                with smtplib.SMTP_SSL(self.mail_server, self.mail_port) as server:
                    server.login(self.mail_username, self.mail_password)
                    server.send_message(msg)
            else:
                with smtplib.SMTP(self.mail_server, self.mail_port) as server:
                    if self.use_tls:
                        server.starttls()
                    server.login(self.mail_username, self.mail_password)
                    server.send_message(msg)
            
            return True
            
        except Exception as e:
            logger.error(f"Ошибка SMTP: {e}")
            return False

email_service = EmailService()

class VKService:
    def __init__(self):
        self.base_url = "https://api.vk.com/method"
        self.service_token = app.config['VK_SERVICE_TOKEN']
        self.group_id = app.config['VK_GROUP_ID']
        self.api_version = app.config['VK_API_VERSION']
    
    def get_group_posts(self, limit=10):
        try:
            real_posts = self._get_posts_from_vk_api(limit)
            if real_posts:
                logger.info(f"Успешно получено {len(real_posts)} постов из VK")
                return real_posts
            
            db_posts = self._get_posts_from_db(limit)
            if db_posts:
                logger.info(f"Используем {len(db_posts)} постов из базы данных")
                return db_posts
            
            logger.warning("Используем тестовые данные")
            return self._generate_test_posts(limit)
            
        except Exception as e:
            logger.error(f"Ошибка получения постов VK: {e}")
            return self._generate_test_posts(limit)
    
    def _get_posts_from_vk_api(self, limit):
        try:
            url = f"{self.base_url}/wall.get"
            params = {
                'domain': self.group_id,
                'count': limit,
                'access_token': self.service_token,
                'v': self.api_version,
                'extended': 1
            }
            
            response = requests.get(url, params=params, timeout=10)
            
            if response.status_code != 200:
                logger.error(f"HTTP ошибка: {response.status_code}")
                return None
            
            data = response.json()
            
            if 'error' in data:
                error = data['error']
                logger.error(f"VK API ошибка: {error.get('error_code')} - {error.get('error_msg')}")
                return None
            
            if 'response' not in data:
                logger.error("Нет response в ответе VK")
                return None
            
            posts_data = data['response']['items']
            processed_posts = []
            
            for post in posts_data:
                try:
                    processed_post = self._process_vk_post(post)
                    if processed_post:
                        processed_posts.append(processed_post)
                except Exception as e:
                    logger.error(f"Ошибка обработки поста: {e}")
                    continue
            
            if processed_posts:
                self._save_posts_to_db(processed_posts)
            
            return processed_posts
            
        except Exception as e:
            logger.error(f"Ошибка VK API: {e}")
            return None
    
    def _process_vk_post(self, post):
        try:
            post_id = post['id']
            owner_id = post['owner_id']
            text = post.get('text', '').strip()
            date = datetime.fromtimestamp(post['date'], timezone.utc).replace(tzinfo=None)
            
            if not text and not post.get('attachments'):
                return None
            
            views = post.get('views', {}).get('count', 0)
            likes = post.get('likes', {}).get('count', 0)
            reposts = post.get('reposts', {}).get('count', 0)
            comments = post.get('comments', {}).get('count', 0)
            
            media_data = self._extract_media(post)
            
            processed_media_urls = []
            video_player_urls = []
            
            for media_url in media_data['urls']:
                if media_url.startswith('http'):
                    processed_media_urls.append(media_url)
            
            for video_url in media_data.get('video_player_urls', []):
                if video_url.startswith('http'):
                    video_player_urls.append(video_url)
            
            return {
                'post_id': post_id,
                'owner_id': owner_id,
                'text': text,
                'media_type': media_data['type'],
                'media_urls': processed_media_urls,
                'local_media_files': [],
                'video_files': [],
                'video_player_urls': video_player_urls,
                'date': date,
                'views': views,
                'likes': likes,
                'reposts': reposts,
                'comments': comments
            }
            
        except Exception as e:
            logger.error(f"Ошибка обработки поста {post.get('id', 'unknown')}: {e}")
            return None
    
    def _extract_media(self, post):
        media_urls = []
        video_player_urls = []
        has_photos = False
        has_videos = False
        has_links = False
        
        attachments = post.get('attachments', [])
        
        for attachment in attachments:
            attachment_type = attachment['type']
            
            if attachment_type == 'photo':
                photo = attachment['photo']
                sizes = photo.get('sizes', [])
                if sizes:
                    best_size = max(sizes, key=lambda x: x.get('width', 0) * x.get('height', 0))
                    media_urls.append(best_size['url'])
                    has_photos = True
            
            elif attachment_type == 'video':
                video = attachment['video']
                video_id = video['id']
                owner_id = video['owner_id']
                access_key = video.get('access_key', '')
                
                iframe_url = f"https://vk.com/video_ext.php?oid={owner_id}&id={video_id}&hash={access_key}"
                video_player_urls.append(iframe_url)
                
                image = video.get('image')
                if image and isinstance(image, list):
                    best_image = max(image, key=lambda x: x.get('width', 0) * x.get('height', 0))
                    media_urls.append(best_image['url'])
                else:
                    media_urls.append('https://via.placeholder.com/600x400/251440/ffffff?text=Video+Preview')
                
                has_videos = True
            
            elif attachment_type == 'link':
                link = attachment['link']
                if 'photo' in link:
                    photo = link['photo']
                    sizes = photo.get('sizes', [])
                    if sizes:
                        best_size = max(sizes, key=lambda x: x.get('width', 0) * x.get('height', 0))
                        media_urls.append(best_size['url'])
                has_links = True
        
        if has_photos and has_videos:
            media_type = 'mixed'
        elif len(media_urls) > 1 and has_photos:
            media_type = 'album'
        elif has_videos:
            media_type = 'video'
        elif has_photos:
            media_type = 'photo'
        elif has_links:
            media_type = 'link'
        else:
            media_type = 'text'
        
        result = {'type': media_type, 'urls': media_urls}
        if video_player_urls:
            result['video_player_urls'] = video_player_urls
        
        return result
    
    def _get_posts_from_db(self, limit):
        try:
            posts = VKPost.query.filter_by(is_active=True)\
                .order_by(VKPost.date.desc())\
                .limit(limit)\
                .all()
            
            result = []
            for post in posts:
                result.append({
                    'post_id': post.post_id,
                    'owner_id': post.owner_id,
                    'text': post.text,
                    'media_type': post.media_type,
                    'media_urls': json.loads(post.media_urls) if post.media_urls else [],
                    'local_media_files': [],
                    'video_files': [],
                    'video_player_urls': json.loads(post.video_player_urls) if post.video_player_urls else [],
                    'date': post.date,
                    'views': post.views,
                    'likes': post.likes,
                    'reposts': post.reposts,
                    'comments': post.comments
                })
            
            return result
            
        except Exception as e:
            logger.error(f"Ошибка получения постов из БД: {e}")
            return None
    
    def _generate_test_posts(self, limit):
        test_posts_data = [
            {
                'text': '🎬 Съемки нового выпуска студенческих новостей\n\nНаша команда активно работает над созданием нового выпуска студенческих новостей. Ждите скоро на наших каналах!',
                'type': 'video',
                'image': 'https://via.placeholder.com/600x400/251440/ffffff?text=Video+1',
                'views': 345,
                'likes': 28,
                'reposts': 5,
                'comments': 12
            },
            {
                'text': '📸 Фотопрогулка по осеннему колледжу\n\nЗахватывающие моменты осенней фотосессии на территории нашего колледжа. Листья, улыбки и творчество!',
                'type': 'album',
                'image': 'https://via.placeholder.com/600x400/8a6eff/ffffff?text=Photo+1',
                'views': 521,
                'likes': 45,
                'reposts': 8,
                'comments': 23
            },
            {
                'text': '🚀 Запускаем новый медиапроект!\n\nСовсем скоро мы представим вам новый формат студенческого контента. Следите за обновлениями!',
                'type': 'text',
                'image': None,
                'views': 289,
                'likes': 32,
                'reposts': 3,
                'comments': 15
            },
            {
                'text': '📹 Смешанный контент: фото и видео\n\nВ этом посте собраны лучшие моменты с наших последних мероприятий - и фото, и видео материалы!',
                'type': 'mixed',
                'image': 'https://via.placeholder.com/600x400/ff6b6b/ffffff?text=Mixed+Content',
                'views': 421,
                'likes': 38,
                'reposts': 7,
                'comments': 18
            }
        ]
        
        test_posts = []
        base_id = int(time.time()) % 100000
        
        for i in range(min(limit, len(test_posts_data))):
            post_info = test_posts_data[i]
            
            media_urls = []
            if post_info['type'] in ['album', 'mixed']:
                for j in range(3):
                    media_urls.append(f'https://via.placeholder.com/600x400/{random.choice(["251440", "8a6eff", "ff6b6b"])}/ffffff?text=Photo+{j+1}')
            elif post_info['image']:
                media_urls = [post_info['image']]
            
            video_player_urls = []
            if post_info['type'] in ['video', 'mixed']:
                video_player_urls.append('https://vk.com/video_ext.php?oid=-123456&id=456239020&hash=abc123def')
            
            post = {
                'post_id': base_id + i,
                'owner_id': -123456,
                'text': post_info['text'],
                'media_type': post_info['type'],
                'media_urls': media_urls,
                'local_media_files': [],
                'video_files': [],
                'video_player_urls': video_player_urls,
                'date': datetime.now(timezone.utc).replace(tzinfo=None) - timedelta(days=i),
                'views': post_info['views'],
                'likes': post_info['likes'],
                'reposts': post_info['reposts'],
                'comments': post_info['comments']
            }
            test_posts.append(post)
        
        return test_posts
    
    def _save_posts_to_db(self, posts):
        try:
            for post_data in posts:
                existing_post = VKPost.query.filter_by(post_id=post_data['post_id']).first()
                
                if existing_post:
                    existing_post.text = post_data['text']
                    existing_post.media_type = post_data['media_type']
                    existing_post.media_urls = json.dumps(post_data['media_urls'])
                    existing_post.video_player_urls = json.dumps(post_data.get('video_player_urls', []))
                    existing_post.date = post_data['date']
                    existing_post.views = post_data['views']
                    existing_post.likes = post_data['likes']
                    existing_post.reposts = post_data['reposts']
                    existing_post.comments = post_data['comments']
                    existing_post.updated_at = datetime.now(timezone.utc).replace(tzinfo=None)
                else:
                    post_data['media_urls'] = json.dumps(post_data['media_urls'])
                    post_data['video_player_urls'] = json.dumps(post_data.get('video_player_urls', []))
                    post_data['local_media_files'] = json.dumps(post_data.get('local_media_files', []))
                    post_data['video_files'] = json.dumps(post_data.get('video_files', []))
                    new_post = VKPost(**post_data)
                    db.session.add(new_post)
            
            db.session.commit()
            logger.info("Посты сохранены в базу данных")
            
        except Exception as e:
            logger.error(f"Ошибка сохранения постов в БД: {e}")
            db.session.rollback()

vk_service = VKService()

@app.route('/admin/login', methods=['GET', 'POST'])
def admin_login():
    if session.get('admin_logged_in'):
        return redirect(url_for('admin_dashboard'))
    
    if request.method == 'POST':
        username = sanitize_input(request.form.get('username', ''))
        password = request.form.get('password', '')
        
        if not username or not password:
            return render_template('admin_login.html', error='Заполните все поля')
        
        try:
            user = AdminUser.query.filter_by(username=username, is_active=True).first()
            
            if user and user.check_password(password):
                session['admin_logged_in'] = True
                session['admin_id'] = user.id
                session['admin_username'] = user.username
                session['is_superadmin'] = user.is_superadmin
                
                user.last_login = datetime.now(timezone.utc).replace(tzinfo=None)
                db.session.commit()
                
                logger.info(f"Успешный вход администратора: {username}")
                return redirect(url_for('admin_dashboard'))
            else:
                logger.warning(f"Неудачная попытка входа: {username}")
                return render_template('admin_login.html', error='Неверные учетные данные')
                
        except Exception as e:
            logger.error(f"Ошибка аутентификации: {e}")
            return render_template('admin_login.html', error='Ошибка системы. Попробуйте позже.')
    
    return render_template('admin_login.html')

@app.route('/admin/logout')
def admin_logout():
    session.clear()
    return redirect(url_for('index'))

@app.route('/admin/dashboard')
@admin_required
def admin_dashboard():
    stats = {
        'works_count': Work.query.filter_by(is_active=True).count(),
        'slides_count': HeroSlide.query.filter_by(is_active=True).count(),
        'feedback_count': Feedback.query.filter_by(is_processed=False).count(),
        'vk_posts_count': VKPost.query.filter_by(is_active=True).count(),
    }
    
    recent_feedback = Feedback.query.filter_by(is_processed=False)\
        .order_by(Feedback.created_at.desc())\
        .limit(5)\
        .all()
    
    return render_template('admin_dashboard.html', 
                         stats=stats, 
                         recent_feedback=recent_feedback,
                         is_superadmin=session.get('is_superadmin', False))

@app.route('/admin/works/')
@app.route('/admin/works')
@admin_required
def admin_works():
    works = Work.query.filter_by(is_active=True).order_by(Work.created_at.desc()).all()
    return render_template('admin_works.html', works=works)

@app.route('/admin/works/create', methods=['GET', 'POST'])
@admin_required
def create_work():
    if request.method == 'POST':
        try:
            title = sanitize_input(request.form.get('title', ''))
            description = sanitize_input(request.form.get('description', ''))
            image_file = request.files.get('image_file')
            
            if not title or not description:
                flash('Заполните все обязательные поля', 'error')
                return render_template('admin_work_form.html')
            
            if not image_file or not allowed_file(image_file.filename):
                flash('Загрузите корректное изображение', 'error')
                return render_template('admin_work_form.html')
            
            filename = save_uploaded_file(image_file, 'works')
            if not filename:
                flash('Ошибка при сохранении файла', 'error')
                return render_template('admin_work_form.html')
            
            new_work = Work(
                title=title,
                description=description,
                image_filename=filename
            )
            
            db.session.add(new_work)
            db.session.commit()
            
            flash('Работа успешно создана', 'success')
            return redirect(url_for('admin_works'))
            
        except Exception as e:
            db.session.rollback()
            logger.error(f"Ошибка создания работы: {e}")
            flash('Произошла ошибка при создании работы', 'error')
    
    return render_template('admin_work_form.html')

@app.route('/admin/works/<int:id>/edit', methods=['GET', 'POST'])
@admin_required
def edit_work(id):
    work = Work.query.get_or_404(id)
    
    if request.method == 'POST':
        try:
            work.title = sanitize_input(request.form.get('title', ''))
            work.description = sanitize_input(request.form.get('description', ''))
            image_file = request.files.get('image_file')
            
            if not work.title or not work.description:
                flash('Заполните все обязательные поля', 'error')
                return render_template('admin_work_form.html', work=work)
            
            if image_file and allowed_file(image_file.filename):
                delete_uploaded_file(work.image_filename, 'works')
                
                filename = save_uploaded_file(image_file, 'works')
                if filename:
                    work.image_filename = filename
            
            work.updated_at = datetime.now(timezone.utc).replace(tzinfo=None)
            db.session.commit()
            
            flash('Работа успешно обновлена', 'success')
            return redirect(url_for('admin_works'))
            
        except Exception as e:
            db.session.rollback()
            logger.error(f"Ошибка редактирования работы: {e}")
            flash('Произошла ошибка при обновлении работы', 'error')
    
    return render_template('admin_work_form.html', work=work)

@app.route('/admin/works/<int:id>/delete', methods=['POST'])
@admin_required
def delete_work(id):
    try:
        work = Work.query.get_or_404(id)
        delete_uploaded_file(work.image_filename, 'works')
        db.session.delete(work)
        db.session.commit()
        flash('Работа успешно удалена', 'success')
    except Exception as e:
        db.session.rollback()
        logger.error(f"Ошибка удаления работы: {e}")
        flash('Произошла ошибка при удалении работы', 'error')
    
    return redirect(url_for('admin_works'))

@app.route('/admin/heroslide/')
@app.route('/admin/heroslide')
@admin_required
def admin_heroslide():
    slides = HeroSlide.query.filter_by(is_active=True).order_by(HeroSlide.order).all()
    return render_template('admin_heroslide.html', slides=slides)

@app.route('/admin/heroslide/create', methods=['GET', 'POST'])
@admin_required
def create_heroslide():
    if request.method == 'POST':
        try:
            title = sanitize_input(request.form.get('title', ''))
            description = sanitize_input(request.form.get('description', ''))
            order = int(request.form.get('order', 0))
            image_file = request.files.get('image_file')
            
            if not image_file or not allowed_file(image_file.filename):
                flash('Загрузите корректное изображение', 'error')
                return render_template('admin_heroslide_form.html')
            
            filename = save_uploaded_file(image_file, 'slides')
            if not filename:
                flash('Ошибка при сохранении файла', 'error')
                return render_template('admin_heroslide_form.html')
            
            new_slide = HeroSlide(
                title=title,
                description=description,
                image_filename=filename,
                order=order
            )
            
            db.session.add(new_slide)
            db.session.commit()
            
            flash('Слайд успешно создан', 'success')
            return redirect(url_for('admin_heroslide'))
            
        except Exception as e:
            db.session.rollback()
            logger.error(f"Ошибка создания слайда: {e}")
            flash('Произошла ошибка при создании слайда', 'error')
    
    return render_template('admin_heroslide_form.html')

@app.route('/admin/heroslide/<int:id>/edit', methods=['GET', 'POST'])
@admin_required
def edit_heroslide(id):
    slide = HeroSlide.query.get_or_404(id)
    
    if request.method == 'POST':
        try:
            slide.title = sanitize_input(request.form.get('title', ''))
            slide.description = sanitize_input(request.form.get('description', ''))
            slide.order = int(request.form.get('order', 0))
            image_file = request.files.get('image_file')
            
            if image_file and allowed_file(image_file.filename):
                delete_uploaded_file(slide.image_filename, 'slides')
                
                filename = save_uploaded_file(image_file, 'slides')
                if filename:
                    slide.image_filename = filename
            
            db.session.commit()
            
            flash('Слайд успешно обновлен', 'success')
            return redirect(url_for('admin_heroslide'))
            
        except Exception as e:
            db.session.rollback()
            logger.error(f"Ошибка редактирования слайда: {e}")
            flash('Произошла ошибка при обновлении слайда', 'error')
    
    return render_template('admin_heroslide_form.html', slide=slide)

@app.route('/admin/heroslide/<int:id>/delete', methods=['POST'])
@admin_required
def delete_heroslide(id):
    try:
        slide = HeroSlide.query.get_or_404(id)
        delete_uploaded_file(slide.image_filename, 'slides')
        db.session.delete(slide)
        db.session.commit()
        flash('Слайд успешно удален', 'success')
    except Exception as e:
        db.session.rollback()
        logger.error(f"Ошибка удаления слайда: {e}")
        flash('Произошла ошибка при удалении слайда', 'error')
    
    return redirect(url_for('admin_heroslide'))

@app.route('/admin/feedback/')
@app.route('/admin/feedback')
@admin_required
def admin_feedback():
    filter_type = request.args.get('filter', 'new')
    all_feedback = Feedback.query.order_by(Feedback.created_at.desc()).all()
    if filter_type == 'processed':
        feedback_list = [f for f in all_feedback if f.is_processed]
    elif filter_type == 'all':
        feedback_list = all_feedback
    else:
        feedback_list = [f for f in all_feedback if not f.is_processed]
    return render_template('admin_feedback.html', feedback_list=feedback_list, all_feedback=all_feedback, current_filter=filter_type)

@app.route('/admin/feedback/<int:id>/process', methods=['POST'])
@admin_required
def process_feedback(id):
    try:
        feedback = Feedback.query.get_or_404(id)
        feedback.is_processed = True
        db.session.commit()
        flash('Заявка отмечена как обработанная', 'success')
    except Exception as e:
        db.session.rollback()
        logger.error(f"Ошибка обработки заявки: {e}")
        flash('Произошла ошибка при обработке заявки', 'error')
    
    return redirect(url_for('admin_feedback'))

@app.route('/admin/feedback/<int:id>/resend_email', methods=['POST'])
@admin_required
def resend_feedback_email(id):
    try:
        feedback = Feedback.query.get_or_404(id)
        
        feedback_data = {
            'name': feedback.name,
            'phone': feedback.phone,
            'created_at': feedback.created_at.strftime('%d.%m.%Y %H:%M'),
            'ip_address': feedback.ip_address or 'Не указан'
        }
        
        success = email_service.send_feedback_notification(feedback_data)
        
        if success:
            feedback.email_sent = True
            feedback.email_sent_at = datetime.now(timezone.utc).replace(tzinfo=None)
            db.session.commit()
            flash('Email уведомление успешно отправлено', 'success')
        else:
            flash('Не удалось отправить email уведомление', 'error')
        
    except Exception as e:
        db.session.rollback()
        logger.error(f"Ошибка повторной отправки email: {e}")
        flash('Произошла ошибка при отправке email', 'error')
    
    return redirect(url_for('admin_feedback'))

@app.route('/admin/feedback/<int:id>/delete', methods=['POST'])
@admin_required
def delete_feedback(id):
    try:
        feedback = Feedback.query.get_or_404(id)
        db.session.delete(feedback)
        db.session.commit()
        flash('Заявка успешно удалена', 'success')
    except Exception as e:
        db.session.rollback()
        logger.error(f"Ошибка удаления заявки: {e}")
        flash('Произошла ошибка при удалении заявки', 'error')
    
    return redirect(url_for('admin_feedback'))

@app.route('/admin/vkpost/')
@app.route('/admin/vkpost')
@admin_required
def admin_vkpost():
    posts = VKPost.query.order_by(VKPost.date.desc()).all()
    return render_template('admin_vkpost.html', posts=posts)

@app.route('/admin/vkpost/update', methods=['POST'])
@admin_required
def update_vk_posts():
    try:
        vk_service.get_group_posts(20)
        flash('Посты успешно обновлены', 'success')
    except Exception as e:
        logger.error(f"Ошибка обновления VK постов: {e}")
        flash('Произошла ошибка при обновлении постов', 'error')
    
    return redirect(url_for('admin_vkpost'))

@app.route('/admin/vkpost/<int:id>/toggle', methods=['POST'])
@admin_required
def toggle_vk_post(id):
    try:
        post = VKPost.query.get_or_404(id)
        post.is_active = not post.is_active
        db.session.commit()
        status = "активен" if post.is_active else "скрыт"
        flash(f'Пост теперь {status}', 'success')
    except Exception as e:
        db.session.rollback()
        logger.error(f"Ошибка изменения статуса поста: {e}")
        flash('Произошла ошибка при изменении статуса поста', 'error')
    
    return redirect(url_for('admin_vkpost'))

@app.route('/admin/vkpost/<int:id>/delete', methods=['POST'])
@admin_required
def delete_vk_post(id):
    try:
        post = VKPost.query.get_or_404(id)
        db.session.delete(post)
        db.session.commit()
        flash('VK пост успешно удален', 'success')
    except Exception as e:
        db.session.rollback()
        logger.error(f"Ошибка удаления VK поста: {e}")
        flash('Произошла ошибка при удалении VK поста', 'error')
    
    return redirect(url_for('admin_vkpost'))

@app.route('/admin/adminuser/')
@app.route('/admin/adminuser')
@superadmin_required
def admin_adminuser():
    admins = AdminUser.query.order_by(AdminUser.created_at.desc()).all()
    return render_template('admin_adminuser.html', admins=admins)

@app.route('/admin/adminuser/create', methods=['GET', 'POST'])
@superadmin_required
def create_adminuser():
    if request.method == 'POST':
        try:
            username = sanitize_input(request.form.get('username', ''))
            password = request.form.get('password', '')
            email = sanitize_input(request.form.get('email', ''))
            full_name = sanitize_input(request.form.get('full_name', ''))
            is_superadmin = 'is_superadmin' in request.form
            
            if not username or not password:
                flash('Заполните логин и пароль', 'error')
                return render_template('admin_adminuser_form.html')
            
            if AdminUser.query.filter_by(username=username).first():
                flash('Пользователь с таким логином уже существует', 'error')
                return render_template('admin_adminuser_form.html')
            
            new_admin = AdminUser(
                username=username,
                email=email,
                full_name=full_name,
                is_superadmin=is_superadmin
            )
            new_admin.set_password(password)
            
            db.session.add(new_admin)
            db.session.commit()
            
            flash('Администратор успешно создан', 'success')
            return redirect(url_for('admin_adminuser'))
            
        except Exception as e:
            db.session.rollback()
            logger.error(f"Ошибка создания администратора: {e}")
            flash('Произошла ошибка при создании администратора', 'error')
    
    return render_template('admin_adminuser_form.html')

@app.route('/admin/adminuser/<int:id>/edit', methods=['GET', 'POST'])
@superadmin_required
def edit_adminuser(id):
    admin_user = AdminUser.query.get_or_404(id)
    
    if request.method == 'POST':
        try:
            admin_user.username = sanitize_input(request.form.get('username', ''))
            admin_user.email = sanitize_input(request.form.get('email', ''))
            admin_user.full_name = sanitize_input(request.form.get('full_name', ''))
            admin_user.is_superadmin = 'is_superadmin' in request.form
            admin_user.is_active = 'is_active' in request.form
            
            password = request.form.get('password', '')
            if password:
                admin_user.set_password(password)
            
            db.session.commit()
            
            flash('Администратор успешно обновлен', 'success')
            return redirect(url_for('admin_adminuser'))
            
        except Exception as e:
            db.session.rollback()
            logger.error(f"Ошибка редактирования администратора: {e}")
            flash('Произошла ошибка при обновлении администратора', 'error')
    
    return render_template('admin_adminuser_form.html', admin_user=admin_user)

@app.route('/admin/adminuser/<int:id>/delete', methods=['POST'])
@superadmin_required
def delete_adminuser(id):
    try:
        if id == session.get('admin_id'):
            flash('Нельзя удалить свою учетную запись', 'error')
            return redirect(url_for('admin_adminuser'))
        
        admin_user = AdminUser.query.get_or_404(id)
        db.session.delete(admin_user)
        db.session.commit()
        
        flash('Администратор успешно удален', 'success')
        
    except Exception as e:
        db.session.rollback()
        logger.error(f"Ошибка удаления администратора: {e}")
        flash('Произошла ошибка при удалении администратора', 'error')
    
    return redirect(url_for('admin_adminuser'))

@app.route('/')
def index():
    try:
        hero_slides = HeroSlide.query.filter_by(is_active=True).order_by(HeroSlide.order).all() or []
        works = Work.query.filter_by(is_active=True).order_by(Work.created_at.desc()).limit(12).all() or []
        
        vk_posts_data = vk_service.get_group_posts(6)
        
        class TempPost:
            def __init__(self, data):
                self.post_id = data['post_id']
                self.text = data['text']
                self.media_type = data['media_type']
                self.owner_id = data['owner_id']
                self.video_player_urls = data.get('video_player_urls', [])
                
                media_files = data.get('media_urls', [])
                if media_files:
                    self.media_urls = []
                    for media in media_files:
                        if media.startswith('http'):
                            self.media_urls.append(media)
                else:
                    self.media_urls = []
                
                self.date = data['date']
                self.views = data['views']
                self.likes = data['likes']
                self.reposts = data['reposts']
                self.comments = data['comments']
        
        vk_posts = [TempPost(post) for post in vk_posts_data] if vk_posts_data else []
        
        return render_template('index.html', 
                             hero_slides=hero_slides, 
                             works=works, 
                             telegram_posts=vk_posts,
                             vk_posts=vk_posts)
    except Exception as e:
        logger.error(f"Ошибка главной страницы: {e}")
        return render_template('index.html', hero_slides=[], works=[], telegram_posts=[], vk_posts=[])

@app.route('/submit-feedback', methods=['POST'])
def submit_feedback():
    try:
        name = sanitize_input(request.form.get('name', ''))
        phone = sanitize_input(request.form.get('phone', ''))
        
        if not validate_name(name):
            return jsonify({
                'success': False, 
                'message': 'Пожалуйста, введите корректное имя и фамилию'
            }), 400
        
        if not validate_phone(phone):
            return jsonify({
                'success': False, 
                'message': 'Пожалуйста, введите корректный номер телефона'
            }), 400
        
        ip_address = request.headers.get('X-Forwarded-For', request.remote_addr)
        if ip_address and ',' in ip_address:
            ip_address = ip_address.split(',')[0].strip()
        user_agent = request.headers.get('User-Agent', '')
        
        new_feedback = Feedback(
            name=name,
            phone=phone,
            ip_address=ip_address,
            user_agent=user_agent
        )
        db.session.add(new_feedback)
        db.session.commit()
        
        logger.info(f"Новая заявка: {name}, {phone}")
        
        feedback_data = {
            'name': name,
            'phone': phone,
            'created_at': new_feedback.created_at.strftime('%d.%m.%Y %H:%M'),
            'ip_address': ip_address
        }
        
        email_sent = email_service.send_feedback_notification(feedback_data)
        
        if email_sent:
            new_feedback.email_sent = True
            new_feedback.email_sent_at = datetime.now(timezone.utc).replace(tzinfo=None)
            db.session.commit()
        
        return jsonify({
            'success': True, 
            'message': 'Спасибо! Ваша заявка отправлена. Мы свяжемся с вами в ближайшее время.'
        })
            
    except Exception as e:
        logger.error(f"Ошибка обработки формы: {e}")
        db.session.rollback()
        return jsonify({
            'success': False, 
            'message': 'Произошла ошибка. Пожалуйста, попробуйте еще раз.'
        }), 500

@app.route('/static/uploads/<path:filename>')
def serve_uploads(filename):
    return send_from_directory(app.config['UPLOAD_FOLDER'], filename)

def init_db():
    try:
        logger.info("Инициализация базы данных...")
        for sub in ['slides', 'works', 'vk']:
            os.makedirs(os.path.join(app.config['UPLOAD_FOLDER'], sub), exist_ok=True)
            
        db.create_all()
        
        if not AdminUser.query.first():
            default_user = os.environ.get('DEFAULT_ADMIN_USER') or 'admin'
            default_pass = os.environ.get('DEFAULT_ADMIN_PASSWORD') or 'admin123'
            default_email = os.environ.get('DEFAULT_ADMIN_EMAIL') or 'admin@example.com'
            admin_user = AdminUser(
                username=default_user,
                email=default_email,
                full_name='Главный администратор',
                is_superadmin=True
            )
            admin_user.set_password(default_pass)
            db.session.add(admin_user)
            db.session.commit()
            logger.info("Создан администратор по умолчанию")
        
        if not HeroSlide.query.first():
            slides = [
                HeroSlide(
                    title='Добро пожаловать в Медиацентр', 
                    description='Профессиональная команда медиаспециалистов', 
                    image_filename='slide1.jpg', 
                    order=1
                ),
                HeroSlide(
                    title='Творческие проекты', 
                    description='Реализация интересных идей и задумок', 
                    image_filename='slide2.jpg', 
                    order=2
                ),
            ]
            db.session.bulk_save_objects(slides)
            db.session.commit()
            logger.info("Созданы слайды по умолчанию")
            
        if not Work.query.first():
            works = [
                Work(
                    title='Фотопроект "Осенний колледж"', 
                    description='Серия художественных фотографий территории колледжа', 
                    image_filename='work1.jpg'
                ),
                Work(
                    title='Видеоролик "День открытых дверей"', 
                    description='Полнометражный видеоотчет о мероприятии', 
                    image_filename='work2.jpg'
                ),
            ]
            db.session.bulk_save_objects(works)
            db.session.commit()
            logger.info("Созданы работы по умолчанию")
            
        logger.info("База данных успешно инициализирована")
        
    except Exception as e:
        logger.error(f"Ошибка инициализации БД: {e}")
        db.session.rollback()

if __name__ == '__main__':
    with app.app_context():
        init_db()
    
    logger.info("Сервер запущен: http://localhost:5000")
    logger.info("Админка: http://localhost:5000/admin/login")
    app.run(debug=True, host='0.0.0.0', port=5000)