"""
Data models and enums for WHAD
Contains all data structures used throughout the application
"""

from dataclasses import dataclass, field
from enum import Enum
from typing import Dict, List, Tuple, Any, Optional
import json


class WalletClassification(Enum):
    """Classification of wallet types based on trading behavior"""
    DEGEN_ALPHA_FARMER = "Alpha Farmer"
    EARLY_SIGNAL_HUNTER = "Signal Hunter"
    CONSISTENT_PERFORMER = "Consistent Performer"
    MOMENTUM_CHASER = "Momentum Chaser"
    NOISE_TRADER = "Noise Trader"
    PROBABLE_BOT = "Probable Bot"
    INSIDER_SUSPICIOUS = "Insider Suspicious"
    PORTFOLIO_HOLDER = "Portfolio Holder"
    INACTIVE = "Inactive"


@dataclass
class WalletScore:
    """Comprehensive wallet scoring result"""
    total_score: float
    alpha_score: float
    authenticity_score: float
    consistency_score: float
    timing_score: float
    risk_score: float
    confidence_interval: Tuple[float, float]
    classification: str
    explanation: Dict[str, str]
    warnings: List[str]
    signal_strength: float
    
    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary for serialization"""
        return {
            'total_score': self.total_score,
            'alpha_score': self.alpha_score,
            'authenticity_score': self.authenticity_score,
            'consistency_score': self.consistency_score,
            'timing_score': self.timing_score,
            'risk_score': self.risk_score,
            'confidence_interval': self.confidence_interval,
            'classification': self.classification,
            'explanation': self.explanation,
            'warnings': self.warnings,
            'signal_strength': self.signal_strength
        }
    
    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> 'WalletScore':
        """Create from dictionary"""
        # Filter data to only include valid fields for WalletScore
        valid_fields = cls.__annotations__.keys()
        filtered_data = {k: v for k, v in data.items() if k in valid_fields}
        return cls(**filtered_data)


@dataclass
class WalletMetrics:
    """Core wallet trading metrics"""
    total_tokens_traded: int = 0
    winning_trades: int = 0
    losing_trades: int = 0
    winrate: float = 0.0
    total_investment: float = 0.0
    total_return: float = 0.0
    overall_roi: float = 0.0
    avg_trade_roi: float = 0.0
    median_trade_roi: float = 0.0
    roi_p10: float = 0.0
    roi_p25: float = 0.0
    roi_p50: float = 0.0
    roi_p75: float = 0.0
    roi_p90: float = 0.0
    roi_p95: float = 0.0
    profit_p10_usd: float = 0.0
    profit_p25_usd: float = 0.0
    profit_p50_usd: float = 0.0
    profit_p75_usd: float = 0.0
    profit_p90_usd: float = 0.0
    profit_p95_usd: float = 0.0
    avg_hold_time_mins: float = 0.0
    median_hold_time_mins: float = 0.0
    avg_liquidity: float = 0.0
    total_buys: int = 0
    total_sells: int = 0
    sells_buys_ratio: float = 0.0
    median_market_cap: float = 0.0
    max_winning_streak: int = 0
    max_losing_streak: int = 0
    last_trade: str = "N/A"
    copyability_score: float = 0.0
    profile_label: str = "Unknown"
    risk_label: str = "Unknown"
    activity_label: str = "Unknown"
    warnings: str = "None"
    total_realized_pnl_usd: float = 0.0
    total_unrealized_pnl_usd: float = 0.0
    net_pnl_sum_components_usd: float = 0.0
    num_open_positions: int = 0
    
    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary for serialization"""
        return {k: v for k, v in self.__dict__.items()}
    
    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> 'WalletMetrics':
        """Create from dictionary"""
        return cls(**{k: v for k, v in data.items() if k in cls.__annotations__})


