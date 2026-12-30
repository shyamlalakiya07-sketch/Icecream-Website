from itertools import product
import os
import json
import random
import smtplib
import sqlite3
import hashlib
import hmac
import re
import secrets
from dotenv import load_dotenv
from sqlalchemy import func
from datetime import datetime, timedelta
from functools import wraps
from email.mime.text import MIMEText
from email.mime.multipart import MIMEMultipart
from flask import redirect, url_for, flash, request, make_response

from flask import (
    Flask, render_template, request, redirect, 
    url_for, session, flash, jsonify
)
from flask_sqlalchemy import SQLAlchemy
from flask_migrate import Migrate
from werkzeug.utils import secure_filename
from werkzeug.security import generate_password_hash, check_password_hash

load_dotenv()

try:
    import razorpay
except ImportError:
    razorpay = None

# ------------------ APP SETUP ------------------
app = Flask(__name__)
app.secret_key = os.environ.get("SECRET_KEY", "dev-only-change-me")
app.config.update(
    SESSION_COOKIE_HTTPONLY=True,
    SESSION_COOKIE_SAMESITE="Lax",
    SESSION_COOKIE_SECURE=os.environ.get("SESSION_COOKIE_SECURE", "true").lower() == "true",
    PERMANENT_SESSION_LIFETIME=timedelta(hours=12),
)

UPLOAD_FOLDER = 'static/Icecream'
app.config['UPLOAD_FOLDER'] = UPLOAD_FOLDER

# Ensure upload directory exists
os.makedirs(os.path.join(app.root_path, UPLOAD_FOLDER), exist_ok=True)

# Database configuration
basedir = os.path.abspath(os.path.dirname(__file__))
database_url = os.environ.get("DATABASE_URL")
if database_url:
    if database_url.startswith("postgres://"):
        database_url = database_url.replace("postgres://", "postgresql://", 1)
    app.config["SQLALCHEMY_DATABASE_URI"] = database_url
else:
    app.config["SQLALCHEMY_DATABASE_URI"] = "sqlite:///" + os.path.join(basedir, "maruti.db")
app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False

db = SQLAlchemy(app)
migrate = Migrate(app, db)

# Set both values in the environment before starting Flask.
RAZORPAY_KEY_ID = os.environ.get('RAZORPAY_KEY_ID', '')
RAZORPAY_KEY_SECRET = os.environ.get('RAZORPAY_KEY_SECRET', '')
RAZORPAY_WEBHOOK_SECRET = os.environ.get('RAZORPAY_WEBHOOK_SECRET', '')
razorpay_client = None
if razorpay is not None and RAZORPAY_KEY_ID and RAZORPAY_KEY_SECRET:
    razorpay_client = razorpay.Client(auth=(RAZORPAY_KEY_ID, RAZORPAY_KEY_SECRET))

# ------------------ EMAIL CONFIGURATION ------------------
SENDER_EMAIL = os.environ.get("SENDER_EMAIL", "")
SENDER_PASSWORD = os.environ.get("SENDER_PASSWORD", "")
ADMIN_EMAIL = os.environ.get("ADMIN_EMAIL", SENDER_EMAIL)

def send_email_otp(receiver_email, otp_code):
    try:
        msg = MIMEText(f"ICECREAM DELIGHTS: Your OTP for password reset is {otp_code}. Valid for 10 minutes.")
        msg['Subject'] = 'Password Reset OTP - ICECREAM DELIGHTS'
        msg['From'] = SENDER_EMAIL
        msg['To'] = receiver_email
        
        with smtplib.SMTP_SSL('smtp.gmail.com', 465) as server:
            server.login(SENDER_EMAIL, SENDER_PASSWORD)
            server.sendmail(SENDER_EMAIL, receiver_email, msg.as_string())
        return True
    except Exception as e:
        print(f"Email Send Error: {e}")
        return False


# Helper: save multiple uploaded image files and return list of web paths
def save_uploaded_images(uploaded_files, max_images=5):
    """Save uploaded FileStorage objects into static/Icecream and
    return list of relative web paths like 'Icecream/filename.jpg'."""
    saved_paths = []
    dest_dir = os.path.join(app.static_folder, 'Icecream')
    os.makedirs(dest_dir, exist_ok=True)

    for file in uploaded_files:
        if not file or file.filename == '':
            continue
        filename = secure_filename(file.filename)
        save_path = os.path.join(dest_dir, filename)
        file.save(save_path)
        saved_paths.append(f'Icecream/{filename}')
        if len(saved_paths) >= max_images:
            break

    return saved_paths

# 🌟 ૧. યુઝરને વેબસાઈટની સંપૂર્ણ ડિટેલ્સ સાથે Welcome Email મોકલવાનું ફંક્શન
def send_user_welcome_email_localized(user_email, user_name):
    try:
        msg = MIMEMultipart("alternative")
        msg['Subject'] = "Welcome to Ice Cream Delights! 🍦 [સંપૂર્ણ વિગત]"
        msg['From'] = f"Ice Cream Delights <{SENDER_EMAIL}>"
        msg['To'] = user_email

        html_body = f"""
        <div style="font-family: Arial, sans-serif; max-width: 600px; margin: 0 auto; border: 1px solid #FFCFA2; border-radius: 12px; overflow: hidden; color: #444;">
            
            <!-- Header -->
            <div style="background-color: #683300; color: #ffffff; padding: 20px; text-align: center;">
                <h1 style="margin: 0; font-size: 24px;">🍦 Welcome to Ice Cream Delights!</h1>
                <p style="margin: 5px 0 0 0; font-size: 14px; color: #FFA955;">તમારું અમારા આઈસક્રીમ પાર્લરમાં હાર્દિક સ્વાગત છે</p>
            </div>

            <!-- Content -->
            <div style="padding: 20px; background-color: #fff8f2;">
                <h2 style="color: #683300; font-size: 18px;">હેલો {user_name},</h2>
                <p>તમે <b>Ice Cream Delights</b> માં સફળતાપૂર્વક લોગિન કર્યું છે! હવે તમે અમારી તમામ સ્પેશિયલ આઈસક્રીમ ઓફર્સ અને ફ્લેવર્સ નો આનંદ માણી શકો છો.</p>
                
                <hr style="border: 0; border-top: 1px solid #FFCFA2; margin: 20px 0;">

                <!-- Website Details Section -->
                <h3 style="color: #683300; font-size: 16px;">🍨 અમારી ખાસિયતો & સેવાઓ (Our Offerings):</h3>
                <ul style="line-height: 1.8; padding-left: 20px;">
                    <li><b>Special Flavors:</b> Royal Rajbhog, Belgian Choco Fudge, Mango Shrikhand, Matka Malai Kulfi</li>
                    <li><b>Offers Available:</b> Sunday Special Offers, Birthday Celebration Packs & Festival Combos</li>
                    <li><b>Fresh & Pure:</b> 100% નેચરલ અને શુદ્ધ ડેઝર્ટ્સ</li>
                </ul>

                <h3 style="color: #683300; font-size: 16px;">📍 સ્ટોર & સપોર્ટ ડિટેલ્સ (Store Details):</h3>
                <p style="margin: 5px 0; font-size: 14px;"><b>⏰ ટાઈમિંગ:</b> સવારે 10:00 થી રાત્રે 11:30 સુધી (દરરોજ)</p>
                <p style="margin: 5px 0; font-size: 14px;"><b>📞 કસ્ટમર સપોર્ટ:</b> +91 98765 43210</p>
                <p style="margin: 5px 0; font-size: 14px;"><b>🚚 ડિલિવરી:</b> ફ્રી સ્પેશિયલ કોલ્ડ-પેકિંગ સાથે ફાસ્ટ ડિલિવરી</p>

                <div style="text-align: center; margin: 30px 0 10px 0;">
                    <a href="http://127.0.0.1:5000/menu" style="background-color: #683300; color: #ffffff; text-decoration: none; padding: 12px 25px; border-radius: 25px; font-weight: bold; font-size: 14px; display: inline-block;">
                        અમારું આખું મેનૂ જુઓ (View Menu)
                    </a>
                </div>
            </div>

            <!-- Footer -->
            <div style="background-color: #fff0e0; text-align: center; padding: 15px; font-size: 12px; color: #888; border-top: 1px solid #FFCFA2;">
                © 2026 Ice Cream Delights | All Rights Reserved
            </div>
        </div>
        """
        msg.attach(MIMEText(html_body, "html"))

        with smtplib.SMTP_SSL('smtp.gmail.com', 465) as server:
            server.login(SENDER_EMAIL, SENDER_PASSWORD)
            server.sendmail(SENDER_EMAIL, receiver_email, msg.as_string())
        return True
    except Exception as e:
        print(f"User Welcome Email Error: {e}")
        return False

# 🌟 ૨. યુઝર લોગઆઉટ થાય ત્યારે એડમિન/ઓનરને એલર્ટ મોકલવાનું ફંક્શન
def send_logout_alert_to_admin(user_email, user_name):
    try:
        subject = f"🔔 USER LOGOUT ALERT - {user_name}"
        body = f"""
        Ice Cream Delights - Security Notification
        
        માહિતી: યુઝર ({user_name} - {user_email}) તમારી વેબસાઈટ Ice Cream Delights માંથી સફળતાપૂર્વક લોગઆઉટ થયો છે.
        સમય: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}
        """
        msg = MIMEText(body)
        msg['Subject'] = subject
        msg['From'] = SENDER_EMAIL
        msg['To'] = ADMIN_EMAIL
        
        with smtplib.SMTP_SSL('smtp.gmail.com', 465) as server:
            server.login(SENDER_EMAIL, SENDER_PASSWORD)
            server.sendmail(SENDER_EMAIL, ADMIN_EMAIL, msg.as_string())
        return True
    except Exception as e:
        print(f"Logout Alert Email Error: {e}")
        return False

def send_order_alert_to_admin(order_id, customer_name, total_amount, items_details):
    try:
        subject = f"🚨 NEW ORDER PLACED! - Order #{order_id}"
        body = f"""
        New Order Received! Check Icecream Delights Dashboard.
        
        --- ઓર્ડરની વિગતો ---
        ઓર્ડર આઈડી: #{order_id}
        ગ્રાહકનું નામ: {customer_name}
        કુલ રકમ: ₹{total_amount}
        
        આઈટમ્સ:
        {items_details}
        ----------------------
        """
        msg = MIMEText(body)
        msg['Subject'] = subject
        msg['From'] = SENDER_EMAIL
        msg['To'] = ADMIN_EMAIL
        
        with smtplib.SMTP_SSL('smtp.gmail.com', 465) as server:
            server.login(SENDER_EMAIL, SENDER_PASSWORD)
            server.sendmail(SENDER_EMAIL, ADMIN_EMAIL, msg.as_string())
        return True
    except Exception as e:
        print(f"Admin Email Alert Error: {e}")
        return False

