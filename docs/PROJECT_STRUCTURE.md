# 📁 WHAD Web Interface - Project Structure

This document outlines the organized structure of the WHAD Web Interface project after cleanup and reorganization.

## 🏗️ Directory Structure

```
WHAD/website/
├── 📄 README.md                 # Main project documentation
├── 📄 LICENSE                   # License file
├── 📄 .gitignore               # Git ignore rules
├── 📄 requirements.txt         # Python dependencies
├── 📄 app.py                   # Main Flask application (47KB)
├── 📄 start_web.py             # Server startup script
├── 📄 legacy_whad.py           # Core analysis engine (185KB)
│
├── 📁 templates/               # HTML templates
│   ├── 📄 index.html           # Main analysis page (138KB)
│   ├── 📄 watchlist.html       # Watchlist management (73KB)
│   └── 📄 auth.html            # Authentication pages (14KB)
│
├── 📁 static/                  # Static assets
│   └── 📄 style.css            # Main stylesheet
│
├── 📁 core/                    # Core modules
│   ├── 📄 config.py            # Configuration management
│   ├── 📄 validation.py        # Input validation
│   ├── 📄 error_handling.py    # Error handling utilities
│   ├── 📄 data_models.py       # Data models
│   └── 📄 constants.py         # Application constants
│
├── 📁 docs/                    # Documentation
│   ├── 📄 README.md            # API documentation
│   ├── 📄 ADVANCED_WEB_UI.md   # Advanced features guide
│   ├── 📄 TROUBLESHOOTING_WEB.md # Troubleshooting guide
│   └── 📄 PROJECT_STRUCTURE.md # This file
│
├── 📁 instance/                # Database and instance files
│   └── 📄 whad_users.db        # SQLite user database
│
├── 📁 temp_excel_files/        # Generated Excel reports
│   └── (temporary .xlsx files)
│
└── 📁 legacy/                  # Legacy components (not used by web app)
    ├── 📄 discord_bot.py       # Discord bot implementation
    ├── 📄 wallet_scanner.py    # Wallet scanning utilities
    ├── 📄 ath_analyzer.py      # ATH analysis module
    ├── 📄 market_data.py       # Market data utilities
    ├── 📄 webhook_config.json  # Webhook configuration
    ├── 📄 requirements.txt     # Legacy requirements
    ├── 📄 README.md            # Original README
    ├── 📄 CHANGELOG.md         # Project changelog
    ├── 📄 CONTRIBUTING.md      # Contributing guidelines
    ├── 📄 TECHNICAL_DOCUMENTATION.md # Technical docs
    ├── 📄 MULTI_WALLET_GUIDE.md # Multi-wallet guide
    └── 📁 tests/               # Unit tests for core utilities
```

## 🎯 Core Web Application Files

### **Main Application**
- `app.py` - Flask application with all routes and functionality
- `start_web.py` - Server startup script with configuration
- `legacy_whad.py` - Analysis engine and core functionality

### **Frontend**
- `templates/` - Jinja2 HTML templates
- `static/` - CSS, JavaScript, and static assets

### **Configuration & Core**
- `core/` - Modular core functionality
- `requirements.txt` - Python package dependencies

## 📚 Documentation Structure

### **User Documentation**
- `README.md` - Main project overview and quick start
- `docs/ADVANCED_WEB_UI.md` - Advanced features and usage
- `docs/TROUBLESHOOTING_WEB.md` - Common issues and solutions

### **Technical Documentation**
- `docs/README.md` - API documentation and technical details
- `docs/PROJECT_STRUCTURE.md` - This structure overview

## 🗂️ Legacy Components

The `legacy/` directory contains components from the original WHAD project that are not directly used by the web interface:

- **Discord Bot** - Complete Discord bot implementation
- **CLI Tools** - Command-line wallet analysis tools
- **Original Documentation** - Project history and legacy guides
- **Tests** - Unit tests for core utilities

## 🔄 Data Flow

```
User Request → Flask App (app.py) → Legacy WHAD Engine → Database/Excel Output
     ↑              ↓                        ↓                    ↓
Templates ← Static Assets ← Core Modules ← Analysis Results
```

## 🛠️ Development Guidelines

### **Adding New Features**
1. Core logic goes in `app.py` or `core/` modules
2. Frontend changes go in `templates/` and `static/`
3. Documentation updates go in `docs/`

### **File Organization**
- Keep web-specific code in the root directory
- Move non-web components to `legacy/`
- Document all major changes in `docs/`

### **Dependencies**
- Web dependencies in `requirements.txt`
- Legacy dependencies in `legacy/requirements.txt`

## 📊 File Size Summary

| Component | Size | Description |
|-----------|------|-------------|
| `legacy_whad.py` | 185KB | Core analysis engine |
| `templates/index.html` | 138KB | Main analysis interface |
| `templates/watchlist.html` | 73KB | Watchlist management |
| `app.py` | 47KB | Flask application |
| `legacy/discord_bot.py` | 75KB | Discord bot (legacy) |

## 🧹 Cleanup Summary

### **Removed Files**
- ❌ `test_imports.py` - Temporary testing file
- ❌ `temp_excel_files/*.xlsx` - Old Excel reports
- ❌ `__pycache__/` - Python cache files

### **Reorganized Files**
- 📁 `docs/` - Consolidated documentation
- 📁 `legacy/` - Non-web components
- 📄 `requirements.txt` - Renamed from `requirements_web.txt`

### **New Files**
- 📄 `README.md` - New main project documentation
- 📄 `docs/PROJECT_STRUCTURE.md` - This structure guide

---

**Last Updated**: January 2025  
**Maintained By**: WHAD Development Team 