@dataclass
class TradeData:
    """Individual trade data structure"""
    status: str = ""
    symbol: str = ""
    name: str = ""
    contract_address: str = ""
    num_buys_30d: int = 0
    num_sells_30d: int = 0
    history_bought_cost_total: float = 0.0
    current_value_plus_sold_income: float = 0.0
    position_pnl_roi_percent: float = 0.0
    position_pnl_usd: float = 0.0
    avg_buy_price: float = 0.0
    current_or_avg_sell_price: float = 0.0
    tokens_bought_total: float = 0.0
    tokens_sold_total: float = 0.0
    first_buy_time: str = ""
    last_activity_or_sell_time: str = ""
    hold_time_minutes_current_or_final: float = 0.0
    hold_time_readable: str = ""
    entry_market_cap: float = 0.0
    exit_or_current_market_cap: float = 0.0
    first_entry_market_cap: str = "N/A"
    last_exit_market_cap: str = "N/A"
    roundtrip_ath_market_cap: float = 0.0
    roundtrip_missed_profit_percent: float = 0.0
    actual_missed_profit_percent: float = 0.0
    
    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary for serialization"""
        return {k: v for k, v in self.__dict__.items()}
    
    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> 'TradeData':
        """Create from dictionary"""
        return cls(**{k: v for k, v in data.items() if k in cls.__annotations__})


@dataclass
class OpenPosition:
    """Open position data structure"""
    symbol: str = ""
    name: str = ""
    contract_address: str = ""
    amount_held: float = 0.0
    cost_basis_usd: float = 0.0
    avg_buy_price_open: float = 0.0
    current_value_usd: float = 0.0
    unrealized_pnl_usd_open: float = 0.0
    unrealized_roi_percent_open: float = 0.0
    last_active_at: str = ""
    
    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary for serialization"""
        return {k: v for k, v in self.__dict__.items()}
    
    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> 'OpenPosition':
        """Create from dictionary"""
        return cls(**{k: v for k, v in data.items() if k in cls.__annotations__})


@dataclass
class WebhookConfig:
    """Webhook configuration structure"""
    name: str
    webhook_url: str
    filters: Dict[str, Dict[str, Any]]
    enabled: bool = True
    
    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary for serialization"""
        return {
            'name': self.name,
            'webhook_url': self.webhook_url,
            'filters': self.filters,
            'enabled': self.enabled
        }
    
    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> 'WebhookConfig':
        """Create from dictionary"""
        return cls(
            name=data['name'],
            webhook_url=data['webhook_url'],
            filters=data['filters'],
            enabled=data.get('enabled', True)
        )


@dataclass
class FilterRule:
    """Individual filter rule structure"""
    enabled: bool = False
    min_val: Optional[float] = None
    max_val: Optional[float] = None
    values: Optional[List[str]] = None
    
    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary for serialization"""
        result = {'enabled': self.enabled}
        if self.min_val is not None:
            result['min'] = self.min_val
        if self.max_val is not None:
            result['max'] = self.max_val
        if self.values is not None:
            result['values'] = self.values
        return result
    
    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> 'FilterRule':
        """Create from dictionary"""
        return cls(
            enabled=data.get('enabled', False),
            min_val=data.get('min'),
            max_val=data.get('max'),
            values=data.get('values')
        )


