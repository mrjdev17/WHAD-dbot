"""
Authentication Routes
Handles user registration, login, logout functionality
"""
import os
from flask import Blueprint, render_template, request, redirect, url_for, flash, session
from flask_login import login_user, logout_user, login_required, current_user
from werkzeug.security import check_password_hash
from datetime import datetime, timezone

from legacy_whad import log_info, log_error, log_warn


def create_auth_routes(db, login_manager):
    """Create authentication routes blueprint"""
    
    # Import models after db is available
    from models.user import init_user_model
    User = init_user_model(db)
    
    auth_bp = Blueprint('auth', __name__)
    
    @login_manager.user_loader
    def load_user(user_id):
        """Load user for Flask-Login"""
        return User.query.get(int(user_id))
    
    @auth_bp.route('/register', methods=['GET', 'POST'])
    def register():
        """User registration"""
        if request.method == 'POST':
            username = request.form.get('username', '').strip()
            password = request.form.get('password', '')
            confirm_password = request.form.get('confirm_password', '')
            
            # Validation
            if not username or not password:
                flash('Username and password are required.', 'error')
                return render_template('auth.html')
            
            if len(username) < 3:
                flash('Username must be at least 3 characters long.', 'error')
                return render_template('auth.html')
            
            if len(password) < 6:
                flash('Password must be at least 6 characters long.', 'error')
                return render_template('auth.html')
            
            if password != confirm_password:
                flash('Passwords do not match.', 'error')
                return render_template('auth.html')
            
            # Check if user exists
            if User.query.filter_by(username=username).first():
                flash('Username already exists. Please choose a different one.', 'error')
                return render_template('auth.html')
            
            # Create new user
            try:
                user = User(username=username)
                user.set_password(password)
                db.session.add(user)
                db.session.commit()
                
                # Auto-login the newly registered user
                login_user(user)
                
                log_info(f"New user registered and logged in: {username}")
                flash('Registration successful! You are now logged in.', 'success')
                return redirect(url_for('dashboard.index'))
                
            except Exception as e:
                db.session.rollback()
                log_error(f"Registration error for {username}: {e}")
                flash('Registration failed. Please try again.', 'error')
                return render_template('auth.html')
        
        return render_template('auth.html')
    
    @auth_bp.route('/login', methods=['GET', 'POST'])
    def login():
        """User login"""
        if request.method == 'POST':
            username = request.form.get('username', '').strip()
            password = request.form.get('password', '')
            remember_me = request.form.get('remember_me') == 'on'
            
            if not username or not password:
                flash('Please enter both username and password.', 'error')
                return render_template('auth.html')
            
            # Find user
            user = User.query.filter_by(username=username).first()
            
            if user and user.check_password(password):
                if not user.is_active:
                    flash('Your account has been deactivated. Please contact an administrator.', 'error')
                    return render_template('auth.html')
                
                # Login successful
                login_user(user, remember=remember_me)
                user.update_last_login()
                
                log_info(f"User logged in: {username}")
                
                # Redirect to next page or dashboard
                next_page = request.args.get('next')
                if next_page and next_page.startswith('/'):
                    return redirect(next_page)
                
                return redirect(url_for('dashboard.index'))
            else:
                log_warn(f"Failed login attempt for username: {username}")
                flash('Invalid username or password.', 'error')
        
        return render_template('auth.html')
    
    @auth_bp.route('/logout')
    @login_required
    def logout():
        """User logout"""
        username = current_user.username
        logout_user()
        log_info(f"User logged out: {username}")
        flash('You have been logged out successfully.', 'info')
        return redirect(url_for('auth.login'))
    
    return auth_bp 