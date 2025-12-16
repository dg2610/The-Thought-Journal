import os
import re
import random
from datetime import datetime, timedelta
from functools import wraps

import bleach
from dotenv import load_dotenv
from flask import Flask, render_template, request, redirect, url_for, flash, jsonify
from flask_caching import Cache
from flask_login import LoginManager, UserMixin, login_user, logout_user, login_required, current_user
from flask_mail import Mail, Message
from flask_sqlalchemy import SQLAlchemy
from flask_wtf import FlaskForm
from itsdangerous import URLSafeTimedSerializer, SignatureExpired
from werkzeug.security import generate_password_hash, check_password_hash
from wtforms import StringField, PasswordField, TextAreaField, SelectField, SubmitField, BooleanField
from wtforms.validators import DataRequired, Email, EqualTo, ValidationError
from sqlalchemy import text


from config import Config

load_dotenv()  # Load .env file

# ----------------- App Setup ----------------- #
app = Flask(__name__)
app.config.from_object(Config)
app.config['ADMIN_EMAIL'] = os.environ.get('ADMIN_EMAIL')

db = SQLAlchemy(app)
login_manager = LoginManager(app)
mail = Mail(app)
cache = Cache(app)
serializer = URLSafeTimedSerializer(app.config['SECRET_KEY'])


# ----------------- Database Models ----------------- #
class User(UserMixin, db.Model):
    id = db.Column(db.Integer, primary_key=True)
    email = db.Column(db.String(120), unique=True, nullable=False)
    name = db.Column(db.String(100))
    password_hash = db.Column(db.String(200))
    is_verified = db.Column(db.Boolean, default=False)
    verification_code = db.Column(db.String(10), nullable=True)
    code_sent_at = db.Column(db.DateTime, nullable=True)
    is_admin = db.Column(db.Boolean, default=False)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    
    posts = db.relationship('Post', backref='author_rel', lazy=True)
    comments = db.relationship('Comment', backref='author', lazy=True)
    user_likes = db.relationship('Like', backref='user_rel', lazy=True)

    def set_password(self, password):
        self.password_hash = generate_password_hash(password)

    def check_password(self, password):
        return check_password_hash(self.password_hash, password)


class Category(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(50), unique=True)
    slug = db.Column(db.String(50), unique=True)
    description = db.Column(db.String(200))
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    
    posts = db.relationship('Post', backref='category', lazy=True)


