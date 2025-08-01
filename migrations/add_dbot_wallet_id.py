#!/usr/bin/env python3
"""
Migration to add dbot_wallet_id column to users table
Run this script to update your database schema
"""

import sys
import os
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from app import app, db
from sqlalchemy import text

def add_dbot_wallet_id_column():
    """Add dbot_wallet_id column to user table"""
    with app.app_context():
        try:
            # Check if column already exists
            result = db.session.execute(text(
                "SELECT column_name FROM information_schema.columns "
                "WHERE table_name = 'user' AND column_name = 'dbot_wallet_id'"
            ))
            
            if result.rowcount > 0:
                print("Column dbot_wallet_id already exists in user table")
                return True
            
            # Add the column
            db.session.execute(text(
                "ALTER TABLE user ADD COLUMN dbot_wallet_id VARCHAR(255)"
            ))
            db.session.commit()
            
            print("Successfully added dbot_wallet_id column to user table")
            return True
            
        except Exception as e:
            print(f"Error adding dbot_wallet_id column: {e}")
            db.session.rollback()
            return False

if __name__ == "__main__":
    if add_dbot_wallet_id_column():
        print("Migration completed successfully")
    else:
        print("Migration failed")
        sys.exit(1)