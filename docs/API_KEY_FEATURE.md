# WHAD API Key Feature Documentation

## Overview
The WHAD API Key feature provides a secure registration control mechanism where users need a valid API key to create an account. This ensures only authorized users can access the platform.

## Features
- 🔐 **Secure Registration**: Users must provide a valid API key during registration
- 🎫 **One Key Per User**: Each API key can only be used once, creating a 1:1 relationship
- 👤 **Admin Management**: Admins can generate, revoke, activate, and delete API keys
- 📊 **Tracking**: Full audit trail of who created keys and who used them
- 🚫 **Revocation**: Admins can revoke keys at any time

## Setup Instructions

### 1. Run the Migration
First, ensure all dependencies are installed:
```bash
pip install -r requirements.txt
```

Then run the migration to create the API keys table:
```bash
cd /path/to/WHAD-dbot
python migrations/add_whad_api_keys.py
```

This will:
- Create the `whad_api_key` table
- Generate 5 initial API keys for the admin to distribute

### 2. Access the Admin Panel
1. Login as admin user
2. Navigate to the Admin Panel
3. Click on "API Keys" in the navigation

### 3. Generate API Keys
From the API Keys management page:
1. Click "Generate New API Key"
2. Add a description (e.g., "For John Doe")
3. Add optional notes
4. Click "Generate Key"
5. **Important**: Copy the key immediately - it won't be shown again!

### 4. Distribute Keys
Send the generated API keys to users via secure channels (e.g., direct message, encrypted email).

### 5. User Registration
Users must:
1. Go to the registration page
2. Enter username and password
3. Enter the API key you provided
4. Submit the registration form

## API Key Format
Keys follow the format: `WHAD-XXXX-XXXX-XXXX-XXXX` where X is alphanumeric.

Example: `WHAD-A1B2-C3D4-E5F6-G7H8`

## Admin Features

### Key Management Actions
- **Generate**: Create new API keys with descriptions
- **Revoke**: Temporarily disable unused keys
- **Activate**: Re-enable revoked keys
- **Delete**: Permanently remove unused keys

### Key Statuses
- **Available**: Active and ready to use
- **Used**: Already claimed by a user
- **Revoked**: Temporarily disabled by admin

### Statistics Dashboard
The API Keys page shows:
- Total keys generated
- Available keys
- Used keys
- Revoked keys

## Security Considerations
- API keys are generated using cryptographically secure random functions
- Keys are stored in the database and linked to users
- Deleted users will NOT free up their API key (by design)
- Keys can only be used once

## Database Schema
```sql
CREATE TABLE whad_api_key (
    id INTEGER PRIMARY KEY,
    key VARCHAR(64) UNIQUE NOT NULL,
    description VARCHAR(255),
    notes TEXT,
    created_at DATETIME NOT NULL,
    created_by_id INTEGER NOT NULL,
    is_active BOOLEAN DEFAULT TRUE,
    is_used BOOLEAN DEFAULT FALSE,
    used_by_id INTEGER,
    used_at DATETIME,
    FOREIGN KEY (created_by_id) REFERENCES user(id),
    FOREIGN KEY (used_by_id) REFERENCES user(id)
);
```

## Troubleshooting

### "API key is required" error
- Ensure the user has entered a valid API key
- Check that the key hasn't been used already
- Verify the key hasn't been revoked

### "Invalid API key" error
- Double-check the key was copied correctly
- Ensure no extra spaces or characters
- Verify the key exists in the admin panel

### Migration Issues
If the migration fails:
1. Check database connectivity
2. Ensure admin user exists
3. Manually create the table using the SQL above
4. Generate keys from the admin panel

## Future Enhancements (Not Implemented)
- Key expiration dates
- Usage limits per key
- Bulk generation (explicitly not requested)
- CSV export (explicitly not requested)
- Email integration for key delivery