def send_table_booking_alert_to_admin(booking_id, customer_name, table_no, booking_date, booking_time, mobile):
    try:
        subject = f"🪑 NEW TABLE BOOKING! - Table #{table_no}"
        body = f"""
        A new table booking has been received! Please check the Ice cream Delights dashboard.
        
        --- Booking Details ---
        Booking ID: #{booking_id}
        Customer Name: {customer_name}
        Table Number: {table_no}
        Date: {booking_date}
        Time: {booking_time}
        Contact Number: {mobile}
        ----------------------
        """
        msg = MIMEText(body)
        msg['Subject'] = subject
        msg['From'] = SENDER_EMAIL
        msg['To'] = ADMIN_EMAIL
        
        with smtplib.SMTP_SSL('smtp.gmail.com', 465) as server:
            server.login(SENDER_EMAIL, SENDER_PASSWORD)
            server.sendmail(SENDER_EMAIL, ADMIN_EMAIL, msg.as_string())
        return True
    except Exception as e:
        print(f"\n❌ [TABLE BOOKING EMAIL ERROR DETECTED]: {e}\n")
        return False

def send_new_user_alert_to_admin(user_name, user_email):
    try:
        subject = f"👤 NEW USER REGISTERED! - {user_name}"
        body = f"""
        New User Registered! Check Icecream Delights Dashboard.
        
        --- ગ્રાહકની વિગત ---
        નામ: {user_name}
        ઈમેઈલ આઈડી: {user_email}
        રજીસ્ટ્રેશન સમય: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}
        ----------------------
        """
        msg = MIMEText(body)
        msg['Subject'] = subject
        msg['From'] = SENDER_EMAIL
        msg['To'] = ADMIN_EMAIL
        
        with smtplib.SMTP_SSL('smtp.gmail.com', 465) as server:
            server.login(SENDER_EMAIL, SENDER_PASSWORD)
            server.sendmail(SENDER_EMAIL, ADMIN_EMAIL, msg.as_string())
        return True
    except Exception as e:
        print(f"Admin User Alert Error: {e}")
        return False

# 🌟 UNIQUE & PROFESSIONAL ENGLISH WELCOME EMAIL
def send_user_welcome_email(receiver_email, user_name):
    try:
        msg = MIMEMultipart("alternative")
        msg['Subject'] = "🍦 Welcome Back to Ice Cream Delights!"
        msg['From'] = f"Ice Cream Delights <{SENDER_EMAIL}>"
        msg['To'] = receiver_email

        html_body = f"""
        <!DOCTYPE html>
        <html>
        <head>
            <style>
                body {{
                    font-family: 'Helvetica Neue', Helvetica, Arial, sans-serif;
                    background-color: #f4f4f7;
                    margin: 0;
                    padding: 0;
                }}
                .email-container {{
                    max-width: 600px;
                    margin: 30px auto;
                    background-color: #ffffff;
                    border-radius: 12px;
                    overflow: hidden;
                    box-shadow: 0 4px 15px rgba(0,0,0,0.08);
                }}
                .header {{
                    background: linear-gradient(135deg, #683300 0%, #8b4513 100%);
                    color: #ffffff;
                    text-align: center;
                    padding: 30px 20px;
                }}
                .header h1 {{
                    margin: 0;
                    font-size: 26px;
                    letter-spacing: 1px;
                }}
                .header p {{
                    margin: 5px 0 0 0;
                    color: #ffa955;
                    font-size: 14px;
                }}
                .content {{
                    padding: 30px 25px;
                    color: #333333;
                    line-height: 1.6;
                }}
                .welcome-text {{
                    font-size: 18px;
                    font-weight: bold;
                    color: #683300;
                    margin-bottom: 15px;
                }}
                .feature-card {{
                    background-color: #fff8f2;
                    border-left: 4px solid #683300;
                    padding: 15px 20px;
                    margin: 20px 0;
                    border-radius: 0 8px 8px 0;
                }}
                .feature-card h3 {{
                    margin: 0 0 8px 0;
                    color: #683300;
                    font-size: 16px;
                }}
                .feature-list {{
                    margin: 0;
                    padding-left: 20px;
                    color: #555555;
                }}
                .feature-list li {{
                    margin-bottom: 6px;
                }}
                .cta-button {{
                    display: block;
                    width: 200px;
                    margin: 25px auto 10px auto;
                    padding: 12px 20px;
                    background-color: #683300;
                    color: #ffffff !important;
                    text-align: center;
                    text-decoration: none;
                    font-weight: bold;
                    border-radius: 25px;
                    box-shadow: 0 3px 6px rgba(0,0,0,0.15);
                }}
                .footer {{
                    background-color: #f9f9fb;
                    border-top: 1px solid #eeeeee;
                    padding: 20px;
                    text-align: center;
                    font-size: 12px;
                    color: #888888;
                }}
            </style>
        </head>
        <body>
            <div class="email-container">
                <!-- Header -->
                <div class="header">
                    <h1>🍦 Ice Cream Delights</h1>
                    <p>Craving Something Sweet & Delicious?</p>
                </div>

                <!-- Content -->
                <div class="content">
                    <div class="welcome-text">Hello, {user_name}! 👋</div>
                    <p>Thank you for logging into <b>Ice Cream Delights</b>! We are thrilled to have you back. Get ready to explore our wide variety of rich, creamy, and handcrafted ice cream desserts.</p>

                    <!-- Unique Feature Box -->
                    <div class="feature-card">
                        <h3>🌟 What's New Today?</h3>
                        <ul class="feature-list">
                            <li><b>Exclusive Flavors:</b> Royal Rajbhog, Belgian Chocolate Fudge & Mango Shrikhand</li>
                            <li><b>Special Combos:</b> Sunday Sundae Specials & Birthday Celebration Packs</li>
                            <li><b>100% Pure & Fresh:</b> Handcrafted with premium ingredients</li>
                        </ul>
                    </div>

                    <p>Need a quick treat or planning a table reservation with family and friends? We've got you covered!</p>

                    <!-- Button -->
                    <a href=" http://10.60.129.33:5000/menu" class="cta-button">Explore Full Menu</a>
                </div>

                <!-- Footer -->
                <div class="footer">
                    <p>⏰ <b>Opening Hours:</b> 10:00 AM – 11:30 PM (Everyday)</p>
                    <p>📍 <b>Support Contact:</b> +91 98765 43210 | support@icecreamdelights.com</p>
                    <p style="margin-top: 10px;">© 2026 Ice Cream Delights. All rights reserved.</p>
                </div>
            </div>
        </body>
        </html>
        """
        msg.attach(MIMEText(html_body, "html"))

        with smtplib.SMTP_SSL('smtp.gmail.com', 465) as server:
            server.login(SENDER_EMAIL, SENDER_PASSWORD)
            server.sendmail(SENDER_EMAIL, receiver_email, msg.as_string())
        return True
    except Exception as e:
        print(f"❌ Welcome Email Error: {e}")
        return False

# ------------------ MODELS (Database Tables) ------------------

