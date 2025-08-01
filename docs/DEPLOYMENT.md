# WHAD Website - Railway Deployment Guide

This guide will help you deploy the WHAD (Wallet Holdings and Analysis Dashboard) web application to Railway.

## 🚀 Quick Deploy to Railway

[![Deploy on Railway](https://railway.app/button.svg)](https://railway.app/template/your-template-id)

## 📋 Prerequisites

- GitHub account
- Railway account (sign up at [railway.app](https://railway.app))
- Your repository: https://github.com/jeetrajsinh/WHAD-site

## 🛠️ Deployment Steps

### 1. Connect GitHub Repository to Railway

1. Go to [Railway.app](https://railway.app) and sign in
2. Click **"Deploy from GitHub Repo"**
3. Select **"jeetrajsinh/WHAD-site"**
4. Railway will automatically detect it's a Python Flask application

### 2. Add PostgreSQL Database (Recommended)

1. In your Railway project dashboard, click **"+ New"**
2. Select **"Database"** → **"PostgreSQL"**
3. Railway will automatically provide the `DATABASE_URL` environment variable

### 3. Configure Environment Variables

In your Railway project dashboard, go to **Variables** tab and add:

```bash
# REQUIRED Variables
ADMIN_PASSWORD=your-secure-admin-password-minimum-8-characters
SECRET_KEY=your-super-secret-key-here-make-it-long-and-random-at-least-32-characters

# Production Configuration
FLASK_ENV=production

# Optional Variables
ADMIN_USERNAME=admin
```

**⚠️ CRITICAL:** The `ADMIN_PASSWORD` environment variable is now **REQUIRED** for security. The application will not start without it.

### 4. Generate a Secure Secret Key

Use this Python command to generate a secure secret key:

```python
import secrets
print(secrets.token_hex(32))
```

### 5. Deploy!

Railway will automatically deploy your application. The process takes 2-3 minutes.

## 🔧 Application Configuration

### Admin Account Security

🔒 **SECURE BY DEFAULT:** Admin credentials are now configured via environment variables:
- **Username:** Set via `ADMIN_USERNAME` (defaults to `admin`)
- **Password:** Set via `ADMIN_PASSWORD` (REQUIRED, minimum 8 characters)

The application will automatically create/update the admin account based on your environment variables.

### Database

- **Local Development:** SQLite (`whad_users.db`)
- **Railway Production:** PostgreSQL (automatically configured)

### Health Check

The application includes a health check endpoint at `/health` that Railway uses for monitoring.

## 🌐 Custom Domain (Optional)

1. In Railway dashboard, go to **Settings**
2. Under **Domains**, click **"Add Domain"**
3. Enter your custom domain
4. Follow Railway's DNS configuration instructions

## 📊 Features

- **User Authentication:** Registration and login system
- **Wallet Analysis:** Solana wallet performance analysis
- **Admin Panel:** User management and system statistics
- **Watchlists:** Track multiple wallets
- **Excel Export:** Download analysis reports
- **Real-time Analysis:** Live wallet performance tracking

## 🔍 Environment Variables Reference

| Variable | Description | Required | Default |
|----------|-------------|----------|---------|
| `ADMIN_PASSWORD` | Admin account password | **YES** | None (must be set) |
| `SECRET_KEY` | Flask secret key for sessions | **YES** | Generated randomly |
| `ADMIN_USERNAME` | Admin account username | No | `admin` |
| `DATABASE_URL` | PostgreSQL connection string | No | Auto-provided by Railway |
| `FLASK_ENV` | Flask environment mode | No | `development` |
| `PORT` | Application port | No | Auto-provided by Railway |

## 🚨 Troubleshooting

### Common Issues

1. **Build Fails:**
   - Check that all dependencies in `requirements.txt` are correct
   - Ensure Python version compatibility (3.8+)

2. **Database Connection Issues:**
   - Verify PostgreSQL service is running in Railway
   - Check `DATABASE_URL` environment variable

3. **Application Won't Start:**
   - Check Railway logs for specific error messages
   - Verify `SECRET_KEY` is set properly

### Viewing Logs

1. Go to your Railway project dashboard
2. Click on your service
3. Navigate to **"Logs"** tab to view real-time logs

## 📧 Support

If you encounter issues:
1. Check Railway's [documentation](https://docs.railway.app)
2. Review the application logs in Railway dashboard
3. Create an issue in the GitHub repository

## 🔄 Automatic Deployments

Railway automatically deploys your application whenever you push changes to the `main` branch of your GitHub repository.

---

**Happy Deploying! 🎉** 