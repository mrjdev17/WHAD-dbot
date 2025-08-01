"""
Migration script to add WHAD API keys table
"""
import os
import sys
from datetime import datetime, timezone

# Add parent directory to path so we can import app modules
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from flask import Flask
from flask_sqlalchemy import SQLAlchemy
from sqlalchemy import text, inspect

# Import the main app to get configuration
from app import app, db

def run_migration():
    """Add WHAD API keys table to the database"""
    with app.app_context():
        try:
            # Check if table already exists
            inspector = inspect(db.engine)
            existing_tables = inspector.get_table_names()
            
            if 'whad_api_key' in existing_tables:
                print("✓ Table 'whad_api_key' already exists - skipping creation")
                return
            
            # Create the table
            create_table_sql = """
            CREATE TABLE whad_api_key (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                key VARCHAR(64) UNIQUE NOT NULL,
                description VARCHAR(255),
                notes TEXT,
                created_at DATETIME NOT NULL,
                created_by_id INTEGER NOT NULL,
                is_active BOOLEAN DEFAULT 1 NOT NULL,
                is_used BOOLEAN DEFAULT 0 NOT NULL,
                used_by_id INTEGER,
                used_at DATETIME,
                FOREIGN KEY (created_by_id) REFERENCES user(id),
                FOREIGN KEY (used_by_id) REFERENCES user(id)
            );
            """
            
            # PostgreSQL compatibility - adjust syntax if needed
            if 'postgresql' in str(db.engine.url):
                create_table_sql = """
                CREATE TABLE whad_api_key (
                    id SERIAL PRIMARY KEY,
                    key VARCHAR(64) UNIQUE NOT NULL,
                    description VARCHAR(255),
                    notes TEXT,
                    created_at TIMESTAMP NOT NULL,
                    created_by_id INTEGER NOT NULL,
                    is_active BOOLEAN DEFAULT TRUE NOT NULL,
                    is_used BOOLEAN DEFAULT FALSE NOT NULL,
                    used_by_id INTEGER,
                    used_at TIMESTAMP,
                    FOREIGN KEY (created_by_id) REFERENCES "user"(id),
                    FOREIGN KEY (used_by_id) REFERENCES "user"(id)
                );
                """
            
            # Execute the SQL
            db.session.execute(text(create_table_sql))
            db.session.commit()
            
            print("✅ Successfully created 'whad_api_key' table")
            
            # Create index for faster key lookups
            try:
                db.session.execute(text("CREATE INDEX idx_whad_api_key_key ON whad_api_key(key);"))
                db.session.commit()
                print("✅ Created index on 'key' column")
            except Exception as e:
                print(f"⚠️  Could not create index (might already exist): {e}")
            
            # Generate initial API keys for admin
            from models.user import init_user_model
            from models.whad_api_key import init_whad_api_key_model
            
            User = init_user_model(db)
            WHADApiKey = init_whad_api_key_model(db)
            
            # Find admin user
            admin_user = User.query.filter_by(is_admin=True).first()
            
            if admin_user:
                # Generate 5 initial API keys
                print("\n📝 Generating initial API keys...")
                for i in range(5):
                    new_key = WHADApiKey.generate_key()
                    api_key = WHADApiKey(
                        key=new_key,
                        description=f"Initial key #{i+1}",
                        notes="Auto-generated during migration",
                        created_by_id=admin_user.id
                    )
                    db.session.add(api_key)
                    print(f"  - Generated: {new_key}")
                
                db.session.commit()
                print("\n✅ Created 5 initial API keys for admin to distribute")
            else:
                print("\n⚠️  No admin user found - skipping initial key generation")
                print("   Create an admin user first, then generate keys from the admin panel")
            
        except Exception as e:
            print(f"\n❌ Migration failed: {str(e)}")
            db.session.rollback()
            raise

if __name__ == '__main__':
    print("🚀 Running WHAD API Keys migration...")
    run_migration()
    print("\n✨ Migration completed successfully!")
    print("\n📌 Next steps:")
    print("1. Login as admin")
    print("2. Go to Admin Panel > API Keys")
    print("3. Generate and distribute API keys to users")
    print("4. Users will need a valid API key to register")