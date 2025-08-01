"""
WHAD API Key model for user registration control
"""
from flask_sqlalchemy import SQLAlchemy
from datetime import datetime, timezone
import secrets
import string

# Import db from the main app - will be set by app.py
db = None

# Cache to prevent multiple re-definitions which cause mapper conflicts
_WHADApiKeyModel = None

def init_whad_api_key_model(database):
    """Initialize and return the singleton WHADApiKey model"""
    global db, _WHADApiKeyModel
    if _WHADApiKeyModel is not None:
        return _WHADApiKeyModel  # Already initialized

    db = database
    
    class WHADApiKey(db.Model):
        """API Key model for controlling user registration"""
        __tablename__ = 'whad_api_key'
        __table_args__ = {'extend_existing': True}
        
        id = db.Column(db.Integer, primary_key=True)
        key = db.Column(db.String(64), unique=True, nullable=False, index=True)
        description = db.Column(db.String(255))
        notes = db.Column(db.Text)
        created_at = db.Column(db.DateTime, default=lambda: datetime.now(timezone.utc))
        created_by_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=False)
        is_active = db.Column(db.Boolean, default=True, nullable=False)
        is_used = db.Column(db.Boolean, default=False, nullable=False)
        used_by_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=True)
        used_at = db.Column(db.DateTime, nullable=True)
        
        # Relationships
        created_by = db.relationship('User', foreign_keys=[created_by_id], backref='created_api_keys')
        used_by = db.relationship('User', foreign_keys=[used_by_id], backref='api_key_used')
        
        @staticmethod
        def generate_key():
            """Generate a secure random API key"""
            # Use secrets module for cryptographically strong randomness
            # Format: WHAD-XXXX-XXXX-XXXX-XXXX (where X is alphanumeric)
            chars = string.ascii_uppercase + string.digits
            segments = []
            for _ in range(4):
                segment = ''.join(secrets.choice(chars) for _ in range(4))
                segments.append(segment)
            return f"WHAD-{'-'.join(segments)}"
        
        @classmethod
        def validate_key(cls, key):
            """Validate an API key and return (is_valid, result)"""
            if not key:
                return False, "API key is required"
            
            # Find the key
            api_key = cls.query.filter_by(key=key).first()
            if not api_key:
                return False, "Invalid API key"
            
            # Check if active
            if not api_key.is_active:
                return False, "API key has been revoked"
            
            # Check if already used
            if api_key.is_used:
                return False, "API key has already been used"
            
            return True, api_key
        
        def use_key(self, user):
            """Mark this key as used by a user"""
            if self.is_used:
                return False, "Key has already been used"
            
            if not self.is_active:
                return False, "Key has been revoked"
            
            self.is_used = True
            self.used_by = user
            self.used_at = datetime.now(timezone.utc)
            
            if db:
                db.session.commit()
            
            return True, "Key successfully used"
        
        def revoke(self):
            """Revoke this API key"""
            self.is_active = False
            if db:
                db.session.commit()
        
        def activate(self):
            """Reactivate a revoked API key"""
            self.is_active = True
            if db:
                db.session.commit()
            
            return True, "Key activated"
        
        @classmethod
        def get_user_keys(cls):
            """Get all API keys with user information"""
            keys = cls.query.order_by(cls.created_at.desc()).all()
            result = []
            
            for key in keys:
                key_data = {
                    'id': key.id,
                    'key': key.key,
                    'description': key.description,
                    'notes': key.notes,
                    'created_at': key.created_at.isoformat() if key.created_at else None,
                    'created_by': key.created_by.username if key.created_by else 'Unknown',
                    'is_active': key.is_active,
                    'is_used': key.is_used,
                    'used_by': key.used_by.username if key.used_by else None,
                    'used_by_id': key.used_by_id,
                    'used_at': key.used_at.isoformat() if key.used_at else None
                }
                result.append(key_data)
            
            return result
        
        @classmethod
        def count_by_status(cls):
            """Get counts of keys by status"""
            total = cls.query.count()
            active = cls.query.filter_by(is_active=True, is_used=False).count()
            used = cls.query.filter_by(is_used=True).count()
            revoked = cls.query.filter_by(is_active=False).count()
            
            return {
                'total': total,
                'active': active,
                'used': used,
                'revoked': revoked
            }
        
        def to_dict(self):
            """Convert to dictionary representation"""
            return {
                'id': self.id,
                'key': self.key,
                'description': self.description,
                'notes': self.notes,
                'created_at': self.created_at.isoformat() if self.created_at else None,
                'created_by': self.created_by.username if self.created_by else None,
                'is_active': self.is_active,
                'is_used': self.is_used,
                'used_by': self.used_by.username if self.used_by else None,
                'used_at': self.used_at.isoformat() if self.used_at else None
            }
        
        def __repr__(self):
            return f"<WHADApiKey {self.key[:8]}... active={self.is_active} used={self.is_used}>"
    
    _WHADApiKeyModel = WHADApiKey
    return _WHADApiKeyModel