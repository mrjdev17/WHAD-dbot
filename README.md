# 🚀 WHAD Web Interface

**Professional Solana Wallet Analysis & Performance Dashboard**

A comprehensive web-based platform for analyzing Solana wallet performance, managing watchlists, and tracking trading metrics with real-time performance monitoring.

## ✨ Features

### 🔍 **Wallet Analysis**
- **Real-time Analysis**: Fast wallet performance analysis with 15-second timeouts
- **Multiple Time Periods**: 6H, 1D, 7D, 14D, 30D, and MAX analysis periods
- **Comprehensive Metrics**: PnL, ROI, trades, win/loss ratios, and performance scores
- **Excel Reports**: Detailed analysis reports with TP recommendations

### 📊 **Performance Dashboard**
- **Multi-Wallet Analysis**: Batch analysis of watchlist wallets
- **Group Performance**: Aggregate performance by custom groups
- **Real-time Data**: Live performance metrics without data persistence
- **Visual Analytics**: Professional tables with color-coded metrics

### 👥 **Watchlist Management**
- **Custom Groups**: Organize wallets into custom categories
- **Bulk Operations**: Add, remove, and manage multiple wallets
- **Search & Filter**: Find wallets by name, address, or group
- **Performance Tracking**: Monitor wallet performance over time

### 🔐 **User Management**
- **Secure Authentication**: User registration and login system
- **Personal Data**: Individual user watchlists and groups
- **Admin Panel**: Complete admin controls for user management

## 🚀 Quick Start

### Prerequisites
- Python 3.8+
- pip package manager

### Installation

1. **Clone the repository**
   ```bash
   git clone <repository-url>
   cd WHAD/Website
   ```

2. **Install dependencies**
   ```bash
   pip install -r requirements.txt
   ```

3. **Configure environment variables**
   ```bash
   # Set your admin credentials
   export ADMIN_USERNAME="your_admin_username"
   export ADMIN_PASSWORD="your_secure_password_here"
   ```

4. **Start the server**
   ```bash
   python start_web.py
   ```

5. **Access the application**
   - Open your browser and go to `http://localhost:8080`
   - Register a new account or login
   - Start analyzing wallets!

## 📁 Project Structure

```
Website/
├── app.py                 # Main Flask application
├── start_web.py          # Server startup script
├── legacy_whad.py        # Core analysis engine
├── requirements.txt      # Python dependencies
├── 
├── api/                  # API route handlers
├── models/              # Database models
├── services/            # Business logic services
├── core/                # Core utilities
├── routes/              # Additional routes
├── 
├── templates/           # HTML templates
├── static/              # CSS and JavaScript files
├── docs/                # Documentation
├── legacy/              # Legacy components
├── 
├── instance/            # Database files (auto-created)
├── temp_excel_files/    # Generated reports (auto-cleaned)
└── user_wallets_scanned/ # User data (empty)
```

## 🎯 Usage

### Analyzing Wallets
1. Enter a Solana wallet address
2. Select analysis time period (6H, 1D, 7D, 14D, 30D, MAX)
3. Click "Analyze Wallet"
4. View comprehensive metrics and download Excel report

### Managing Watchlists
1. Navigate to the Watchlist page
2. Add wallets with custom names and groups
3. Use the Performance Dashboard to analyze multiple wallets
4. Organize wallets using custom groups

### Performance Monitoring
1. Select time period for analysis
2. Choose Individual or Group view mode
3. Click "Fetch Performance" for real-time data
4. Monitor PnL, ROI, trades, and win/loss ratios

## 🔒 Security & Configuration

### Environment Variables
The application requires environment variables for secure operation:

| Variable | Required | Default | Description |
|----------|----------|---------|-------------|
| `ADMIN_USERNAME` | No | `admin` | Admin account username |
| `ADMIN_PASSWORD` | **YES** | None | Admin account password (min 8 chars) |
| `FLASK_ENV` | No | `development` | Flask environment mode |
| `SECRET_KEY` | No | Auto-generated | Session encryption key |
| `PORT` | No | `8080` | Server port |

### Security Features
- **🔐 Secure Authentication**: Flask-Login with password hashing
- **🛡️ Environment Variables**: No hardcoded credentials
- **🔑 Admin Controls**: Separate admin panel with user management
- **📊 Data Privacy**: User-specific watchlists and analysis history
- **⚡ Auto-cleanup**: Temporary files automatically deleted

### Production Deployment
```bash
# Set secure environment variables
export ADMIN_USERNAME="your_admin_username"
export ADMIN_PASSWORD="SuperSecurePassword2025!"
export FLASK_ENV="production"
export SECRET_KEY="your-very-long-random-secret-key"
```

## 🛠️ Technical Details

- **Backend**: Flask with SQLAlchemy
- **Database**: SQLite for user data
- **Analysis Engine**: Legacy WHAD with async processing
- **Frontend**: Modern HTML/CSS/JavaScript
- **Authentication**: Flask-Login with secure password hashing

## 📚 Documentation

- [Advanced Features Guide](docs/ADVANCED_WEB_UI.md)
- [Troubleshooting Guide](docs/TROUBLESHOOTING_WEB.md)
- [API Documentation](docs/README.md)
- [Project Structure](docs/PROJECT_STRUCTURE.md)
- [Multi-Wallet Fixes](docs/MULTI_WALLET_FIXES.md)
- [SOL Balance Implementation](docs/SOL_BALANCE_AND_TAGS_IMPLEMENTATION.md)

## 🤝 Contributing

This is a specialized tool for Solana wallet analysis. For feature requests or bug reports, please create an issue.

## 📄 License

See [LICENSE](LICENSE) file for details.

## 🔧 Support

For technical support or questions:
- Check the [Troubleshooting Guide](docs/TROUBLESHOOTING_WEB.md)
- Review the [Advanced Features Guide](docs/ADVANCED_WEB_UI.md)
- Create an issue for bugs or feature requests

---

**Built with ❤️ for the Solana community** 