class Post(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    title = db.Column(db.String(200), nullable=False)
    content = db.Column(db.Text, nullable=False)
    excerpt = db.Column(db.String(300))
    
    category_id = db.Column(db.Integer, db.ForeignKey('category.id'))
    author_id = db.Column(db.Integer, db.ForeignKey('user.id'))
    
    is_published = db.Column(db.Boolean, default=False)
    like_count = db.Column(db.Integer, default=0)
    liked_by = db.Column(db.Text, default='')
    
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    
    comments = db.relationship('Comment', backref='post', lazy=True, cascade='all, delete-orphan')
    post_likes = db.relationship('Like', backref='post_rel', lazy=True, cascade='all, delete-orphan')


class Comment(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    content = db.Column(db.Text, nullable=False)
    post_id = db.Column(db.Integer, db.ForeignKey('post.id'))
    user_id = db.Column(db.Integer, db.ForeignKey('user.id'))
    is_approved = db.Column(db.Boolean, default=True)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)


class Like(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('user.id'))
    post_id = db.Column(db.Integer, db.ForeignKey('post.id'))
    created_at = db.Column(db.DateTime, default=datetime.utcnow)


class Quote(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    text = db.Column(db.Text, nullable=False)
    author = db.Column(db.String(100), default='Anonymous')

# ==================== DATABASE INITIALIZATION ====================
def initialize_database():
    """Initialize database and test connection"""
    try:
        with app.app_context():
            # Create tables if they don't exist
            db.create_all()
            app.logger.info("Database tables verified/created")
            
            # Test the connection
            db.session.execute(text("SELECT 1"))
            app.logger.info("Database connection successful!")
            
            # Create default quote if none exists
            if Quote.query.first() is None:
                default_quote = Quote(
                    text="The only way to do great work is to love what you do.",
                    author="Steve Jobs"
                )
                db.session.add(default_quote)
                db.session.commit()
                app.logger.info("Default quote created")
                
            # Create default admin user if none exists
            admin_email = app.config.get('ADMIN_EMAIL')
            if admin_email and User.query.filter_by(email=admin_email).first() is None:
                admin_user = User(
                    name="Admin",
                    email=admin_email,
                    is_verified=True,
                    is_admin=True
                )
                admin_user.set_password("ChangeThisPassword123!")
                db.session.add(admin_user)
                db.session.commit()
                app.logger.info("Default admin user created")
                
    except Exception as e:
        app.logger.error(f"Database initialization failed: {e}")
        import traceback
        app.logger.error(traceback.format_exc())

# Initialize database when app starts
with app.app_context():
    initialize_database()
# ==================== END DATABASE INITIALIZATION ====================


# ----------------- Forms ----------------- #
class RegistrationForm(FlaskForm):
    name = StringField('Name', validators=[DataRequired()])
    email = StringField('Email', validators=[DataRequired(), Email()])
    password = PasswordField('Password', validators=[DataRequired()])
    confirm_password = PasswordField(
        'Confirm Password',
        validators=[DataRequired(), EqualTo('password')]
    )
    submit = SubmitField('Register')

    def validate_password(self, field):
        password = field.data
        if len(password) < 8:
            raise ValidationError('Password must be at least 8 characters long.')
        if not re.search(r'[A-Z]', password):
            raise ValidationError('Password must contain at least one uppercase letter.')
        if not re.search(r'[a-z]', password):
            raise ValidationError('Password must contain at least one lowercase letter.')
        if not re.search(r'\d', password):
            raise ValidationError('Password must contain at least one number.')
        if not re.search(r'[!@#$%^&*(),.?":{}|<>]', password):
            raise ValidationError('Password must contain at least one special character.')


class LoginForm(FlaskForm):
    email = StringField('Email', validators=[DataRequired(), Email()])
    password = PasswordField('Password', validators=[DataRequired()])
    remember = BooleanField('Remember Me')
    submit = SubmitField('Login')


class VerificationForm(FlaskForm):
    code = StringField('Verification Code', validators=[DataRequired()])
    submit = SubmitField('Verify')


# Placeholder forms for undefined references
class ResetPasswordRequestForm(FlaskForm):
    email = StringField('Email', validators=[DataRequired(), Email()])
    submit = SubmitField('Request Reset')


class ResetPasswordForm(FlaskForm):
    password = PasswordField('New Password', validators=[DataRequired()])
    confirm_password = PasswordField('Confirm Password', validators=[DataRequired(), EqualTo('password')])
    submit = SubmitField('Reset')


class PostForm(FlaskForm):
    title = StringField('Title', validators=[DataRequired()])
    content = TextAreaField('Content', validators=[DataRequired()])
    excerpt = StringField('Excerpt')
    category = SelectField('Category', coerce=int)
    submit = SubmitField('Create Post')


class CategoryForm(FlaskForm):
    name = StringField('Name', validators=[DataRequired()])
    description = TextAreaField('Description')
    submit = SubmitField('Save')


class QuoteForm(FlaskForm):
    text = TextAreaField('Quote', validators=[DataRequired()])
    author = StringField('Author')
    submit = SubmitField('Update')


class FeedbackForm(FlaskForm):
    name = StringField('Name', validators=[DataRequired()])
    email = StringField('Email', validators=[DataRequired(), Email()])
    message = TextAreaField('Message', validators=[DataRequired()])
    submit = SubmitField('Send')


# ----------------- Context Processors ----------------- #
@app.context_processor
def inject_now():
    return {'now': datetime.utcnow()}


@app.context_processor
def inject_categories():
    return {'categories': Category.query.all()}


# ----------------- Login Manager ----------------- #
@login_manager.user_loader
def load_user(user_id):
    return db.session.get(User, int(user_id))


# ----------------- Auth Routes ----------------- #
@app.route('/register', methods=['GET', 'POST'])
def register():
    form = RegistrationForm()

    if form.validate_on_submit():
        # Check if email already exists
        existing_user = User.query.filter_by(email=form.email.data).first()
        if existing_user:
            flash('Email already registered. Please log in.', 'warning')
            return redirect(url_for('login'))

        # Generate verification code
        code = str(random.randint(100000, 999999))

        # Create new user
        user = User(
            name=form.name.data,
            email=form.email.data,
            is_verified=False,
            verification_code=code,
            code_sent_at=datetime.utcnow()
        )
        user.set_password(form.password.data)

        # Save user to database
        db.session.add(user)
        db.session.commit()

        # Send verification email
        msg = Message(
            subject="Verify Your Account",
            sender="My Blog <no-reply@gmail.com>", 
            recipients=[user.email],
            body=f"Your verification code is: {code}"
        )
        mail.send(msg)

        flash('Verification code sent. Please check your email.', 'info')
        return redirect(url_for('verify', email=user.email))

    return render_template('auth/register.html', form=form)

@app.route('/verify', methods=['GET', 'POST'])
def verify():
    email = request.args.get('email')
    user = User.query.filter_by(email=email).first_or_404()
    form = VerificationForm()

    if form.validate_on_submit():
        code_input = form.code.data
        if not user.code_sent_at or datetime.utcnow() > user.code_sent_at + timedelta(minutes=10):
            flash('Verification code expired. Please register again.', 'danger')
            db.session.delete(user)
            db.session.commit()
            return redirect(url_for('register'))

        if code_input == user.verification_code:
            user.is_verified = True
            user.verification_code = None
            user.code_sent_at = None
            db.session.commit()
            flash('Your account is verified! You can log in now.', 'success')
            return redirect(url_for('login'))
        else:
            flash('Invalid verification code. Try again.', 'danger')

    return render_template('auth/verify.html', form=form, email=email)


@app.route('/login', methods=['GET', 'POST'])
def login():
    form = LoginForm()
    if form.validate_on_submit():
        user = User.query.filter_by(email=form.email.data).first()
        if user and user.check_password(form.password.data):
            if not user.is_verified:
                flash('Please verify your email before logging in.', 'warning')
                return redirect(url_for('verify', email=user.email))
            if user.email == app.config.get('ADMIN_EMAIL'):
                user.is_admin = True
                db.session.commit()
            login_user(user)
            flash(f'Welcome back, {user.name}!', 'success')
            return redirect(url_for('index'))
        flash('Invalid email or password.', 'danger')
    return render_template('auth/login.html', form=form)


@app.route('/logout')
@login_required
def logout():
    logout_user()
    return redirect(url_for('index'))


# ----------------- Password Reset Routes ----------------- #
@app.route('/reset_password_request', methods=['GET', 'POST'])
def reset_password_request():
    form = ResetPasswordRequestForm()
    if form.validate_on_submit():
        user = User.query.filter_by(email=form.email.data).first()
        if user:
            token = serializer.dumps(user.email, salt='password-reset')
            link = url_for('reset_password', token=token, _external=True)
            mail.send(Message('Reset Your Password', recipients=[user.email], body=f'Reset link: {link}'))
        flash('If your email is registered, you will receive a reset email.')
        return redirect(url_for('login'))
    return render_template('auth/reset_password_request.html', form=form)


@app.route('/reset_password/<token>', methods=['GET', 'POST'])
def reset_password(token):
    try:
        email = serializer.loads(token, salt='password-reset', max_age=3600)
    except SignatureExpired:
        flash('Password reset link expired.')
        return redirect(url_for('reset_password_request'))
    form = ResetPasswordForm()
    if form.validate_on_submit():
        user = User.query.filter_by(email=email).first_or_404()
        user.set_password(form.password.data)
        db.session.commit()
        flash('Password reset successfully!')
        return redirect(url_for('login'))
    return render_template('auth/reset_password.html', form=form)


# ----------------- Public Routes ----------------- #
@app.route('/')
def index():
    latest_posts = Post.query.filter_by(is_published=True).order_by(Post.created_at.desc()).limit(3).all()
    quote = Quote.query.first()
    if not quote:
        quote = Quote(text="Default quote", author="Anonymous")
        db.session.add(quote)
        db.session.commit()
    return render_template('index.html', latest_posts=latest_posts, quote=quote)


@app.route('/content')
def content():
    page = request.args.get('page', 1, type=int)
    pagination = Post.query.filter_by(is_published=True).order_by(Post.created_at.desc()).paginate(page=page, per_page=10, error_out=False)
    return render_template('content.html', posts=pagination.items, page=page, total_pages=pagination.pages)


@app.route('/category/<slug>')
def category_posts(slug):
    category = Category.query.filter_by(slug=slug).first_or_404()
    posts = Post.query.filter_by(category_id=category.id, is_published=True).order_by(Post.created_at.desc()).all()
    return render_template('category.html', category=category, posts=posts)


@app.route('/post/<int:post_id>', methods=['GET', 'POST'])
def post_detail(post_id):
    post = Post.query.get_or_404(post_id)
    if request.method == 'POST' and current_user.is_authenticated:
        content = bleach.clean(request.form.get('content'))
        comment = Comment(content=content, post_id=post.id, user_id=current_user.id)
        db.session.add(comment)
        db.session.commit()
        flash('Comment added!')
        return redirect(url_for('post_detail', post_id=post.id))
    return render_template('post_detail.html', post=post)


@app.route('/like/<int:post_id>', methods=['POST'])
@login_required
def like_post(post_id):
    post = Post.query.get_or_404(post_id)
    liked_ids = post.liked_by.split(',') if post.liked_by else []
    if str(current_user.id) not in liked_ids:
        post.like_count += 1
        liked_ids.append(str(current_user.id))
        post.liked_by = ','.join(liked_ids)
        db.session.commit()
    return jsonify({'likes': post.like_count})


# ----------------- Admin Routes ----------------- #
def admin_required(func):
    @wraps(func)
    @login_required
    def wrapper(*args, **kwargs):
        if current_user.email != app.config['ADMIN_EMAIL']:
            flash('Access denied.')
            return redirect(url_for('index'))
        return func(*args, **kwargs)
    return wrapper


@app.route('/admin', methods=['GET', 'POST'])
@admin_required
def admin_dashboard():
    quote = Quote.query.first()
    if not quote:
        quote = Quote(text='Autumn carries more gold in its pocket than all the other seasons.', author='Jim Bishop')
        db.session.add(quote)
        db.session.commit()
    
    form = QuoteForm(obj=quote)
    
    if form.validate_on_submit():
        quote.text = form.text.data
        quote.author = form.author.data
        db.session.commit()
        flash('Quote updated successfully!', 'success')
        return redirect(url_for('admin_dashboard'))
    
    posts = Post.query.order_by(Post.created_at.desc()).limit(5).all()
    users = User.query.all()
    
    stats = {
        'posts': Post.query.count(),
        'categories': Category.query.count(),
        'comments': Comment.query.count(),
        'likes': Like.query.count(),
        'week_posts': 0,
        'week_comments': 0,
        'week_likes': 0,
        'new_readers': 0,
        'goal_progress': 0,
        'goal_completed': 0,
        'goal_total': 5
    }
    
    return render_template('admin/dashboard.html', 
                           posts=posts, 
                           users=users, 
                           quote=quote, 
                           form=form, 
                           stats=stats,
                           recent_posts=posts)


@app.route('/admin/create-post', methods=['GET', 'POST'])
@admin_required
def create_post():
    form = PostForm()
    form.category.choices = [(c.id, c.name) for c in Category.query.all()]
    if form.validate_on_submit():
        post = Post(
            title=form.title.data,
            content=form.content.data,
            excerpt=form.excerpt.data,
            category_id=form.category.data,
            author_id=current_user.id,
            is_published=True
        )
        db.session.add(post)
        db.session.commit()
        flash('Post created successfully!')
        return redirect(url_for('admin_dashboard'))
    return render_template('admin/create_post.html', form=form)


@app.route('/admin/categories', methods=['GET', 'POST'])
@admin_required
def admin_categories():
    form = CategoryForm()
    if form.validate_on_submit():
        slug = form.name.data.replace(' ', '-').lower()
        existing = Category.query.filter(
            (Category.name == form.name.data) | 
            (Category.slug == slug)
        ).first()
        if existing:
            flash(f'A collection with name "{form.name.data}" already exists!', 'danger')
        else:
            category = Category(name=form.name.data, description=form.description.data, slug=slug)
            db.session.add(category)
            db.session.commit()
            flash(f'Collection "{category.name}" created successfully!', 'success')
        return redirect(url_for('admin_categories'))
    
    categories = Category.query.order_by(Category.name).all()
    total_articles = Post.query.count()
    return render_template('admin/manage_categories.html', form=form, categories=categories, total_articles=total_articles)


@app.route('/admin/categories/<int:category_id>/edit', methods=['GET', 'POST'])
@admin_required
def edit_category(category_id):
    category = Category.query.get_or_404(category_id)
    form = CategoryForm(obj=category)
    if form.validate_on_submit():
        slug = form.name.data.replace(' ', '-').lower()
        existing = Category.query.filter(
            ((Category.name == form.name.data) | (Category.slug == slug)) &
            (Category.id != category_id)
        ).first()
        if existing:
            flash('Another collection with this name already exists!', 'danger')
        else:
            category.name = form.name.data
            category.slug = slug
            category.description = form.description.data
            db.session.commit()
            flash(f'Collection "{category.name}" updated successfully!', 'success')
            return redirect(url_for('admin_categories'))
    return render_template('admin/edit_category.html', form=form, category=category)


@app.route('/admin/categories/<int:category_id>/delete', methods=['POST'])
@admin_required
def delete_category(category_id):
    category = Category.query.get_or_404(category_id)
    if category.posts:
        flash(f'Cannot delete "{category.name}" because it contains {len(category.posts)} articles!', 'danger')
    else:
        db.session.delete(category)
        db.session.commit()
        flash(f'Collection "{category.name}" deleted successfully!', 'success')
    return redirect(url_for('admin_categories'))


# ----------------- About Page & Feedback ----------------- #
@app.route('/about', methods=['GET', 'POST'])
def about():
    form = FeedbackForm()
    if form.validate_on_submit():
        msg = Message(
            subject=f"New Feedback from {form.name.data}",
            sender=app.config['MAIL_USERNAME'],
            recipients=[app.config['MAIL_USERNAME']],
            body=f"Name: {form.name.data}\nEmail: {form.email.data}\n\nMessage:\n{form.message.data}"
        )
        mail.send(msg)
        flash('Thank you! Your message has been sent.', 'success')
        return redirect(url_for('about'))
    
    posts_count = Post.query.count()
    categories_count = Category.query.count()
    comments_count = Comment.query.count()
    return render_template('about.html', form=form, posts_count=posts_count, categories_count=categories_count, comments_count=comments_count)


# ----------------- Health Check Endpoint (for Render monitoring) ----------------- #
@app.route('/health')
def health_check():
    """Health check endpoint for Render monitoring"""
    try:
        db.session.execute(text("SELECT 1"))
        return jsonify({
            'status': 'healthy',
            'database': 'connected',
            'timestamp': datetime.utcnow().isoformat()
        }), 200
    except Exception as e:
        return jsonify({
            'status': 'unhealthy',
            'database': 'disconnected',
            'error': str(e),
            'timestamp': datetime.utcnow().isoformat()
        }), 500


# ----------------- Run App ----------------- #
if __name__ == "__main__":
    port = int(os.environ.get("PORT", 10000))
    app.run(host="0.0.0.0", port=port)