@dataclass
class AnalysisResult:
    """Complete wallet analysis result"""
    wallet_address: str
    time_period: str
    analysis_date: str
    metrics: WalletMetrics
    score: WalletScore
    trades: List[TradeData] = field(default_factory=list)
    open_positions: List[OpenPosition] = field(default_factory=list)
    chart_data: Optional[bytes] = None
    excel_file_path: Optional[str] = None
    
    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary for serialization"""
        return {
            'wallet_address': self.wallet_address,
            'time_period': self.time_period,
            'analysis_date': self.analysis_date,
            'metrics': self.metrics.to_dict(),
            'score': self.score.to_dict(),
            'trades': [trade.to_dict() for trade in self.trades],
            'open_positions': [pos.to_dict() for pos in self.open_positions],
            'excel_file_path': self.excel_file_path
        }
    
    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> 'AnalysisResult':
        """Create from dictionary"""
        return cls(
            wallet_address=data['wallet_address'],
            time_period=data['time_period'],
            analysis_date=data['analysis_date'],
            metrics=WalletMetrics.from_dict(data['metrics']),
            score=WalletScore.from_dict(data['score']),
            trades=[TradeData.from_dict(trade) for trade in data.get('trades', [])],
            open_positions=[OpenPosition.from_dict(pos) for pos in data.get('open_positions', [])],
            excel_file_path=data.get('excel_file_path')
        )


# Constants for scoring and weighting
RECENCY_WEIGHTS = {"7d": 1.5, "14d": 1.2, "30d": 1.0, "max": 0.8}
DEFAULT_RECENCY_WEIGHT = 1.0
MARKET_CYCLE_WEIGHTS = {
    "pre_hype": 1.3,
    "hype": 1.0,
    "post_hype": 1.2,
    "accumulation": 1.1
}

# Column mappings for Excel export
COLUMN_MAPPING_EXCEL = {
    'wallet_address': 'Wallet Address',
    'time_period': 'Time Period',
    'analysis_date': 'Analysis Date',
    'total_tokens_traded': 'Positions',
    'winning_trades': 'Wins',
    'losing_trades': 'Losses',
    'winrate': 'Winrate (%)',
    'total_investment': 'Investment ($)',
    'total_return': 'Return ($)',
    'overall_roi': 'ROI (%)',
    'avg_trade_roi': 'Avg ROI (%)',
    'median_trade_roi': 'Median ROI (%)',
    'roi_p10': 'ROI P10 (%)',
    'roi_p25': 'ROI P25 (%)',
    'roi_p50': 'ROI P50 (%)',
    'roi_p75': 'ROI P75 (%)',
    'roi_p90': 'ROI P90 (%)',
    'roi_p95': 'ROI P95 (%)',
    'profit_p10_usd': 'P/L P10 ($)',
    'profit_p25_usd': 'P/L P25 ($)',
    'profit_p50_usd': 'P/L P50 ($)',
    'profit_p75_usd': 'P/L P75 ($)',
    'profit_p90_usd': 'P/L P90 ($)',
    'profit_p95_usd': 'P/L P95 ($)',
    'avg_hold_time_mins': 'Avg Hold (min)',
    'median_hold_time_mins': 'Median Hold (min)',
    'avg_liquidity': 'Avg Liquidity ($)',
    'total_buys': 'Buy TXs',
    'total_sells': 'Sell TXs',
    'sells_buys_ratio': 'Sell/Buy Ratio',
    'median_market_cap': 'Entry MCAP ($)',
    'max_winning_streak': 'Win Streak',
    'max_losing_streak': 'Loss Streak',
    'last_trade': 'Last Activity',
    'copyability_score': 'Copy Score',
    'profile_label': 'Type',
    'risk_label': 'Risk',
    'activity_label': 'Activity',
    'warnings': 'Warnings',
    'total_realized_pnl_usd': 'Realized P/L ($)',
    'total_unrealized_pnl_usd': 'Unrealized P/L ($)',
    'net_pnl_sum_components_usd': 'Net P/L ($)',
    'num_open_positions': 'Open Positions'
}

TRADES_COLUMNS_EXCEL = [
    'status', 'symbol', 'name', 'contract_address',
    'num_buys_30d', 'num_sells_30d',
    'history_bought_cost_total', 'current_value_plus_sold_income',
    'position_pnl_roi_percent', 'position_pnl_usd',
    'avg_buy_price', 'current_or_avg_sell_price',
    'tokens_bought_total', 'tokens_sold_total',
    'first_buy_time', 'last_activity_or_sell_time',
    'hold_time_minutes_current_or_final', 'hold_time_readable',
    'entry_market_cap', 'exit_or_current_market_cap',
    'roundtrip_ath_market_cap', 'roundtrip_missed_profit_percent'
]

TRADES_DISPLAY_NAMES_EXCEL = {
    'status': 'Status',
    'symbol': 'Token',
    'name': 'Name',
    'contract_address': 'Contract',
    'num_buys_30d': 'Buys',
    'num_sells_30d': 'Sells',
    'history_bought_cost_total': 'Buy Cost ($)',
    'current_value_plus_sold_income': 'Total Value ($)',
    'position_pnl_roi_percent': 'ROI (%)',
    'position_pnl_usd': 'P/L ($)',
    'avg_buy_price': 'Buy Price',
    'current_or_avg_sell_price': 'Sell/Current Price',
    'tokens_bought_total': 'Bought',
    'tokens_sold_total': 'Sold',
    'first_buy_time': 'First Buy',
    'last_activity_or_sell_time': 'Last Activity',
    'hold_time_minutes_current_or_final': 'Hold (min)',
    'hold_time_readable': 'Hold Time',
    'entry_market_cap': 'Entry MCAP',
    'exit_or_current_market_cap': 'Exit MCAP',
    'roundtrip_ath_market_cap': 'ATH MCAP',
    'roundtrip_missed_profit_percent': 'Missed Profit (%)'
}

OPEN_POSITIONS_COLUMNS_EXCEL = [
    'symbol', 'name', 'contract_address', 'amount_held', 'cost_basis_usd', 'avg_buy_price_open',
    'current_value_usd', 'unrealized_pnl_usd_open', 'unrealized_roi_percent_open',
    'last_active_at'
]

OPEN_POSITIONS_DISPLAY_NAMES_EXCEL = {
    'symbol': 'Token',
    'name': 'Name',
    'contract_address': 'Contract',
    'amount_held': 'Amount',
    'cost_basis_usd': 'Cost ($)',
    'avg_buy_price_open': 'Buy Price',
    'current_value_usd': 'Value ($)',
    'unrealized_pnl_usd_open': 'P/L ($)',
    'unrealized_roi_percent_open': 'ROI (%)',
    'last_active_at': 'Last Active'
} 