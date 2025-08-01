# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Project Overview

WHAD (Wallet Holdings Analysis Dashboard) is a professional Solana wallet analysis and performance tracking platform. It provides comprehensive wallet metrics, trading insights, and portfolio management tools through a modern web interface.

### Key Features
- **Wallet Analysis**: Real-time Solana wallet performance analysis with multiple time periods (6H, 1D, 7D, 14D, 30D, MAX)
- **Performance Dashboard**: Multi-wallet batch analysis with visual analytics
- **Watchlist Management**: Organize and track multiple wallets with custom groups
- **User Authentication**: Secure login system with admin controls
- **DBot Integration**: Copy trading functionality with preset management
- **Excel Reports**: Detailed analysis reports with charts and TP recommendations

## Essential Development Commands

### Starting the Application
```bash
# Recommended way - includes dependency check
python start_web.py

# Direct Flask app start
python app.py

# The app runs on http://localhost:8080 by default
```

### Dependencies and Setup
```bash
# Install all dependencies
pip install -r requirements.txt

# Key dependencies: Flask, SQLAlchemy, curl-cffi, pandas, openpyxl, matplotlib
```

### Testing
```bash
# No unified test runner found - run individual test files as needed
# Example test files pattern: test_*.py
# If using pytest (install separately):
pip install pytest
pytest                      # Run all tests
pytest test_enhanced_tp.py  # Run specific test
pytest -v                   # Verbose output
```

### Database Operations
```bash
# Run migrations (execute individually as needed)
python migrations/add_dbot_wallet_id.py

# Database files are in instance/ directory
# - whad.db: Main application data
# - whad_users.db: User authentication data
```

### Linting and Type Checking
```bash
# No linting/type checking tools configured in requirements.txt
# If needed, install separately:
pip install flake8 black mypy
flake8 .              # Run linter
black .               # Format code
mypy .               # Type check
```

## Architecture & Code Structure

### High-Level Request Flow
The application follows a multi-layered architecture:
```
1. User Request → Flask Routes (app.py) → Authentication Check
2. Route Handler → Service Layer (services/) → Core Analysis Engine (legacy_whad.py)
3. Analysis Engine → GMGN API Service → Data Processing
4. Results → Cache Layer → Response Formatting → User Interface
```

### Core Application Files
- **`app.py`** (47KB): Main Flask application with all routes, authentication, and API registration
- **`legacy_whad.py`** (185KB): Core wallet analysis engine with metrics calculation and Excel generation
- **`start_web.py`**: Server startup script with dependency checking

### Directory Structure
```
/api/               # API blueprints for modular endpoints
  - admin.py        # Admin panel endpoints
  - auth.py         # Authentication endpoints
  - dashboard.py    # Dashboard API
  - dbot.py         # DBot integration API
  - market.py       # Market data endpoints
  - multi_wallet_v2.py  # Multi-wallet analysis
  - wallet.py       # Wallet analysis endpoints
  - watchlist.py    # Watchlist management

/core/              # Core utilities and configuration
  - config.py       # Central configuration management
  - validation.py   # Input validation utilities
  - error_handling.py  # Custom exceptions and retry logic
  - data_models.py  # Data structures and models
  - constants.py    # Application constants

/services/          # Business logic services
  - gmgn_api_service.py  # GMGN API with Cloudflare bypass
  - dbot_service.py      # DBot integration service
  - wallet_analyzer.py   # Wallet analysis logic
  - multi_wallet_analyzer.py  # Batch wallet processing
  - cache_manager.py     # Caching functionality
  - enhanced_tp_service.py    # Enhanced TP calculations
  - discord_webhook_service.py # Webhook notifications

/templates/         # Jinja2 HTML templates
  - index.html      # Main analysis page (138KB)
  - watchlist.html  # Watchlist management (73KB)
  - /admin/         # Admin panel templates
  - /pages/         # Dashboard and multi-wallet pages

/static/            # Frontend assets
  - /css/           # Stylesheets with modern dark theme
  - /js/            # JavaScript files for interactivity
```

## Key Development Patterns

### Authentication & Security
- Uses Flask-Login for session management
- Admin credentials from environment variables (`ADMIN_USERNAME`, `ADMIN_PASSWORD`)
- Password hashing with werkzeug.security
- Admin decorator: `@admin_required` for protected routes
- Login required decorator: `@login_required` for user routes

### Error Handling
```python
# Custom exception hierarchy in core/error_handling.py
- WHADException (base)
  - NetworkError
  - APIError
  - RateLimitError
  - ValidationError

# Retry logic with exponential backoff
@retry_with_backoff(max_retries=3)
async def api_call():
    # Implementation
```

