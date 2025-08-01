"""
Capture Rate Tracking Service
Tracks conversion rates and user actions after wallet analysis
"""
import asyncio
import time
from datetime import datetime, timedelta, timezone
from typing import Dict, List, Optional, Any, Tuple
from collections import defaultdict, OrderedDict
import json
import os

from core.config import get_config
from legacy_whad import log_info, log_error, log_warn
from models import db
from sqlalchemy import text, func


class CaptureMetrics:
    """Data model for capture rate metrics"""
    def __init__(self):
        self.timestamp = datetime.now(timezone.utc)
        self.wallet_id = ""
        self.user_id = ""
        self.action_type = ""  # 'analysis_initiated', 'analysis_completed', 'file_downloaded', 'copy_trading_enabled', etc.
        self.success = False
        self.metadata = {}  # Additional context
        self.session_id = ""  # Track actions within same session
        
    def to_dict(self) -> Dict:
        return {
            'timestamp': self.timestamp.isoformat(),
            'wallet_id': self.wallet_id,
            'user_id': self.user_id,
            'action_type': self.action_type,
            'success': self.success,
            'metadata': self.metadata,
            'session_id': self.session_id
        }


class CaptureRateTracker:
    """Tracks and calculates capture rates for various user actions"""
    
    def __init__(self):
        self.config = get_config()
        self._metrics_cache = OrderedDict()  # In-memory cache with LRU
        self._cache_size = 10000  # Max entries
        self._conversion_windows = {
            'immediate': timedelta(minutes=5),
            'short': timedelta(hours=1),
            'medium': timedelta(hours=24),
            'long': timedelta(days=7)
        }
        
    async def track_action(self, user_id: str, wallet_id: str, action_type: str, 
                          success: bool = True, metadata: Optional[Dict] = None,
                          session_id: Optional[str] = None) -> bool:
        """Track a user action for capture rate calculation"""
        try:
            metric = CaptureMetrics()
            metric.user_id = user_id
            metric.wallet_id = wallet_id
            metric.action_type = action_type
            metric.success = success
            metric.metadata = metadata or {}
            metric.session_id = session_id or self._generate_session_id(user_id)
            
            # Store in cache
            cache_key = f"{user_id}:{wallet_id}:{action_type}:{metric.timestamp.timestamp()}"
            self._metrics_cache[cache_key] = metric
            
            # Maintain cache size
            if len(self._metrics_cache) > self._cache_size:
                # Remove oldest entries
                for _ in range(100):  # Remove 100 at a time
                    self._metrics_cache.popitem(last=False)
            
            # Persist to database asynchronously
            asyncio.create_task(self._persist_metric(metric))
            
            log_info(f"✓ Tracked action: {action_type} for wallet {wallet_id[:8]}... by user {user_id}")
            return True
            
        except Exception as e:
            log_error(f"Failed to track action: {e}")
            return False
    
    async def _persist_metric(self, metric: CaptureMetrics):
        """Persist metric to database"""
        try:
            # Create capture_metrics table if not exists
            create_table_sql = """
            CREATE TABLE IF NOT EXISTS capture_metrics (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                timestamp DATETIME NOT NULL,
                user_id TEXT NOT NULL,
                wallet_id TEXT NOT NULL,
                action_type TEXT NOT NULL,
                success BOOLEAN NOT NULL,
                metadata TEXT,
                session_id TEXT,
                created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
                INDEX idx_user_wallet (user_id, wallet_id),
                INDEX idx_timestamp (timestamp),
                INDEX idx_action_type (action_type)
            );
            """
            
            with db.engine.connect() as conn:
                # SQLite doesn't support IF NOT EXISTS with INDEX
                conn.execute(text(create_table_sql.replace('INDEX', '-- INDEX')))
                
                # Insert metric
                insert_sql = """
                INSERT INTO capture_metrics 
                (timestamp, user_id, wallet_id, action_type, success, metadata, session_id)
                VALUES (:timestamp, :user_id, :wallet_id, :action_type, :success, :metadata, :session_id)
                """
                
                conn.execute(text(insert_sql), {
                    'timestamp': metric.timestamp,
                    'user_id': metric.user_id,
                    'wallet_id': metric.wallet_id,
                    'action_type': metric.action_type,
                    'success': metric.success,
                    'metadata': json.dumps(metric.metadata),
                    'session_id': metric.session_id
                })
                conn.commit()
                
        except Exception as e:
            log_warn(f"Failed to persist capture metric: {e}")
    
    def _generate_session_id(self, user_id: str) -> str:
        """Generate a session ID for tracking related actions"""
        import hashlib
        timestamp = int(time.time() * 1000)
        return hashlib.md5(f"{user_id}:{timestamp}".encode()).hexdigest()[:16]
    
    async def calculate_capture_rates(self, time_period: str = '7D', 
                                    action_filter: Optional[str] = None) -> Dict[str, Any]:
        """Calculate capture rates for different conversion funnels"""
        try:
            # Parse time period
            period_hours = {
                '1H': 1, '6H': 6, '1D': 24, '7D': 168, '14D': 336, '30D': 720
            }.get(time_period.upper(), 168)  # Default 7 days
            
            cutoff_time = datetime.now(timezone.utc) - timedelta(hours=period_hours)
            
            # Query metrics from database
            query = """
            SELECT user_id, wallet_id, action_type, success, timestamp, session_id
            FROM capture_metrics
            WHERE timestamp >= :cutoff_time
            """
            
            params = {'cutoff_time': cutoff_time}
            
            if action_filter:
                query += " AND action_type = :action_filter"
                params['action_filter'] = action_filter
            
            query += " ORDER BY timestamp ASC"
            
            with db.engine.connect() as conn:
                result = conn.execute(text(query), params)
                metrics = result.fetchall()
            
            # Calculate conversion funnels
            conversions = self._calculate_conversions(metrics)
            
            # Calculate rates by different dimensions
            capture_rates = {
                'overall': self._calculate_overall_rate(conversions),
                'by_action': self._calculate_rate_by_action(conversions),
                'by_time_window': self._calculate_rate_by_window(conversions),
                'by_wallet_score': await self._calculate_rate_by_score(conversions),
                'funnel_analysis': self._calculate_funnel_rates(conversions),
                'time_period': time_period,
                'total_events': len(metrics),
                'unique_users': len(set(m[0] for m in metrics)),
                'unique_wallets': len(set(m[1] for m in metrics))
            }
            
            return capture_rates
            
        except Exception as e:
            log_error(f"Failed to calculate capture rates: {e}")
            return {
                'error': str(e),
                'overall': {'rate': 0.0, 'conversions': 0, 'attempts': 0}
            }
    
    def _calculate_conversions(self, metrics: List[Tuple]) -> Dict[str, List[Dict]]:
        """Group metrics into conversion paths"""
        user_sessions = defaultdict(lambda: defaultdict(list))
        
        for user_id, wallet_id, action_type, success, timestamp, session_id in metrics:
            user_sessions[user_id][session_id].append({
                'wallet_id': wallet_id,
                'action_type': action_type,
                'success': success,
                'timestamp': timestamp
            })
        
        conversions = {
            'analysis_to_download': [],
            'analysis_to_copy_trade': [],
            'download_to_copy_trade': [],
            'all_conversions': []
        }
        
        # Analyze each user session
        for user_id, sessions in user_sessions.items():
            for session_id, actions in sessions.items():
                # Sort actions by timestamp
                actions.sort(key=lambda x: x['timestamp'])
                
                # Check conversion paths
                has_analysis = any(a['action_type'] == 'analysis_completed' for a in actions)
                has_download = any(a['action_type'] == 'file_downloaded' for a in actions)
                has_copy = any(a['action_type'] == 'copy_trading_enabled' for a in actions)
                
                if has_analysis:
                    conversion_data = {
                        'user_id': user_id,
                        'session_id': session_id,
                        'actions': actions,
                        'converted': False,
                        'conversion_time': None
                    }
                    
                    analysis_time = next(a['timestamp'] for a in actions if a['action_type'] == 'analysis_completed')
                    
                    if has_download:
                        download_time = next(a['timestamp'] for a in actions if a['action_type'] == 'file_downloaded')
                        conversion_data['converted'] = True
                        conversion_data['conversion_time'] = (download_time - analysis_time).total_seconds()
                        conversions['analysis_to_download'].append(conversion_data.copy())
                    
                    if has_copy:
                        copy_time = next(a['timestamp'] for a in actions if a['action_type'] == 'copy_trading_enabled')
                        conversion_data['converted'] = True
                        conversion_data['conversion_time'] = (copy_time - analysis_time).total_seconds()
                        conversions['analysis_to_copy_trade'].append(conversion_data.copy())
                        
                        if has_download:
                            download_time = next(a['timestamp'] for a in actions if a['action_type'] == 'file_downloaded')
                            conversion_data['conversion_time'] = (copy_time - download_time).total_seconds()
                            conversions['download_to_copy_trade'].append(conversion_data.copy())
                    
                    conversions['all_conversions'].append(conversion_data)
        
        return conversions
    
    def _calculate_overall_rate(self, conversions: Dict) -> Dict[str, float]:
        """Calculate overall capture rate"""
        all_conversions = conversions.get('all_conversions', [])
        if not all_conversions:
            return {'rate': 0.0, 'conversions': 0, 'attempts': 0}
        
        converted = sum(1 for c in all_conversions if c['converted'])
        rate = (converted / len(all_conversions)) * 100 if all_conversions else 0
        
        return {
            'rate': round(rate, 2),
            'conversions': converted,
            'attempts': len(all_conversions),
            'avg_conversion_time_seconds': self._avg_conversion_time(all_conversions)
        }
    
    def _calculate_rate_by_action(self, conversions: Dict) -> Dict[str, Dict]:
        """Calculate capture rates by action type"""
        rates = {}
        
        for action_type, conversion_list in conversions.items():
            if action_type == 'all_conversions':
                continue
                
            if conversion_list:
                converted = sum(1 for c in conversion_list if c['converted'])
                rate = (converted / len(conversion_list)) * 100
                
                rates[action_type] = {
                    'rate': round(rate, 2),
                    'conversions': converted,
                    'attempts': len(conversion_list),
                    'avg_conversion_time_seconds': self._avg_conversion_time(conversion_list)
                }
            else:
                rates[action_type] = {
                    'rate': 0.0,
                    'conversions': 0,
                    'attempts': 0,
                    'avg_conversion_time_seconds': 0
                }
        
        return rates
    
    def _calculate_rate_by_window(self, conversions: Dict) -> Dict[str, Dict]:
        """Calculate capture rates by time window"""
        rates = {}
        
        for window_name, window_delta in self._conversion_windows.items():
            window_seconds = window_delta.total_seconds()
            
            all_conversions = conversions.get('all_conversions', [])
            in_window = [c for c in all_conversions 
                        if c['converted'] and c['conversion_time'] <= window_seconds]
            
            if all_conversions:
                rate = (len(in_window) / len(all_conversions)) * 100
                rates[window_name] = {
                    'rate': round(rate, 2),
                    'conversions': len(in_window),
                    'window': str(window_delta)
                }
            else:
                rates[window_name] = {
                    'rate': 0.0,
                    'conversions': 0,
                    'window': str(window_delta)
                }
        
        return rates
    
    async def _calculate_rate_by_score(self, conversions: Dict) -> Dict[str, Dict]:
        """Calculate capture rates by wallet score ranges"""
        # This would need to join with wallet analysis data
        # Placeholder for now
        return {
            'high_score_80_100': {'rate': 0.0, 'conversions': 0, 'attempts': 0},
            'medium_score_60_80': {'rate': 0.0, 'conversions': 0, 'attempts': 0},
            'low_score_0_60': {'rate': 0.0, 'conversions': 0, 'attempts': 0}
        }
    
    def _calculate_funnel_rates(self, conversions: Dict) -> List[Dict]:
        """Calculate conversion funnel rates"""
        all_conv = conversions.get('all_conversions', [])
        analysis_to_download = conversions.get('analysis_to_download', [])
        download_to_copy = conversions.get('download_to_copy_trade', [])
        
        funnel = [
            {
                'stage': 'Analysis Initiated',
                'count': len(all_conv),
                'rate': 100.0
            }
        ]
        
        if all_conv:
            download_conv = sum(1 for c in analysis_to_download if c['converted'])
            download_rate = (download_conv / len(all_conv)) * 100
            
            funnel.append({
                'stage': 'File Downloaded',
                'count': download_conv,
                'rate': round(download_rate, 2)
            })
            
            if download_conv > 0:
                copy_conv = sum(1 for c in download_to_copy if c['converted'])
                copy_rate = (copy_conv / download_conv) * 100
                
                funnel.append({
                    'stage': 'Copy Trading Enabled',
                    'count': copy_conv,
                    'rate': round(copy_rate, 2)
                })
        
        return funnel
    
    def _avg_conversion_time(self, conversions: List[Dict]) -> float:
        """Calculate average conversion time in seconds"""
        times = [c['conversion_time'] for c in conversions if c.get('converted') and c.get('conversion_time')]
        return round(sum(times) / len(times), 2) if times else 0.0
    
    async def get_real_time_stats(self) -> Dict[str, Any]:
        """Get real-time capture rate statistics"""
        try:
            # Last hour stats
            last_hour = await self.calculate_capture_rates('1H')
            
            # Today stats
            today = await self.calculate_capture_rates('1D')
            
            # This week stats
            week = await self.calculate_capture_rates('7D')
            
            return {
                'last_hour': last_hour.get('overall', {}),
                'today': today.get('overall', {}),
                'this_week': week.get('overall', {}),
                'funnel': week.get('funnel_analysis', []),
                'by_action': week.get('by_action', {}),
                'timestamp': datetime.now(timezone.utc).isoformat()
            }
            
        except Exception as e:
            log_error(f"Failed to get real-time stats: {e}")
            return {'error': str(e)}


# Singleton instance
capture_tracker = CaptureRateTracker()