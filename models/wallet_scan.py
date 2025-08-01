"""
Wallet Scan History model for WHAD application
"""
from datetime import datetime, timezone

# Import db from the main app - will be set by app.py
db = None

# Cache to prevent multiple model re-definitions
_WalletScanModel = None

def init_wallet_scan_model(database):
    """Initialize and return the singleton WalletScanHistory model"""
    global db, _WalletScanModel
    if _WalletScanModel is not None:
        return _WalletScanModel

    db = database
    
    class WalletScanHistory(db.Model):
        """Wallet Scan History Model"""
        __tablename__ = 'wallet_scan_history'
        __table_args__ = {'extend_existing': True}
        
        id = db.Column(db.Integer, primary_key=True)
        wallet_address = db.Column(db.String(44), nullable=False, index=True)
        user_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=False)
        username = db.Column(db.String(80), nullable=False)  # Denormalized for easier queries
        time_period = db.Column(db.String(10), nullable=False)
        scan_timestamp = db.Column(db.DateTime, default=lambda: datetime.now(timezone.utc), nullable=False)
        
        # Analysis results (JSON stored as text)
        pnl = db.Column(db.Float, default=0.0)
        roi = db.Column(db.Float, default=0.0)
        total_trades = db.Column(db.Integer, default=0)
        wins = db.Column(db.Integer, default=0)
        losses = db.Column(db.Integer, default=0)
        win_rate = db.Column(db.Float, default=0.0)
        score = db.Column(db.Float, default=0.0)
        
        # Additional detailed metrics
        median_roi = db.Column(db.Float, default=0.0)
        avg_roi = db.Column(db.Float, default=0.0)
        median_hold_time = db.Column(db.Float, default=0.0)  # In hours
        entry_mcap = db.Column(db.Float, default=0.0)
        
        # Additional metadata
        analysis_success = db.Column(db.Boolean, default=True)
        error_message = db.Column(db.Text)
        excel_filename = db.Column(db.String(255))
        
        # Relationships
        user = db.relationship('User', back_populates='scan_history')
        
        def to_dict(self):
            """Convert to dictionary for JSON serialization"""
            return {
                'id': self.id,
                'wallet_address': self.wallet_address,
                'username': self.username,
                'time_period': self.time_period,
                'scan_timestamp': self.scan_timestamp.isoformat(),
                'pnl': self.pnl,
                'roi': self.roi,
                'total_trades': self.total_trades,
                'wins': self.wins,
                'losses': self.losses,
                'win_rate': self.win_rate,
                'score': self.score,
                'median_roi': self.median_roi,
                'avg_roi': self.avg_roi,
                'median_hold_time': self.median_hold_time,
                'entry_mcap': self.entry_mcap,
                'analysis_success': self.analysis_success,
                'error_message': self.error_message,
                'excel_filename': self.excel_filename
            }
    
    _WalletScanModel = WalletScanHistory
    return _WalletScanModel 