"""
User model for WHAD application
"""
from flask_sqlalchemy import SQLAlchemy
from flask_login import UserMixin
from werkzeug.security import generate_password_hash, check_password_hash
from datetime import datetime, timezone
import json

# Import db from the main app - will be set by app.py
db = None

# Cache to prevent multiple re-definitions which cause mapper conflicts
_UserModel = None

def init_user_model(database):
    """Initialize and return the singleton User model"""
    global db, _UserModel
    if _UserModel is not None:
        return _UserModel  # Already initialized

    db = database
    
    class User(UserMixin, db.Model):
        """User model with admin functionality"""
        __tablename__ = 'user'
        __table_args__ = {'extend_existing': True}
        
        id = db.Column(db.Integer, primary_key=True)
        username = db.Column(db.String(80), unique=True, nullable=False)
        password_hash = db.Column(db.String(120), nullable=False)
        created_at = db.Column(db.DateTime, default=lambda: datetime.now(timezone.utc))
        is_admin = db.Column(db.Boolean, default=False, nullable=False)
        # Added team member support to align with main app model
        is_team = db.Column(db.Boolean, default=False, nullable=False)
        # Discord webhook for team features / notifications
        discord_webhook_url = db.Column(db.Text)
        last_login = db.Column(db.DateTime)
        is_active = db.Column(db.Boolean, default=True, nullable=False)
        # DBot integration
        dbot_wallet_id = db.Column(db.String(255), nullable=True, default=None)
        dbot_api_key = db.Column(db.String(500), nullable=True, default=None)
        has_dbot_access = db.Column(db.Boolean, default=False, nullable=False)
        
        # Future features preparation
        proxies = db.Column(db.Text)  # JSON string of proxy list
        watchlist = db.Column(db.Text)  # JSON string of watchlisted wallets
        wallet_groups = db.Column(db.Text)  # JSON string of wallet groups
        
        # Relationship to wallet scan history (declared here to avoid duplicate backrefs)
        scan_history = db.relationship(
            'WalletScanHistory',
            back_populates='user',
            cascade='all, delete-orphan',
            lazy=True,
        )
        
        def set_password(self, password):
            self.password_hash = generate_password_hash(password)
        
        def check_password(self, password):
            return check_password_hash(self.password_hash, password)
        
        def is_administrator(self):
            """Check if user is an admin"""
            return self.is_admin
        
        def make_admin(self):
            """Make user an admin"""
            self.is_admin = True
            if db:
                db.session.commit()
        
        def remove_admin(self):
            """Remove admin privileges"""
            self.is_admin = False
            if db:
                db.session.commit()
        
        def deactivate(self):
            """Deactivate user account"""
            self.is_active = False
            if db:
                db.session.commit()
        
        def activate(self):
            """Activate user account"""
            self.is_active = True
            if db:
                db.session.commit()
        
        def update_last_login(self):
            """Update last login timestamp"""
            self.last_login = datetime.now(timezone.utc)
            if db:
                db.session.commit()
        
        def get_stats(self):
            """Get user statistics"""
            watchlist = self.get_watchlist()
            groups = self.get_groups()
            
            return {
                'username': self.username,
                'created_at': self.created_at.isoformat() if self.created_at else None,
                'last_login': self.last_login.isoformat() if self.last_login else None,
                'is_admin': self.is_admin,
                'is_active': self.is_active,
                'watchlist_count': len(watchlist),
                'groups_count': len(groups),
                'unique_wallets': len(set(w['address'] for w in watchlist))
            }
        
        def get_proxies(self):
            """Get user's proxy list"""
            if not self.proxies:
                return []
            try:
                return json.loads(self.proxies)
            except (json.JSONDecodeError, TypeError):
                return []
        
        def set_proxies(self, proxy_list):
            """Set user's proxy list"""
            self.proxies = json.dumps(proxy_list)
            if db:
                db.session.commit()
        
        def get_groups(self):
            """Get user's wallet groups"""
            if not self.wallet_groups:
                return []
            try:
                return json.loads(self.wallet_groups)
            except (json.JSONDecodeError, TypeError):
                return []
        
        def set_groups(self, groups_list):
            """Set user's wallet groups"""
            self.wallet_groups = json.dumps(groups_list)
            if db:
                db.session.commit()
        
        def get_watchlist(self):
            """Get user's watchlist"""
            if not self.watchlist:
                return []
            try:
                return json.loads(self.watchlist)
            except (json.JSONDecodeError, TypeError):
                return []
        
        def add_to_watchlist(self, wallet_address, name=None, group=''):
            """Add wallet to user's watchlist"""
            watchlist = self.get_watchlist()
            
            # Check if wallet already exists
            for wallet in watchlist:
                if wallet['address'] == wallet_address:
                    return False, "Wallet already in watchlist"
            
            # Add new wallet
            wallet_entry = {
                'address': wallet_address,
                'name': name or wallet_address[:8] + "...",
                'group': group,
                'added_at': datetime.now(timezone.utc).isoformat()
            }
            
            watchlist.append(wallet_entry)
            self.watchlist = json.dumps(watchlist)
            
            if db:
                db.session.commit()
            
            return True, "Wallet added successfully"
        
        def is_team_member(self):
            """Return True if the user is an admin or part of the team"""
            return self.is_admin or self.is_team
        
        def make_team(self):
            """Grant team-member privileges"""
            self.is_team = True
            if db:
                db.session.commit()
        
        def remove_team(self):
            """Revoke team-member privileges and clear webhook"""
            self.is_team = False
            self.discord_webhook_url = None
            if db:
                db.session.commit()
        
        def set_discord_webhook(self, webhook_url):
            """Set Discord webhook (admins and team members only)"""
            if self.is_team_member():
                self.discord_webhook_url = webhook_url
                if db:
                    db.session.commit()
                return True
            return False
        
        def get_discord_webhook(self):
            """Return stored webhook if user has the right role"""
            return self.discord_webhook_url if self.is_team_member() else None
        
        def set_dbot_wallet_id(self, wallet_id):
            """Set DBot wallet ID for user"""
            self.dbot_wallet_id = wallet_id
            if db:
                # Explicitly flush to database
                db.session.flush()
                db.session.commit()
                # Refresh the object to ensure we have the latest data
                db.session.refresh(self)
                # Log for debugging
                print(f"[DEBUG] Set wallet ID for user {self.username}: '{wallet_id}' -> stored: '{self.dbot_wallet_id}'")
            return True
        
        def get_dbot_wallet_id(self):
            """Get user's DBot wallet ID"""
            return self.dbot_wallet_id or ""
        
        def set_dbot_api_key(self, api_key):
            """Set DBot API key for user"""
            self.dbot_api_key = api_key
            if db:
                db.session.commit()
            return True
        
        def get_dbot_api_key(self):
            """Get user's DBot API key"""
            return self.dbot_api_key or ""
        
        def grant_dbot_access(self):
            """Grant DBot access to user"""
            self.has_dbot_access = True
            if db:
                db.session.commit()
            return True
        
        def revoke_dbot_access(self):
            """Revoke DBot access from user"""
            self.has_dbot_access = False
            if db:
                db.session.commit()
            return True
        
        def has_dbot_permission(self):
            """Check if user has DBot access (either through permission or admin status)"""
            return self.has_dbot_access or self.is_admin
    
    _UserModel = User
    return _UserModel 