class User(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    fullname = db.Column(db.String(100), nullable=False)
    email = db.Column(db.String(100), unique=True, nullable=False)
    phone = db.Column(db.String(15), nullable=False)
    password = db.Column(db.String(255), nullable=False)
    is_admin = db.Column(db.Boolean, default=False)
    otp = db.Column(db.String(6), nullable=True)

class Menu(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(100), nullable=False)
    description = db.Column(db.Text, nullable=True)
    price = db.Column(db.Float, nullable=False)
    category = db.Column(db.String(50), nullable=False) 
    image_url = db.Column(db.String(200))         
    image_url_2 = db.Column(db.String(200), nullable=True)  
    image_url_3 = db.Column(db.String(200), nullable=True)  
    images_json = db.Column(db.Text, nullable=True)
    stock = db.Column(db.Integer, default=100, nullable=False)

# ડેટાબેઝ અને ઓટો-માઈગ્રેશન (Migration) સેટઅપ
with app.app_context():
    db.create_all()
    try:
        with db.engine.connect() as conn:
            conn.execute(db.text("ALTER TABLE menu ADD COLUMN images_json TEXT;"))
            conn.commit()
            print("images_json column added successfully!")
    except Exception as e:
        print("Migration info for images_json:", e) 

    # નવા બે ફોટા (image_url_2 અને image_url_3) માટે ઓટો-માઈગ્રેશન
    try:
        with db.engine.connect() as conn:
            conn.execute(db.text("ALTER TABLE menu ADD COLUMN image_url_2 VARCHAR(200);"))
            conn.commit()
            print("image_url_2 column added successfully!")
    except Exception as e:
        print("Migration info for image_url_2:", e)

    try:
        with db.engine.connect() as conn:
            conn.execute(db.text("ALTER TABLE menu ADD COLUMN image_url_3 VARCHAR(200);"))
            conn.commit()
            print("image_url_3 column added successfully!")
    except Exception as e:
        print("Migration info for image_url_3:", e)

    try:
        with db.engine.connect() as conn:
            conn.execute(db.text("ALTER TABLE menu ADD COLUMN stock INTEGER DEFAULT 100;"))
            conn.commit()
            print("stock column added successfully!")
    except Exception as e:
        print("Migration info for stock:", e)


class Booking(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(100), nullable=False)
    table_no = db.Column(db.String(20), nullable=True) 
    items_json = db.Column(db.Text, nullable=True)    
    total_price = db.Column(db.Float, nullable=True)   
    status = db.Column(db.String(20), default="Pending")
    date_ordered = db.Column(db.DateTime, default=db.func.current_timestamp())
    address = db.Column(db.Text, nullable=True)
    payment_method = db.Column(db.String(50), nullable=True)
    refund_amount = db.Column(db.Float, nullable=False, default=0.0)

class ContactMessage(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(100), nullable=False)
    email = db.Column(db.String(100), nullable=False)
    subject = db.Column(db.String(200))
    message = db.Column(db.Text, nullable=False)
    date_sent = db.Column(db.DateTime, default=db.func.current_timestamp())

# Create Database Tables
with app.app_context():
    db.create_all()
    try:
        with db.engine.connect() as conn:
            conn.execute(db.text("ALTER TABLE booking ADD COLUMN payment_method VARCHAR(50);"))
            conn.commit()
            print("payment_method column added successfully!")
    except Exception as e:
        print("Migration info for payment_method:", e)

    try:
        with db.engine.connect() as conn:
            conn.execute(db.text("ALTER TABLE booking ADD COLUMN refund_amount FLOAT DEFAULT 0.0;"))
            conn.commit()
            print("refund_amount column added successfully!")
    except Exception as e:
        print("Migration info for refund_amount:", e)

# ------------------ DECORATORS & UTILS ------------------

@app.after_request
def add_header(response):
    response.headers['Cache-Control'] = 'no-cache, no-store, must-revalidate, post-check=0, pre-check=0, max-age=0'
    response.headers['Pragma'] = 'no-cache'
    response.headers['Expires'] = '-1'
    return response

@app.before_request
def protect_admin_routes():
    if request.path.startswith('/admin'):
        if not session.get('is_admin'):
            return redirect(url_for('login'))
        user_id = session.get('user_id')
        if user_id:
            user = db.session.get(User, user_id)
            if not user or not user.is_admin:
                session.clear()
                return redirect(url_for('login'))

def login_required(f):
    @wraps(f)
    def decorated_function(*args, **kwargs):
        if not session.get('user_id'):
            flash("મેહરબાની કરીને પહેલાં લોગિન કરો!")
            return redirect(url_for('login'))
        return f(*args, **kwargs)
    return decorated_function

def admin_required(f):
    @wraps(f)
    def decorated_function(*args, **kwargs):
        if not session.get('is_admin'):
            flash("Administrator login required.", "error")
            return redirect(url_for('login'))
        user_id = session.get('user_id')
        if user_id:
            user = db.session.get(User, user_id)
            if not user or not user.is_admin:
                session.clear()
                return redirect(url_for('login'))
        return f(*args, **kwargs)
    return decorated_function

def generate_csrf_token():
    token = session.get('_csrf_token')
    if not token:
        token = secrets.token_urlsafe(32)
        session['_csrf_token'] = token
    return token

def validate_csrf_token():
    supplied = request.form.get('_csrf_token') or request.headers.get('X-CSRF-Token')
    expected = session.get('_csrf_token')
    return bool(supplied and expected and hmac.compare_digest(supplied, expected))

@app.context_processor
def inject_csrf_token():
    return {'csrf_token': generate_csrf_token}

def hash_otp(otp):
    return hmac.new(app.secret_key.encode(), otp.encode(), hashlib.sha256).hexdigest()

def password_is_valid(password):
    return (
        isinstance(password, str)
        and len(password) >= 8
        and re.search(r'[A-Z]', password)
        and re.search(r'[a-z]', password)
        and re.search(r'\d', password)
    )

def auto_release_tables():
    active_bookings = Booking.query.filter_by(status='Confirmed').all()
    for b in active_bookings:
        try:
            if b.items_json:
                details = json.loads(b.items_json)
                booking_date = details.get('date') 
                booking_time = details.get('time') 
                if booking_date and booking_time:
                    booking_datetime = datetime.strptime(f"{booking_date} {booking_time}", "%Y-%m-%d %H:%M")
                    release_time = booking_datetime + timedelta(hours=1)
                    if datetime.now() > release_time:
                        b.status = 'Completed'
        except Exception as e:
            print(f"Auto release error for booking id {b.id}: {e}")
    db.session.commit()

# ------------------ ROUTES ------------------

@app.route('/')
def index():
    return render_template('index.html')

# -------- AUTHENTICATION --------

@app.route('/login', methods=['GET', 'POST'])
def login():
    if request.method == 'POST':
        if not validate_csrf_token():
            flash("Your session expired. Please refresh and try again.", "error")
            return redirect(url_for('login'))

        email = (request.form.get('email') or '').strip().lower()
        pwd = request.form.get('password') or ''
        admin_email = os.environ.get('ADMIN_EMAIL', '').strip().lower()
        admin_password = os.environ.get('ADMIN_PASSWORD', '')

        if admin_email and admin_password and hmac.compare_digest(email, admin_email):
            if hmac.compare_digest(pwd, admin_password):
                admin_user = User.query.filter_by(email=admin_email).first()
                if not admin_user:
                    admin_user = User(
                        fullname='Administrator',
                        email=admin_email,
                        phone='',
                        password=generate_password_hash(admin_password),
                        is_admin=True,
                    )
                    db.session.add(admin_user)
                else:
                    admin_user.fullname = 'Administrator'
                    admin_user.is_admin = True
                db.session.commit()
                session.clear()
                session.permanent = True
                session['user'] = admin_user.fullname
                session['email'] = admin_user.email
                session['is_admin'] = True
                session['user_id'] = admin_user.id
                session['_auth_id'] = secrets.token_urlsafe(32)
                return redirect(url_for('admin_dashboard'))

        user = User.query.filter_by(email=email).first()
        if user and check_password_hash(user.password, pwd):
            if not user.is_admin:
                session.clear()
                session.permanent = True
                session['user'] = user.fullname
                session['email'] = user.email
                session['is_admin'] = False
                session['user_id'] = user.id
                session['_auth_id'] = secrets.token_urlsafe(32)
            else:
                session.clear()
                session.permanent = True
                session['user'] = user.fullname
                session['email'] = user.email
                session['is_admin'] = True
                session['user_id'] = user.id
                session['_auth_id'] = secrets.token_urlsafe(32)

            send_user_welcome_email(user.email, user.fullname)

            if user.is_admin:
                return redirect(url_for('admin_dashboard'))
            return redirect(url_for('index'))

        flash("Invalid email or password.", "error")
    return render_template('loginpage.html')

@app.route('/logout', methods=['POST'])
def logout():
    if not validate_csrf_token():
        flash("Invalid logout request.", "error")
        return redirect(url_for('index'))

    user_email = session.get('email', 'Unknown Email')
    user_name = session.get('user', 'User')
    if session.get('user_id'):
        send_logout_alert_to_admin(user_email, user_name)
    session.clear()

    response = make_response(redirect(url_for('login')))
    response.headers["Cache-Control"] = "no-cache, no-store, must-revalidate"
    response.headers["Pragma"] = "no-cache"
    response.headers["Expires"] = "0"
    return response

@app.route('/forgot_password', methods=['GET', 'POST'])
def forgot_password():
    if request.method == 'POST':
        if not validate_csrf_token():
            flash("Your session expired. Please refresh and try again.", "error")
            return redirect(url_for('forgot_password'))

        email = (request.form.get('email') or '').strip().lower()
        user = User.query.filter_by(email=email).first()
        if user:
            otp = f"{secrets.randbelow(1000000):06d}"
            user.otp = hash_otp(otp)
            db.session.commit()
            session['reset_email'] = email
            session['otp_expires'] = (datetime.utcnow() + timedelta(minutes=10)).isoformat()
            session['otp_verified'] = False
            session['otp_attempts'] = 0
            session['otp_resend_at'] = (datetime.utcnow() + timedelta(seconds=60)).isoformat()
            send_email_otp(email, otp)

            flash("A 6-digit OTP has been sent to your email.", "success")
            return redirect(url_for('verify_otp'))

        flash("If this email is registered, an OTP will be sent.", "error")
    return render_template('forgot_password.html')

@app.route('/verify_otp', methods=['GET', 'POST'])
def verify_otp():
    if 'reset_email' not in session:
        return redirect(url_for('forgot_password'))

    if request.method == 'POST':
        if not validate_csrf_token():
            flash("Your session expired. Please refresh and try again.", "error")
            return redirect(url_for('verify_otp'))

        expiry = datetime.fromisoformat(session.get('otp_expires', '2000-01-01T00:00:00'))
        if datetime.utcnow() > expiry:
            session.pop('reset_email', None)
            session.pop('otp_expires', None)
            session.pop('otp_verified', None)
            flash("OTP expired. Please request a new one.", "error")
            return redirect(url_for('forgot_password'))

        attempts = session.get('otp_attempts', 0)
        if attempts >= 5:
            session.pop('reset_email', None)
            session.pop('otp_expires', None)
            flash("Too many incorrect attempts. Please request a new OTP.", "error")
            return redirect(url_for('forgot_password'))

        user_otp = (request.form.get('otp') or '').strip()
        email = session.get('reset_email')
        user = User.query.filter_by(email=email).first()
        if user and user.otp and hmac.compare_digest(user.otp, hash_otp(user_otp)):
            session['otp_verified'] = True
            session['otp_attempts'] = 0
            flash("OTP verified successfully.", "success")
            return redirect(url_for('reset_password'))

        session['otp_attempts'] = attempts + 1
        flash("Invalid OTP. Try again.", "error")

    return render_template('verify_otp.html')

@app.route('/resend_otp', methods=['POST'])
def resend_otp():
    if not validate_csrf_token():
        flash("Your session expired. Please refresh and try again.", "error")
        return redirect(url_for('forgot_password'))

    email = session.get('reset_email')
    if not email:
        flash("Session expired. Enter your email again.", "error")
        return redirect(url_for('forgot_password'))

    resend_at = datetime.fromisoformat(session.get('otp_resend_at', '2000-01-01T00:00:00'))
    if datetime.utcnow() < resend_at:
        flash("Please wait before requesting another OTP.", "error")
        return redirect(url_for('verify_otp'))

    user = User.query.filter_by(email=email).first()
    if user:
        otp = f"{secrets.randbelow(1000000):06d}"
        user.otp = hash_otp(otp)
        db.session.commit()
        session['otp_expires'] = (datetime.utcnow() + timedelta(minutes=10)).isoformat()
        session['otp_verified'] = False
        session['otp_attempts'] = 0
        session['otp_resend_at'] = (datetime.utcnow() + timedelta(seconds=60)).isoformat()
        send_email_otp(email, otp)
    return redirect(url_for('verify_otp'))

@app.route('/reset_password', methods=['GET', 'POST'])
def reset_password():
    if not session.get('reset_email') or not session.get('otp_verified'):
        return redirect(url_for('forgot_password'))

    if request.method == 'POST':
        if not validate_csrf_token():
            flash("Your session expired. Please refresh and try again.", "error")
            return redirect(url_for('reset_password'))

        new_pwd = request.form.get('password') or ''
        confirm_pwd = request.form.get('confirm_password') or ''
        if new_pwd != confirm_pwd:
            flash("Passwords do not match.", "error")
            return redirect(url_for('reset_password'))
        if not password_is_valid(new_pwd):
            flash("Password must be 8+ characters and include uppercase, lowercase, and a number.", "error")
            return redirect(url_for('reset_password'))

        user = User.query.filter_by(email=session.get('reset_email')).first()
        if user:
            user.password = generate_password_hash(new_pwd)
            user.otp = None
            db.session.commit()
            session.pop('reset_email', None)
            session.pop('otp_expires', None)
            session.pop('otp_verified', None)
            session.pop('otp_attempts', None)
            session.pop('otp_resend_at', None)
            flash("Password changed successfully. Please log in.", "success")
            return redirect(url_for('login'))

    return render_template('reset_password.html')

@app.route('/register', methods=['GET', 'POST'])
def register():
    if request.method == 'POST':
        if not validate_csrf_token():
            flash("Your session expired. Please refresh and try again.", "error")
            return redirect(url_for('register'))

        fullname = (request.form.get('fullname') or '').strip()
        email = (request.form.get('email') or '').strip().lower()
        phone = (request.form.get('phone') or '').strip()
        password = request.form.get('password') or ''
        confirm_password = request.form.get('confirm_password') or ''

        if len(fullname) < 2:
            flash("Please enter your full name.", "error")
            return redirect(url_for('register'))
        if not re.fullmatch(r'[^@\s]+@[^@\s]+\.[^@\s]+', email):
            flash("Please enter a valid email address.", "error")
            return redirect(url_for('register'))
        if not re.fullmatch(r'\d{10}', phone):
            flash("Phone number must contain exactly 10 digits.", "error")
            return redirect(url_for('register'))
        if password != confirm_password:
            flash("Passwords do not match.", "error")
            return redirect(url_for('register'))
        if not password_is_valid(password):
            flash("Password must be 8+ characters and include uppercase, lowercase, and a number.", "error")
            return redirect(url_for('register'))

        if User.query.filter_by(email=email).first():
            flash("Email already registered!", "error")
            return redirect(url_for('register'))

        new_user = User(fullname=fullname, email=email, phone=phone,
                        password=generate_password_hash(password), is_admin=False)
        db.session.add(new_user)
        db.session.commit()
        send_new_user_alert_to_admin(fullname, email)
        flash("Registration successful! Please log in.", "success")
        return redirect(url_for('login'))
    return render_template('register.html')

# -------- ORDERS & CART --------

@app.route('/order_special/<item_name>/<float:price>')
@login_required
def order_special(item_name, price):
    customer_name = session.get('user', 'Guest User')
    details = {"item": item_name, "type": "Birthday Special Offer", "note": "Free Birthday Sweet included"}

    new_order = Booking(
        name=customer_name,
        table_no="Online",
        items_json=json.dumps(details),
        total_price=price,
        status="Pending"
    )

    try:
        db.session.add(new_order)
        db.session.commit()
        send_order_alert_to_admin(new_order.id, customer_name, price, f"- {item_name} (Special Offer)")
        return f"<script>alert('Order safaltapurvak levai gayo che!'); window.location.href='/';</script>"
    except Exception:
        db.session.rollback()
        return "Order save karvama bhul aavi."

@app.route('/add_to_cart', methods=['POST'])
@login_required
def add_to_cart():
    data = request.get_json() or {}
    item_name = data.get('name')
    price = float(data.get('price', 0))
    quantity = int(data.get('quantity', 1))

    # Check product stock availability
    product_item = Menu.query.filter_by(name=item_name).first()
    if product_item:
        if product_item.stock <= 0:
            return jsonify({"status": "error", "message": f"આ આઈટમ ({item_name}) આઉટ ઓફ સ્ટોક છે!"}), 400
        
        current_in_cart = 0
        if 'order' in session:
            for cart_item in session['order']:
                if cart_item['name'] == item_name:
                    current_in_cart = cart_item['quantity']
                    break
        
        if (current_in_cart + quantity) > product_item.stock:
            return jsonify({"status": "error", "message": f"સ્ટોક કરતાં વધુ જથ્થો ઉમેરી શકાતો નથી! (મહત્તમ ઉપલબ્ધ: {product_item.stock})"}), 400

    if 'order' not in session:
        session['order'] = []

    order_list = session['order']
    
    found = False
    for item in order_list:
        if item['name'] == item_name:
            item['quantity'] += quantity
            item['total'] = item['quantity'] * item['price']
            found = True
            break

    if not found:
        order_list.append({
            'name': item_name,
            'price': price,
            'quantity': quantity,
            'total': price * quantity
        })

    session['order'] = order_list
    session.modified = True

    # If user is logged in, persist a "Cart" Booking so it appears under My Orders
    try:
        user_name = session.get('user')
        if user_name:
            from sqlalchemy.exc import SQLAlchemyError
            cart_booking = Booking.query.filter_by(name=user_name, status='Cart').first()
            items_json = json.dumps(session.get('order', []))
            total_price = sum(item.get('total', 0) for item in session.get('order', []))

            if cart_booking:
                cart_booking.items_json = items_json
                cart_booking.total_price = float(total_price)
            else:
                cart_booking = Booking(
                    name=user_name,
                    items_json=items_json,
                    total_price=float(total_price),
                    status='Cart'
                )
                db.session.add(cart_booking)

            try:
                db.session.commit()
            except SQLAlchemyError:
                db.session.rollback()
    except Exception:
        pass

    return jsonify({"status": "success", "message": "Item added to cart", "cart": session['order']})

@app.route('/remove_from_cart/<int:index>')
def remove_from_cart(index):
    if 'order' in session and 0 <= index < len(session['order']):
        session['order'].pop(index)
        session.modified = True

        # sync DB cart booking for logged-in user
        try:
            user_name = session.get('user')
            if user_name:
                cart_booking = Booking.query.filter_by(name=user_name, status='Cart').first()
                if cart_booking:
                    cart_booking.items_json = json.dumps(session.get('order', []))
                    cart_booking.total_price = float(sum(item.get('total', 0) for item in session.get('order', [])))
                    db.session.commit()
        except Exception:
            db.session.rollback()
    return redirect(url_for('order'))

@app.route('/sync_cart', methods=['POST'])
def sync_cart():
    data = request.get_json() or {}
    items = data.get('items', [])
    normalized_items = []

    try:
        for item in items:
            quantity = int(item.get('quantity', item.get('qty', 0)) or 0)
            price = float(item.get('price', 0) or 0)
            if quantity <= 0 or price < 0:
                continue
            normalized_items.append({
                'name': item.get('name', 'Item'),
                'price': price,
                'quantity': quantity,
                'total': price * quantity,
            })

        session['order'] = normalized_items
        session.modified = True
        user_name = session.get('user')
        if user_name:
            cart_booking = Booking.query.filter_by(name=user_name, status='Cart').first()
            if cart_booking:
                cart_booking.items_json = json.dumps(normalized_items)
                cart_booking.total_price = sum(item['total'] for item in normalized_items)
                db.session.commit()
        return jsonify({'status': 'success', 'cart': normalized_items})
    except Exception as e:
        db.session.rollback()
        return jsonify({'status': 'error', 'message': str(e)}), 500

@app.route('/order')
@login_required
def order():
    cart_items = session.get('order', [])
    grand_total = sum(item['total'] for item in cart_items) if cart_items else 0
    return render_template('order.html', cart_items=cart_items, grand_total=grand_total)

@app.route('/clear_cart')
def clear_cart():
    session.pop('order', None)

    # remove or clear DB cart booking for logged-in user
    try:
        user_name = session.get('user')
        if user_name:
            cart_booking = Booking.query.filter_by(name=user_name, status='Cart').first()
            if cart_booking:
                # clear items instead of deleting to keep history if desired
                cart_booking.items_json = json.dumps([])
                cart_booking.total_price = 0.0
                db.session.commit()
    except Exception:
        db.session.rollback()

    return redirect(url_for('menu'))

@app.route('/create-razorpay-order', methods=['POST'])
def create_razorpay_order():
    if razorpay_client is None:
        return jsonify({"error": "Razorpay is not configured. Set RAZORPAY_KEY_ID and RAZORPAY_KEY_SECRET."}), 503

    data = request.get_json() or {}
    cart_items = data.get('items') or session.get('order', [])
    if not cart_items:
        return jsonify({"error": "Your cart is empty."}), 400

    normalized_items = []
    for item in cart_items:
        quantity = int(item.get('quantity', item.get('qty', 1)) or 0)
        price = float(item.get('price', 0) or 0)
        if quantity <= 0 or price < 0:
            return jsonify({"error": "Invalid cart item."}), 400
        normalized_items.append({
            'name': item.get('name', 'Item'),
            'price': price,
            'quantity': quantity,
            'total': price * quantity,
        })

    session['order'] = normalized_items
    session.modified = True
    amount = sum(item['total'] for item in normalized_items)
    if amount <= 0:
        return jsonify({"error": "Invalid cart amount."}), 400

    amount_in_paise = int(amount * 100)
    payment_data = {
        "amount": amount_in_paise,
        "currency": "INR",
        "payment_capture": 1,
    }

    try:
        order = razorpay_client.order.create(data=payment_data)
        return jsonify(order), 200
    except Exception as e:
        app.logger.exception('Razorpay order creation failed')
        return jsonify({"error": "Razorpay could not create the order. Check your test API keys."}), 502

@app.route('/place_order', methods=['POST'])
@login_required
def place_order():
    user_name = session.get('user', 'Guest User')
    data = request.get_json()  
    if not data:
        return jsonify({"error": "No data received"}), 400

    selected_payment_method = str(data.get('payment_method') or 'Cash on Delivery')

    # If there's an existing 'Cart' booking for this user, upgrade it to a pending order
    try:
        cart_booking = None
        if session.get('user'):
            cart_booking = Booking.query.filter_by(name=user_name, status='Cart').first()

        if cart_booking:
            cart_booking.items_json = json.dumps(data.get('items', []))
            cart_booking.total_price = float(data.get('total_price', 0))
            cart_booking.address = data.get('address', '')
            cart_booking.payment_method = selected_payment_method
            cart_booking.status = 'Pending'
            db.session.commit()
            new_order = cart_booking
        else:
            new_order = Booking(
                name=user_name,
                total_price=float(data.get('total_price', 0)),
                items_json=json.dumps(data.get('items', [])),  
                address=data.get('address', ''),        
                payment_method=selected_payment_method,
                status='Pending'
            )
            db.session.add(new_order)
            db.session.commit()

        # Deduct stock for ordered items
        items_data = data.get('items', [])
        if isinstance(items_data, list):
            for item in items_data:
                name = item.get('name')
                qty = int(item.get('quantity', 1) or 1)
                if name:
                    prod = Menu.query.filter_by(name=name).first()
                    if prod:
                        prod.stock = max(0, prod.stock - qty)
            db.session.commit()

        user_info = User.query.filter_by(fullname=user_name).first()
        customer_phone = "નથી મળ્યો"
        if user_info:
            customer_phone = getattr(user_info, 'phone', user_info.email)

        items_text = ""
        items_data = data.get('items', [])
        if isinstance(items_data, list):
            for item in items_data:
                items_text += f"- {item.get('name', 'Item')} x {item.get('quantity', 1)}\n"
        elif isinstance(items_data, dict):
            for k, v in items_data.items():
                items_text += f"- {k} x {v}\n"
        else:
            items_text = str(items_data)

        full_details = f"""
        --- 👤 ગ્રાહકની વિગત ---
        નામ: {user_name}
        મોબાઈલ/ઈમેઈલ: {customer_phone}
        એડ્રેસ: {data.get('address', 'ટેબલ સર્વિસ / ઓનલાઈન')}
        પેમેન્ટ પદ્ધતિ: {selected_payment_method}
        
        --- 🛒 ઓર્ડર કરેલી આઈટમ્સ ---
        {items_text}
        
        ----------------------
        કુલ બિલ: ₹{new_order.total_price}
        ----------------------
        """

        send_order_alert_to_admin(
            order_id=new_order.id,
            customer_name=user_name,
            total_amount=new_order.total_price,
            items_details=full_details
        )

        session.pop('order', None)
        return jsonify({"success": True, "message": "Order placed successfully!", "payment_method": selected_payment_method}), 200
    except Exception as e:
        db.session.rollback()  
        return jsonify({"error": str(e)}), 500

@app.route('/payment-success', methods=['POST'])
@login_required
def payment_success():
    if razorpay_client is None:
        return jsonify({"status": "error", "message": "Razorpay is not configured."}), 503

    data = request.get_json() or {}
    payment_id = data.get('razorpay_payment_id') or data.get('payment_id')
    razorpay_order_id = data.get('razorpay_order_id')
    signature = data.get('razorpay_signature')
    address = data.get('address', 'Online Order')
    user_name = session.get('user', 'Guest User')

    if not payment_id or not razorpay_order_id or not signature:
        return jsonify({"status": "error", "message": "Incomplete payment details."}), 400

    try:
        razorpay_client.utility.verify_payment_signature({
            'razorpay_payment_id': payment_id,
            'razorpay_order_id': razorpay_order_id,
            'razorpay_signature': signature,
        })
    except Exception:
        return jsonify({"status": "error", "message": "Payment verification failed."}), 400

    cart_items = session.get('order', [])
    amount = sum(float(item.get('total', 0) or 0) for item in cart_items)
    if amount <= 0:
        return jsonify({"status": "error", "message": "Your cart is empty."}), 400

    try:
        new_order = Booking(
            name=user_name,
            address=address,
            total_price=float(amount or 0),
            table_no='Online',
            payment_method='Razorpay',
            status='Pending',
            items_json=json.dumps({
                'items': cart_items,
                'payment_id': payment_id,
                'razorpay_order_id': razorpay_order_id,
                'type': 'Razorpay Payment',
                'address': address
            })
        )
        db.session.add(new_order)

        cart_booking = Booking.query.filter_by(name=user_name, status='Cart').first()
        if cart_booking:
            db.session.delete(cart_booking)

        db.session.commit()

        send_order_alert_to_admin(
            order_id=new_order.id,
            customer_name=user_name,
            total_amount=new_order.total_price,
            items_details=f"Payment ID: {payment_id}\nRazorpay Order ID: {razorpay_order_id}\nAddress: {address}\nPayment Method: Razorpay"
        )

        session.pop('order', None)
        return jsonify({"status": "success", "message": "Order saved successfully!"}), 200
    except Exception as e:
        db.session.rollback()
        return jsonify({"status": "error", "message": str(e)}), 500

@app.route('/razorpay-webhook', methods=['POST'])
def razorpay_webhook():
    if not RAZORPAY_WEBHOOK_SECRET:
        return jsonify({'error': 'Webhook secret is not configured.'}), 503

    raw_body = request.get_data()
    received_signature = request.headers.get('X-Razorpay-Signature', '')
    expected_signature = hmac.new(
        RAZORPAY_WEBHOOK_SECRET.encode('utf-8'),
        raw_body,
        hashlib.sha256,
    ).hexdigest()
    if not hmac.compare_digest(expected_signature, received_signature):
        return jsonify({'error': 'Invalid webhook signature.'}), 400

    payload = request.get_json(silent=True) or {}
    event = payload.get('event', '')
    event_payload = payload.get('payload', {}) or {}
    refund_entity = event_payload.get('refund', {}).get('entity', {}) or {}
    payment_entity = event_payload.get('payment', {}).get('entity', {}) or {}
    payment_id = refund_entity.get('payment_id') or payment_entity.get('id')
    refund_amount = float(refund_entity.get('amount', 0) or payment_entity.get('amount_refunded', 0) or 0) / 100

    if event in ('refund.created', 'refund.processed', 'payment.refunded') and payment_id:
        for booking in Booking.query.filter_by(payment_method='Razorpay').all():
            try:
                payment_data = json.loads(booking.items_json or '{}')
            except (TypeError, ValueError):
                continue
            if payment_data.get('payment_id') == payment_id:
                booking.refund_amount = min(
                    float(booking.total_price or 0),
                    max(float(booking.refund_amount or 0), refund_amount)
                )
                booking.status = 'Refunded' if booking.refund_amount >= float(booking.total_price or 0) else 'Partially Refunded'
                db.session.commit()
                break

    return jsonify({'status': 'ok'}), 200

@app.route('/order-success')
def order_success():
    payment_id = request.args.get('payment_id', 'N/A')
    return render_template('order_success.html', payment_id=payment_id)

# -------- BOOKINGS --------
@app.route('/book_table', methods=['GET', 'POST'])
@login_required
def book_table():
    global TOTAL_TABLES_COUNT  # એડમિન સાઇડથી ઉમેરેલા ટેબલની ડાયનેમિક સંખ્યા મેળવવા માટે
    auto_release_tables()

    if request.method == 'POST':
        name = request.form.get('name')
        mobile = request.form.get('mobile')
        t_no = request.form.get('table_no')
        date = request.form.get('date')
        time = request.form.get('time')

        details = {
            "mobile": mobile,
            "date": date,
            "time": time,
            "type": "Table Booking"
        }

        new_booking = Booking(
            name=name,
            table_no=t_no,
            items_json=json.dumps(details), 
            total_price=0.0,                  
            status="Confirmed"              
        )

        try:
            db.session.add(new_booking)
            db.session.commit()
            
            send_table_booking_alert_to_admin(
                booking_id=new_booking.id,
                customer_name=name,
                table_no=t_no,
                booking_date=date,
                booking_time=time,
                mobile=mobile
            )
            flash("✅ તમારું ટેબલ સફળતાપૂર્વક બુક થઈ ગયું છે!", "success")
            return redirect(url_for('index'))
        except Exception as e:
            db.session.rollback()
            return f"Booking save karvama samasya aavi. Error: {str(e)}"

    # Confirmed અને Booked બંને સ્ટેટસવાળા ટેબલને ફિલ્ટર કરશે
    active_bookings = Booking.query.filter(Booking.status.in_(['Confirmed', 'Booked', 'Active'])).all()
    booked_table_numbers = []
    
    for b in active_bookings:
        if b.table_no and str(b.table_no).strip() != "Online":
            booked_table_numbers.append(str(b.table_no).strip())
    
    # ડાયનેમિક ટેબલ કાઉન્ટ વાપરો (હાર્ડકોડેડ 10 ની જગ્યાએ)
    total_tables_count = TOTAL_TABLES_COUNT if 'TOTAL_TABLES_COUNT' in globals() else 10
    available_count = max(0, total_tables_count - len(booked_table_numbers))

    return render_template('book_table.html', 
                           total_tables=total_tables_count, 
                           booked_tables=booked_table_numbers,
                           available_count=available_count)

from datetime import datetime

@app.route('/admin/book_table/<int:table_no>')
def admin_book_table(table_no):
    if not session.get('is_admin'):
        return redirect(url_for('login'))
    
    existing_booking = Booking.query.filter(
        Booking.table_no == str(table_no), 
        Booking.status.in_(['Booked', 'Confirmed'])
    ).first()
    
    if not existing_booking:
        booking_details = {
            "mobile": "Walk-in", 
            "date": datetime.now().strftime('%Y-%m-%d'), 
            "time": datetime.now().strftime('%I:%M %p'),
            "order_items": []
        }

        new_booking = Booking(
            name="Walk-in Customer",
            table_no=str(table_no),
            items_json=json.dumps(booking_details),
            total_price=0.0,
            status='Confirmed'
        )
        db.session.add(new_booking)
        db.session.commit()

    return redirect(url_for('admin_table_detail', table_no=table_no))



# -------- ADMIN PANEL --------

@app.route('/admin/dashboard')
def admin_dashboard():
    if not session.get('is_admin'): return redirect(url_for('login'))
    all_items = Menu.query.all()
    
    # ઓર્ડર હિસ્ટ્રીમાંથી દરેક આઈટમનો કુલ વેચાયેલ જથ્થો (Total Sold) ગણવા માટે
    sold_counts = {}
    all_bookings = Booking.query.filter(Booking.status != 'Cart').all()
    for b in all_bookings:
        if b.items_json:
            try:
                details = json.loads(b.items_json)
                items_list = []
                if isinstance(details, list):
                    items_list = details
                elif isinstance(details, dict):
                    items_list = details.get('order_items') or details.get('items') or []
                    if not items_list and (details.get('item') or details.get('name')):
                        items_list = [details]
                
                for itm in items_list:
                    if isinstance(itm, dict):
                        name = itm.get('name') or itm.get('item')
                        qty = int(itm.get('quantity', itm.get('qty', 1)) or 1)
                        if name:
                            sold_counts[name] = sold_counts.get(name, 0) + qty
            except Exception:
                pass

    for item in all_items:
        item.total_sold = sold_counts.get(item.name, 0)

    return render_template('admin/dashboard.html', items=all_items)


from datetime import datetime, timedelta
from flask import render_template, request, session, redirect, url_for

from datetime import datetime, timedelta

from datetime import datetime, timedelta

@app.route('/admin/analytics')
def admin_analytics():
    if not session.get('is_admin'): 
        return redirect(url_for('login'))
    
    start_date_str = request.args.get('start_date')
    end_date_str = request.args.get('end_date')

    today = datetime.now().date()
    
    custom_range = False
    if start_date_str and end_date_str:
        start_date = datetime.strptime(start_date_str, '%Y-%m-%d').date()
        end_date = datetime.strptime(end_date_str, '%Y-%m-%d').date()
        custom_range = True
    else:
        start_date = today.replace(day=1)
        end_date = today

    try:
        # ૧. આ ફક્ત નીચેના ટેબલ અને ગ્રાફ માટે છે જે ઉપર ફિલટર કરેલી તારીખ મુજબ બદલાશે
        orders = Booking.query.filter(
            Booking.date_ordered >= datetime.combine(start_date, datetime.min.time()),
            Booking.date_ordered <= datetime.combine(end_date, datetime.max.time())
        ).order_by(Booking.date_ordered.desc()).all()

        # Sync refunds already processed in Razorpay when no webhook was received.
        if razorpay_client:
            refund_sync_changed = False
            for order in orders:
                if order.payment_method != 'Razorpay':
                    continue
                try:
                    payment_data = json.loads(order.items_json or '{}')
                    payment_id = payment_data.get('payment_id')
                    if not payment_id:
                        continue
                    payment = razorpay_client.payment.fetch(payment_id)
                    amount_refunded = float(payment.get('amount_refunded', 0) or 0) / 100
                    if amount_refunded > float(order.refund_amount or 0):
                        order.refund_amount = min(float(order.total_price or 0), amount_refunded)
                        order.status = 'Refunded' if order.refund_amount >= float(order.total_price or 0) else 'Partially Refunded'
                        refund_sync_changed = True
                except Exception:
                    continue
            if refund_sync_changed:
                db.session.commit()

        def refund_for(booking):
            stored_amount = float(getattr(booking, 'refund_amount', 0) or 0)
            if stored_amount > 0:
                return min(float(booking.total_price or 0), stored_amount)
            if str(getattr(booking, 'status', '') or '').strip().lower() in ('refunded', 'partially refunded'):
                return float(booking.total_price or 0)
            return 0.0

        def revenue_for(bookings):
            return sum(max(0, float(o.total_price or 0) - refund_for(o)) for o in bookings)

        refund_revenue = sum(refund_for(o) for o in orders)
        total_revenue = revenue_for(orders)

        daily_totals = {}
        for order in orders:
            order_day = order.date_ordered.date() if order.date_ordered else start_date
            day_total = daily_totals.setdefault(order_day, {'revenue': 0, 'refund': 0, 'orders': 0})
            day_total['orders'] += 1
            day_total['refund'] += refund_for(order)
            day_total['revenue'] += max(0, float(order.total_price or 0) - refund_for(order))
        daily_revenue = sorted(daily_totals.items(), reverse=True)

        # Determine offline (table) vs online orders.
        def is_offline_booking(b):
            t = getattr(b, 'table_no', None)
            if t is None:
                return False
            ts = str(t).strip().lower()
            if ts in ['', 'none', 'online', '0', 'null']:
                return False
            return True

        offline_orders = [o for o in orders if is_offline_booking(o)]
        online_orders = [o for o in orders if not is_offline_booking(o)]

        online_revenue = revenue_for(online_orders)
        offline_revenue = revenue_for(offline_orders)
        total_orders_count = len(orders)

        # કેટેગરી અને આઈટમ વાઈઝ વેચાયેલ સ્ટોકની ગણતરી (પસંદ કરેલી તારીખ મુજબ)
        item_sold_stats = {}
        category_sold_stats = {}
        menu_items = Menu.query.all()
        prod_cat_map = {m.name: m.category for m in menu_items}

        for order in orders:
            if getattr(order, 'status', '') == 'Cart':
                continue
            if order.items_json:
                try:
                    details = json.loads(order.items_json)
                    items_list = []
                    if isinstance(details, list):
                        items_list = details
                    elif isinstance(details, dict):
                        items_list = details.get('order_items') or details.get('items') or []
                        if not items_list and (details.get('item') or details.get('name')):
                            items_list = [details]
                    
                    for itm in items_list:
                        if isinstance(itm, dict):
                            name = itm.get('name') or itm.get('item')
                            qty = int(itm.get('quantity', itm.get('qty', 1)) or 1)
                            if name:
                                item_sold_stats[name] = item_sold_stats.get(name, 0) + qty
                                cat = prod_cat_map.get(name, 'Other')
                                category_sold_stats[cat] = category_sold_stats.get(cat, 0) + qty
                except Exception:
                    pass

        # The daily card follows the selected range; without a filter it shows today.
        today_start = datetime.combine(today, datetime.min.time())
        today_end = datetime.combine(today, datetime.max.time())
        if custom_range:
            today_revenue = revenue_for(orders)
        else:
            today_orders = Booking.query.filter(Booking.date_ordered >= today_start, Booking.date_ordered <= today_end).all()
            today_revenue = revenue_for(today_orders)

        if custom_range:
            weekly_revenue = revenue_for(orders)
            monthly_revenue = revenue_for(orders)
        else:
            week_ago = datetime.combine(today - timedelta(days=7), datetime.min.time())
            weekly_orders = Booking.query.filter(Booking.date_ordered >= week_ago, Booking.date_ordered <= today_end).all()
            weekly_revenue = revenue_for(weekly_orders)

            month_start = datetime.combine(today.replace(day=1), datetime.min.time())
            monthly_orders = Booking.query.filter(Booking.date_ordered >= month_start, Booking.date_ordered <= today_end).all()
            monthly_revenue = revenue_for(monthly_orders)

    except Exception as e:
        print("Analytics Error:", e)
        orders = []
        total_revenue = 0
        refund_revenue = 0
        daily_revenue = []
        online_revenue = 0
        offline_revenue = 0
        total_orders_count = 0
        today_revenue = 0
        weekly_revenue = 0
        monthly_revenue = 0
        item_sold_stats = {}
        category_sold_stats = {}

    return render_template('admin/analytics.html',
                           orders=orders,
                           total_revenue=total_revenue,
                           refund_revenue=refund_revenue,
                           daily_revenue=daily_revenue,
                           online_revenue=online_revenue,
                           offline_revenue=offline_revenue,
                           total_orders_count=total_orders_count,
                           today_revenue=today_revenue,
                           weekly_revenue=weekly_revenue,
                           monthly_revenue=monthly_revenue,
                           item_sold_stats=item_sold_stats,
                           category_sold_stats=category_sold_stats,
                           start_date=start_date.strftime('%Y-%m-%d'),
                           end_date=end_date.strftime('%Y-%m-%d'))

@app.route('/admin/messages')
def admin_messages():
    if not session.get('is_admin'): return redirect(url_for('login'))
    messages = ContactMessage.query.order_by(ContactMessage.date_sent.desc()).all()
    return render_template('admin/admin_messages.html', messages=messages)

@app.route('/admin/users')
def manage_users():
    if not session.get('is_admin'): return redirect(url_for('login'))
    all_users = User.query.all() 
    return render_template('admin/manage_users.html', users=all_users)

@app.route('/admin/delete_user/<int:id>')
def delete_user(id):
    if not session.get('is_admin'): return redirect(url_for('login'))
    user_to_delete = User.query.get_or_404(id)
    try:
        db.session.delete(user_to_delete)
        db.session.commit()
        return redirect(url_for('manage_users'))
    except Exception:
        db.session.rollback()
        return "User delete karvama bhul aavi."


        
    
@app.route('/admin/tables')
def manage_tables():
    if not session.get('is_admin'): 
        return redirect(url_for('login'))
    
    global TOTAL_TABLES_COUNT
    auto_release_tables()
    
    active_bookings = Booking.query.filter(Booking.status.in_(['Confirmed', 'Booked', 'Active'])).all()
    
    booked_table_numbers = []
    valid_bookings = []
    
    for b in active_bookings:
        if b.table_no and str(b.table_no).strip() != "Online":
            booked_table_numbers.append(str(b.table_no).strip())
            try:
                b.details = json.loads(b.items_json) if b.items_json else {"mobile": "N/A", "date": "N/A", "time": "N/A"}
            except Exception:
                b.details = {"mobile": "N/A", "date": "N/A", "time": "N/A"}
            valid_bookings.append(b)
    
    total_booked_tables = len(booked_table_numbers)
    
    today_revenue_result = db.session.query(
        func.sum(Booking.total_price)
    ).filter(
        Booking.status.in_(['Completed', 'Confirmed', 'Booked'])
    ).scalar()

    today_revenue = today_revenue_result if today_revenue_result else 0.0

    return render_template(
        'admin/manage_tables.html', 
        total_tables=TOTAL_TABLES_COUNT,  # <-- અહીં ગ્લોબલ વેરીએબલ વાપરો
        booked_tables=booked_table_numbers, 
        bookings=valid_bookings,
        total_booked_tables=total_booked_tables,
        today_revenue=today_revenue
    )

@app.route('/admin/release_table/<int:id>')
def release_table(id):
    if not session.get('is_admin'): return redirect(url_for('login'))
    booking = Booking.query.get_or_404(id)
    try:
        booking.status = 'Completed'
        db.session.commit()
        flash("Table released successfully!", "success")
    except Exception:
        db.session.rollback()
        flash("Table release failed.", "danger")
    return redirect(url_for('manage_tables'))


def category_page_endpoint(category):
    category_pages = {
        'Icecream': 'icecream',
        'Sundaes': 'sundaes',
        'Cups & Cones': 'cones',
        'Milkshakes': 'milkshakes',
        'Special Desserts': 'special_desserts',
        'Lassi': 'lassi',
    }
    return category_pages.get(category, 'menu')


@app.route('/admin/add-product', methods=['GET', 'POST'])
@login_required
def admin_add_product():
    if not session.get('is_admin'): 
        return redirect(url_for('index'))
        
    if request.method == 'POST':
        name = request.form.get('pname')
        description = request.form.get('description')
        price = request.form.get('price')
        category = request.form.get('category')
        stock = request.form.get('stock')
        stock_val = int(stock) if stock and stock.isdigit() else 100

        uploaded_files = request.files.getlist('pimages')
        image_paths = save_uploaded_images(uploaded_files, max_images=5)

        if not image_paths:
            image_paths = ['Icecream/default.jpg']

        main_image = image_paths[0]
        images_json = json.dumps(image_paths)

        new_item = Menu(
            name=name,
            description=description,
            price=float(price),
            category=category,
            image_url=main_image,
            image_url_2=image_paths[1] if len(image_paths) > 1 else None,
            image_url_3=image_paths[2] if len(image_paths) > 2 else None,
            images_json=images_json,
            stock=stock_val
        )
        db.session.add(new_item)
        db.session.commit()
        
        flash("Product મલ્ટિપલ ઈમેજીસ અને ડિસ્ક્રિપ્શન સાથે ઉમેરવામાં આવી!")
        return redirect(url_for(category_page_endpoint(category)))
        
    return render_template('admin/add_product.html')


@app.route('/admin/delete/<int:id>')
def delete_product(id):
    if not session.get('is_admin'): return redirect(url_for('login'))
    product = Menu.query.get_or_404(id)
    try:
        db.session.delete(product)
        db.session.commit()
        return redirect(url_for('admin_dashboard'))
    except Exception:
        db.session.rollback() 
        return "Product delete karvama bhul aavi."
@app.route('/admin/edit/<int:id>', methods=['GET', 'POST'])
def edit_product(id):
    if not session.get('is_admin'): 
        return redirect(url_for('login'))
        
    product = Menu.query.get_or_404(id)
    
    if request.method == 'POST':
        product.name = request.form['name']
        product.price = request.form['price']
        product.category = request.form['category']
        product.description = request.form.get('description')
        stock = request.form.get('stock')
        if stock and stock.isdigit():
            product.stock = int(stock)
        
        # 📸 Multi-image upload handling
        files = request.files.getlist('images')

        if files and files[0].filename != '':
            image_paths = save_uploaded_images(files, max_images=5)
            if image_paths:
                product.image_url = image_paths[0]
                product.image_url_2 = image_paths[1] if len(image_paths) > 1 else None
                product.image_url_3 = image_paths[2] if len(image_paths) > 2 else None
                product.images_json = json.dumps(image_paths)

        try:
            db.session.commit()
            return redirect(url_for('admin_dashboard'))
        except Exception as e:
            db.session.rollback()
            print("Error updating product:", e)
            return "Product update karvama bhul aavi."

    return render_template('admin/edit_product.html', product=product)

@app.route('/admin/delete_order/<int:id>')
@login_required
def delete_order(id):
    if not session.get('is_admin'): return redirect(url_for('login'))
    order_item = Booking.query.get_or_404(id)
    try:
        db.session.delete(order_item)
        db.session.commit()
        flash("Order deleted successfully!")
    except Exception:
        db.session.rollback()
    return redirect(url_for('order_history'))

@app.route('/admin/orders')
@login_required
def order_history():
    if not session.get('is_admin'): return redirect(url_for('login'))
    
    # પેન્ડિંગ ઓર્ડરની સંખ્યા ગણવા માટે આ લાઈન ઉમેરી છે
    pending_count = Booking.query.filter_by(status='Pending').count()
    
    all_orders = Booking.query.order_by(Booking.id.desc()).all() 
    
    # ટેમ્પ્લેટમાં pending_count પાસ કર્યો છે
    return render_template('admin/order_history.html', orders=all_orders, pending_count=pending_count)

@app.route('/admin/order/<int:id>')
@login_required
def admin_order_details(id):
    if not session.get('is_admin'): return redirect(url_for('login'))
    order = Booking.query.get_or_404(id)
    return render_template('admin/order_details.html', order=order)

@app.route('/admin/table_history')
def table_history():
    if not session.get('is_admin'): return redirect(url_for('login'))
    tables = Booking.query.filter_by(status='Completed').all()
    return render_template('admin/table_history.html', orders=tables)

@app.route('/admin/online_order_history')
def online_order_history():
    # જો યૂઝર લોગઈન ન હોય તો લોગઈન પેજ પર મોકલી દો
    if 'user_name' not in session and 'user_id' not in session: 
        return redirect(url_for('login'))
    
    # લોગઈન યુઝરનું નામ મેળવો (તમારા સેશનના નામ મુજબ 'username' કે 'name' હોઈ શકે)
    current_user_name = session.get('user_name') # અથવા session.get('name')
    
    # ફક્ત આ જ યૂઝરના ઓર્ડર ડેટાબેઝમાંથી શોધો
    # (તમારા મોડેલનું સાચું નામ અહીં લખવું, જેમ કે Order કે Booking)
    user_orders = Order.query.filter_by(name=current_user_name).all() 
    
    return render_template('admin/online_orders.html', orders=user_orders)

@app.route('/update_profile', methods=['POST'])
@login_required
def update_profile():
    if not validate_csrf_token():
        flash("Your session expired. Please refresh and try again.", "error")
        return redirect(url_for('my_account'))
    user = db.session.get(User, session['user_id'])
    if not user:
        session.clear()
        return redirect(url_for('login'))
    fullname = (request.form.get('username') or user.fullname).strip()
    email = (request.form.get('email') or user.email).strip().lower()
    mobile = (request.form.get('mobile') or user.phone).strip()
    new_password = request.form.get('password') or ''
    if len(fullname) < 2:
        flash("Please enter a valid name.", "error")
        return redirect(url_for('my_account'))
    if not re.fullmatch(r'[^@\s]+@[^@\s]+\.[^@\s]+', email):
        flash("Please enter a valid email address.", "error")
        return redirect(url_for('my_account'))
    if not re.fullmatch(r'\d{10}', mobile):
        flash("Phone number must contain exactly 10 digits.", "error")
        return redirect(url_for('my_account'))
    if email != user.email and User.query.filter_by(email=email).first():
        flash("Email is already in use.", "error")
        return redirect(url_for('my_account'))
    if new_password and not password_is_valid(new_password):
        flash("Password must be 8+ characters and include uppercase, lowercase, and a number.", "error")
        return redirect(url_for('my_account'))
    user.fullname = fullname
    user.email = email
    user.phone = mobile
    if new_password:
        user.password = generate_password_hash(new_password)
    db.session.commit()
    session['user'] = user.fullname
    session['email'] = user.email
    flash("Profile updated successfully.", "success")
    return redirect(url_for('my_account'))

@app.route('/delete_user_order/<int:id>', methods=['POST'])
@login_required
def delete_user_order(id):
    if not validate_csrf_token():
        flash("Invalid request.", "error")
        return redirect(url_for('my_orders'))
    user = db.session.get(User, session['user_id'])
    if session.get('is_admin'):
        item_to_delete = db.session.get(Booking, id)
        if not item_to_delete:
            return "Order not found.", 404
    else:
        if not user:
            session.clear()
            return redirect(url_for('login'))
        item_to_delete = Booking.query.filter_by(id=id, name=user.fullname).first_or_404()
    db.session.delete(item_to_delete)
    db.session.commit()
    return redirect(url_for('admin_orders') if session.get('is_admin') else url_for('my_orders'))
    
@app.route('/my_account')
@login_required
def my_account():
    user = db.session.get(User, session['user_id'])
    if not user:
        session.clear()
        return redirect(url_for('login'))
    bookings = Booking.query.filter_by(name=user.fullname).all()
    return render_template('my_account.html', user=user, bookings=bookings, user_messages=[])
# ૧. ઓર્ડર મેનેજમેન્ટ પેજ માટેનો રૂટ
@app.route('/admin/manage_orders')
def manage_orders():
    all_bookings = Booking.query.all()
    orders = [b for b in all_bookings if not b.table_no or str(b.table_no).lower() in ['', 'none', 'online', '0', 'null']]
    return render_template('admin/manage_orders.html', orders=orders)

# ૩. ઓર્ડર કન્ફર્મ કરવા માટેનો રૂટ
@app.route('/admin/confirm_order/<int:order_id>')
def confirm_order(order_id):
    order = Booking.query.get_or_404(order_id)
    order.status = "Confirmed"  # અહીં સ્ટેટસ અપડેટ થશે
    db.session.commit()
    return redirect(url_for('admin_orders'))

@app.route('/admin/delete_message/<int:msg_id>', methods=['POST'])
@login_required
def delete_message(msg_id):
    if not session.get('is_admin'):
        return redirect(url_for('login'))

    # Message શોધો
    message = ContactMessage.query.get_or_404(msg_id)

    try:
        # SQLAlchemy વડે Delete કરો
        db.session.delete(message)
        db.session.commit()

        flash("✅ Message deleted successfully!", "success")

    except Exception as e:
        db.session.rollback()
        print(f"❌ Delete Error: {e}")
        flash("❌ Message delete failed!", "danger")

    return redirect(url_for('admin_messages'))

# ------------------ ADMIN TABLE LIVE ORDER & BILLING ------------------

@app.route('/admin/table_detail/<table_no>')
def admin_table_detail(table_no):
    if not session.get('is_admin'): 
        return redirect(url_for('login'))
    
    # એક્ટિવ બુકિંગ શોધો (status Confirmed અથવા Booked)
    booking = Booking.query.filter(
        Booking.table_no == str(table_no), 
        Booking.status.in_(['Confirmed', 'Booked'])
    ).first()
    
    items_list = []
    if booking and booking.items_json:
        try:
            details = json.loads(booking.items_json)
            items_list = details.get('order_items', [])
        except Exception:
            items_list = []

    # કુલ બુક થયેલા ટેબલની સંખ્યા
    total_booked_tables = Booking.query.filter(
        Booking.status.in_(['Confirmed', 'Booked'])
    ).count()

    # આજનું ટોટલ રેવેન્યુ
    today_revenue_result = db.session.query(
        func.sum(Booking.total_price)
    ).filter(
        Booking.status.in_(['Completed', 'Confirmed', 'Booked'])
    ).scalar()
    today_revenue = today_revenue_result if today_revenue_result else 0.0

    all_menu_items = Menu.query.all()

    return render_template(
        'admin/table_detail.html', 
        table_no=table_no, 
        booking=booking, 
        items_list=items_list, 
        menu_items=all_menu_items,
        total_booked_tables=total_booked_tables,
        today_revenue=today_revenue
    )


@app.route('/admin/add_item', methods=['GET', 'POST'])
def admin_add_item():
    if not session.get('is_admin'):
        return redirect(url_for('login'))
        
    if request.method == 'POST':
        name = request.form.get('pname')
        description = request.form.get('description')
        price = float(request.form.get('price'))
        category = request.form.get('category')
        uploaded_files = request.files.getlist('pimages')
        image_paths = save_uploaded_images(uploaded_files, max_images=5)

        if not image_paths:
            image_paths = ['Icecream/default.jpg']

        new_item = Menu(
            name=name,
            description=description,
            price=price,
            category=category,
            image_url=image_paths[0],
            image_url_2=image_paths[1] if len(image_paths) > 1 else None,
            image_url_3=image_paths[2] if len(image_paths) > 2 else None,
            images_json=json.dumps(image_paths)
        )
        db.session.add(new_item)
        db.session.commit()
        
        return redirect(url_for('menu'))
        
    return render_template('admin/add_product.html')
# Customer Name અને Details Edit કરવા માટેનો Route
@app.route('/admin/update_customer/<int:booking_id>', methods=['POST'])
def update_customer(booking_id):
    if not session.get('is_admin'):
        return redirect(url_for('login'))
    
    booking = Booking.query.get_or_404(booking_id)
    new_name = request.form.get('customer_name')
    new_mobile = request.form.get('customer_mobile')
    
    if new_name:
        booking.name = new_name
        
        # items_json માં રહેલો મોબાઈલ નંબર પણ અપડેટ કરો
        try:
            details = json.loads(booking.items_json) if booking.items_json else {}
        except Exception:
            details = {}
            
        if new_mobile:
            details['mobile'] = new_mobile
            
        booking.items_json = json.dumps(details)
        
        db.session.commit()
        flash("✅ Customer details updated successfully!", "success")
        
    return redirect(url_for('admin_table_detail', table_no=booking.table_no))

@app.route('/admin/update_customer_name/<int:booking_id>', methods=['POST'])
def update_customer_name(booking_id):
    # ૧. ફોર્મમાંથી નવું નામ મેળવો
    new_name = request.form.get('customer_name')
    
    # ૨. ડેટાબેઝમાંથી બુકિંગ શોધો (તમારા Model નામ મુજબ બદલો, દા.ત. Booking)
    booking = Booking.query.get_or_404(booking_id)
    
    if booking:
        # ૩. નામ અપડેટ કરો
        booking.name = new_name
        db.session.commit()
        flash('ગ્રાહકનું નામ સફળતાપૂર્વક અપડેટ થઈ ગયું!', 'success')
    else:
        flash('બુકિંગ મળ્યું નથી!', 'danger')
        
    # ૪. ફરીથી લાઇવ ટેબલ પેજ પર રીડાયરેક્ટ કરો (તમારા રૂટનું નામ અહીં લખો)
    return redirect(request.referrer or url_for('admin_tables'))

@app.route('/admin/update_customer_info/<int:booking_id>', methods=['POST'])
def update_customer_info(booking_id):
    booking = Booking.query.get_or_404(booking_id)
    
    # ફોર્મમાંથી મેળવેલ નવું નામ અને મોટો નંબર
    new_name = request.form.get('customer_name')
    new_mobile = request.form.get('customer_mobile')
    
    if new_name:
        booking.name = new_name
    if new_mobile:
        booking.mobile = new_mobile
        
    db.session.commit()
    
    # પાછા એ જ ટેબલ ડિટેઇલ પેજ પર રીડાયરેક્ટ કરો
    return redirect(url_for('admin_table_detail', table_no=booking.table_no))
@app.route('/admin/remove_item_from_table/<int:booking_id>/<int:item_index>')
def remove_item_from_table(booking_id, item_index):
    if not session.get('is_admin'): return redirect(url_for('login'))
    
    booking = Booking.query.get_or_404(booking_id)
    try:
        details = json.loads(booking.items_json)
        items = details.get('order_items', [])
        
        if 0 <= item_index < len(items):
            removed_item = items.pop(item_index)
            booking.total_price -= removed_item.get('total', 0)
            details['order_items'] = items
            booking.items_json = json.dumps(details)
            db.session.commit()
            flash("🗑️ આઇટમ રદ કરવામાં આવી!", "danger")
    except Exception as e:
        db.session.rollback()

    return redirect(url_for('admin_table_detail', table_no=booking.table_no))


@app.route('/admin/add_item_to_table/<int:booking_id>', methods=['POST'])
def add_item_to_table(booking_id):
    if not session.get('is_admin'):
        return redirect(url_for('login'))

    booking = Booking.query.get_or_404(booking_id)
    menu_item_id = request.form.get('menu_item_id')
    quantity = int(request.form.get('quantity', 1))

    if not menu_item_id:
        flash('કૃપા કરીને એક આઈટમ પસંદ કરો.', 'danger')
        return redirect(url_for('admin_table_detail', table_no=booking.table_no))

    menu_item = Menu.query.get(menu_item_id)
    if not menu_item:
        flash('આઈટમ મળ્યું નથી.', 'danger')
        return redirect(url_for('admin_table_detail', table_no=booking.table_no))

    # prepare item entry
    item_entry = {
        'id': menu_item.id,
        'name': menu_item.name,
        'price': float(menu_item.price),
        'quantity': int(quantity),
        'total': float(menu_item.price) * int(quantity)
    }

    try:
        details = json.loads(booking.items_json) if booking.items_json else {}
    except Exception:
        details = {}

    items = details.get('order_items', [])
    items.append(item_entry)
    details['order_items'] = items

    booking.items_json = json.dumps(details)
    booking.total_price = float((booking.total_price or 0.0) + item_entry['total'])

    try:
        db.session.commit()
        flash('આઈટમ સફળતાપૂર્વક બિલમાં ઉમેરવામાં આવ્યું.', 'success')
    except Exception as e:
        db.session.rollback()
        flash('આઈટમ ઉમેરતી વખતે ભૂલ આવી.', 'danger')

    return redirect(url_for('admin_table_detail', table_no=booking.table_no))

# જો તમારી પાસે Table નું સીધું Model ન હોય, તો System Setting અથવા Global Variable થી Count વધારી શકાય:
TOTAL_TABLES_COUNT = 10  # ગ્લોબલ વેરીએબલ (Default ટેબલ્સ)

@app.route('/admin/add_table', methods=['POST'])
def add_table():
    if not session.get('is_admin'): 
        return redirect(url_for('login'))
    
    global TOTAL_TABLES_COUNT
    new_table_no = request.form.get('table_number')
    
    if new_table_no:
        new_table_no = int(new_table_no)
        # જો નવો ટેબલ નંબર હાલના કુલ ટેબલ કરતાં મોટો હોય તો સંખ્યા વધારો
        if new_table_no > TOTAL_TABLES_COUNT:
            TOTAL_TABLES_COUNT = new_table_no
        else:
            TOTAL_TABLES_COUNT += 1
            
        flash(f"✅ Table #{TOTAL_TABLES_COUNT} સફળતાપૂર્વક ઉમેરાઈ ગયું!", "success")
    
    return redirect(url_for('manage_tables'))

# -------- GENERAL PAGES & CATEGORIES --------

@app.route('/menu')
def menu(): 
    return render_template('menu.html')

@app.route('/contact', methods=['GET', 'POST'])
@login_required
def contact():
    if request.method == 'POST':
        name = request.form.get('name')
        email = request.form.get('email')
        subject = request.form.get('subject')
        message = request.form.get('message')

        new_msg = ContactMessage(name=name, email=email, subject=subject, message=message)
        try:
            db.session.add(new_msg)
            db.session.commit()
            return f"<script>alert('Tamaro message safaltapurvak moklai gayo che!'); window.location.href='/contact';</script>"
        except Exception:
            db.session.rollback()
            return "Message mokalvama kaik bhul aavi che."
    return render_template('contact.html')

@app.route('/admin/add_product', methods=['GET', 'POST'])
def add_product():
    if request.method == 'POST':
        pname = request.form.get('pname')
        category = request.form.get('category')
        price = request.form.get('price')
        stock = request.form.get('stock')
        stock_val = int(stock) if stock and stock.isdigit() else 100
        
        # મલ્ટિપલ ફાઈલ્સ મેળવવા માટે getlist નો ઉપયોગ
        uploaded_files = request.files.getlist('pimages')
        image_paths = save_uploaded_images(uploaded_files, max_images=5)

        if not image_paths:
            image_paths = ['Icecream/default.jpg']

        new_item = Menu(
            name=pname,
            category=category,
            price=float(price),
            image_url=image_paths[0],
            image_url_2=image_paths[1] if len(image_paths) > 1 else None,
            image_url_3=image_paths[2] if len(image_paths) > 2 else None,
            images_json=json.dumps(image_paths),
            stock=stock_val
        )
        db.session.add(new_item)
        db.session.commit()

        return redirect(url_for(category_page_endpoint(category)))

    return render_template('admin/add_product.html')

@app.route('/admin/complete_bill/<int:booking_id>')
def complete_bill(booking_id):
    booking = Booking.query.get_or_404(booking_id)
    
    # Normalize table-order JSON so every item is printed on the receipt.
    try:
        details = json.loads(booking.items_json) if booking.items_json else {}
        if isinstance(details, list):
            raw_items = details
        elif isinstance(details, dict):
            raw_items = details.get('order_items') or details.get('items') or [details]
        else:
            raw_items = []

        items = []
        for item in raw_items:
            if not isinstance(item, dict):
                continue
            quantity = item.get('quantity', item.get('qty', 1)) or 1
            price = float(item.get('price', 0) or 0)
            total = float(item.get('total', price * float(quantity)) or 0)
            items.append({
                'name': item.get('name') or item.get('item') or item.get('type') or 'Item',
                'quantity': quantity,
                'price': price,
                'total': total
            })
    except Exception:
        items = []
    
    return render_template('admin/bill_receipt.html', booking=booking, items=items)

@app.route('/admin/delete_table', methods=['POST'])
def delete_table():
    table_number = request.form.get('table_number', type=int)
    
    # અહીં તમારા ડેટાબેઝ અથવા ગ્લોબલ વેરિએબલમાંથી ટેબલ ડિલીટ કરવાનો લોજિક લખો
    # દા.ત. જો total_tables સેવ કરેલ હોય તો:
    # global total_tables
    # if total_tables > 1:
    #     total_tables -= 1
    
    flash("Table removed successfully!", "success")
    return redirect(url_for('manage_tables'))  # અથવા તમારા મેનેજ ટેબલ વાળા રૂટનું નામ



@app.route('/admin/orders')
def admin_orders():
    # બધા ઓર્ડર અથવા માત્ર પેન્ડિંગ ઓર્ડર મેળવો
    orders = Booking.query.order_by(Booking.id.desc()).all() 
    return render_template('admin/orders.html', orders=orders)

@app.route('/about')
def about(): 
    return render_template('about.html')

@app.route('/explore')
@login_required
def explore(): 
    return render_template('explore.html')

@app.route('/menu/icecream')
def icecream():
    items = Menu.query.filter_by(category='Icecream').all()
    return render_template('icecream.html', items=items)

@app.route('/menu/sundaes')
def sundaes():
    items = Menu.query.filter_by(category='Sundaes').all()
    return render_template('sundaes.html', items=items)

@app.route('/menu/cones')
def cones():
    items = Menu.query.filter_by(category='Cups & Cones').all()
    return render_template('cones.html', items=items)

@app.route('/menu/milkshakes')
def milkshakes():
    items = Menu.query.filter_by(category='Milkshakes').all()
    return render_template('milkshakes.html', items=items)

@app.route('/menu/special-desserts')
def special_desserts():
    items = Menu.query.filter_by(category='Special Desserts').all()
    return render_template('special_desserts.html', items=items)

@app.route('/menu/lassi')
def lassi():
    items = Menu.query.filter_by(category='Lassi').all()
    return render_template('lassi.html', items=items)

@app.route('/cart')
@login_required
def cart():
    return render_template('cart.html')

# -------- OFFERS & HISTORY --------

@app.route('/offers/sunday')
@login_required
def sunday_offers(): 
    return render_template('sundayoffers.html')

@app.route('/offers/festival')
@login_required
def festival_offers(): 
    return render_template('fastival.html')

@app.route('/offers/birthday')
@login_required
def birthday_offers(): 
    return render_template('birthday.html')

@app.route('/my_orders')
@login_required
def my_orders():
    user_name = session.get('user')
    # Exclude temporary 'Cart' bookings so only placed orders appear
    user_orders = Booking.query.filter(Booking.name == user_name, Booking.status != 'Cart').order_by(Booking.id.desc()).all()
    return render_template('my_orders.html', orders=user_orders)

@app.route('/cancel_order/<int:id>')
@login_required
def cancel_order(id):  
    user_name = session.get('user')
    order_item = Booking.query.filter_by(id=id, name=user_name, status='Pending').first()
    if order_item:
        try:
            if order_item.items_json:
                try:
                    items_data = json.loads(order_item.items_json)
                    if isinstance(items_data, list):
                        for item in items_data:
                            name = item.get('name')
                            qty = int(item.get('quantity', 1) or 1)
                            if name:
                                prod = Menu.query.filter_by(name=name).first()
                                if prod:
                                    prod.stock += qty
                except Exception:
                    pass
            db.session.delete(order_item)
            db.session.commit()
        except Exception:
            db.session.rollback()
    return redirect(url_for('my_orders'))

@app.context_processor
def inject_pending_count():
    try:
        pending = Booking.query.filter_by(status='Pending').count()
    except Exception:
        pending = 0

    # Cart info from session to show on every page (cart icon/count)
    try:
        cart = session.get('order', []) or []
        cart_count = sum(int(item.get('quantity', 0)) for item in cart)
        cart_total = sum(float(item.get('total', 0)) for item in cart)
    except Exception:
        cart_count = 0
        cart_total = 0.0

    return dict(pending_count=pending, cart_count=cart_count, cart_total=cart_total,
                razorpay_key_id=RAZORPAY_KEY_ID)

if __name__ == '__main__':
    app.run(host='0.0.0.0', port=5000, debug=True)