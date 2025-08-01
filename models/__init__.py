# Models are initialized by their respective init functions
# Import the init functions instead
from .wallet_scan import init_wallet_scan_model
from .user import init_user_model

__all__ = ['init_user_model', 'init_wallet_scan_model'] 