### Configuration Management
- Central config in `core/config.py`
- Environment variables take precedence
- Supports both local SQLite and cloud PostgreSQL
- Excel styling constants and API endpoints defined

### API Response Pattern
```python
# Standard JSON response format
{
    "success": true/false,
    "data": {...},
    "error": "error message if failed"
}
```

## Important Integration Points

### GMGN API Integration
- Enhanced Cloudflare bypass with 6 browser profiles
- Adaptive rate limiting with exponential backoff
- Session management with automatic reset on failures
- Located in `services/gmgn_api_service.py`
- Configurable via `GMGN_ENHANCED_BYPASS` environment variable

### DBot Integration
- Copy trading with preset management
- API endpoints in `api/dbot.py`
- Presets stored in database
- UI in `templates/admin/dbot_settings_new.html`

### Excel Export
- Comprehensive reports with multiple sheets
- Charts using matplotlib
- Styling with openpyxl
- Files stored temporarily in `temp_excel_files/`

### Webhook System
- Discord webhook support for notifications
- Configuration in `webhook_config.json`
- Service in `services/discord_webhook_service.py`

### Take Profit (TP) System Architecture
The TP system consists of interconnected services:
- **`enhanced_tp_service.py`**: Advanced TP calculations with adaptive algorithms
- **`services/tp_calculation_service.py`**: Core TP computation logic (if exists)
- **`services/tp_recommendation_service.py`**: ML-based recommendations (if exists)
- Integrates with wallet analysis to provide real-time TP suggestions
- Used in Excel reports and API responses

## Environment Configuration

### Required for Production
```bash
ADMIN_PASSWORD=your-secure-password  # Required, min 8 chars
SECRET_KEY=your-secret-key-32-chars  # Required for sessions
```

### Optional Configuration
```bash
DATABASE_URL=postgresql://...  # For cloud deployment
FLASK_ENV=production          # Production mode
ADMIN_USERNAME=admin          # Admin username (default: admin)
PORT=8080                     # Server port

# GMGN API Configuration
WHAD_API_TIMEOUT=30
WHAD_MAX_RETRIES=3
WHAD_VERBOSE=true

# Proxy support (if needed)
PROXY_1=http://proxy1:8080
PROXY_2=http://proxy2:8080

# GMGN Enhanced Bypass
GMGN_ENHANCED_BYPASS=true  # Enable enhanced Cloudflare bypass
```

## Common Development Tasks

### Adding New Analysis Metrics
1. Update calculations in `legacy_whad.py` → `calculate_metrics()`
2. Add to Excel report in `generate_excel_analysis_file()`
3. Update frontend display in `templates/index.html`

### Creating New API Endpoints
1. Add route to appropriate file in `api/` directory
2. Register blueprint in `api/__init__.py`
3. Follow existing patterns for error handling and responses

### Frontend Modifications
1. HTML templates use Jinja2 syntax
2. CSS uses modern features (Grid, Flexbox, CSS Variables)
3. JavaScript in `static/js/` for interactivity
4. Dark theme with blue gradient accents

### Database Schema Changes
1. Update models in `models/` directory
2. Create migration script in `migrations/`
3. Run migration before deploying

### Adding New Services
1. Create service file in `services/` directory
2. Follow existing patterns for error handling
3. Import and use in routes or other services

## Deployment Notes

### Railway Deployment
- Supports PostgreSQL via `DATABASE_URL`
- Automatic deployments from GitHub
- See `docs/DEPLOYMENT.md` for detailed guide
- Configured via `railway.json` and `nixpacks.toml`

### Local Development
- Uses SQLite databases in `instance/` directory
- Excel files in `temp_excel_files/` (auto-cleanup may be needed)
- Debug mode available in `app.py`
- Default port: 8080

## Code Quality Guidelines

### Python Code Style
- Follow PEP 8 conventions
- Use type hints where beneficial
- Keep functions focused and modular
- Handle exceptions appropriately

### JavaScript Code Style
- Use modern ES6+ features
- Keep DOM manipulation minimal
- Use event delegation for dynamic content
- Avoid global variables

### CSS Guidelines
- Use CSS variables for theming
- Follow BEM-like naming for components
- Keep specificity low
- Mobile-responsive design

## Important Files for Reference

- **Main README**: `/README.md` - Project overview and setup
- **API Docs**: `/docs/README.md` - Technical API documentation  
- **Advanced Features**: `/docs/ADVANCED_WEB_UI.md` - UI/UX details
- **DBot Integration**: `/docs/DBOT_INTEGRATION_COMPLETE.md`
- **GMGN Integration**: `/docs/GMGN_INTEGRATION_COMPLETE.md`
- **Deployment Guide**: `/docs/DEPLOYMENT.md` - Railway deployment instructions