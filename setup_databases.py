#!/usr/bin/env python3
"""
Database Setup Script for Multi-Agent AI Recovery System

This script creates the required PostgreSQL databases if they don't exist.
Run this before starting the application for the first time.

Usage:
    python setup_databases.py
"""

import psycopg2
from psycopg2.extensions import ISOLATION_LEVEL_AUTOCOMMIT
from system_config import db_config
import logging

logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')
logger = logging.getLogger(__name__)


def create_databases():
    """Create PostgreSQL databases for staging, transform, and production schemas."""
    
    databases = [
        db_config.staging_db,
        db_config.transform_db,
        db_config.production_db
    ]
    
    try:
        # Connect to default 'postgres' database to create new databases
        logger.info(f"Connecting to PostgreSQL at {db_config.host}:{db_config.port}")
        conn = psycopg2.connect(
            host=db_config.host,
            port=db_config.port,
            user=db_config.username,
            password=db_config.password,
            database='postgres'  # Connect to default postgres database
        )
        conn.set_isolation_level(ISOLATION_LEVEL_AUTOCOMMIT)
        cursor = conn.cursor()
        
        for db_name in databases:
            try:
                # Check if database exists
                cursor.execute(
                    "SELECT 1 FROM pg_database WHERE datname = %s",
                    (db_name,)
                )
                exists = cursor.fetchone()
                
                if exists:
                    logger.info(f"✓ Database '{db_name}' already exists")
                else:
                    # Create database
                    cursor.execute(f'CREATE DATABASE {db_name}')
                    logger.info(f"✓ Created database '{db_name}'")
                    
            except Exception as e:
                logger.error(f"✗ Failed to create database '{db_name}': {e}")
        
        cursor.close()
        conn.close()
        
        logger.info("\n" + "="*60)
        logger.info("Database setup completed successfully!")
        logger.info("="*60)
        logger.info("\nYou can now start the application:")
        logger.info("  python web_ui.py")
        logger.info("\nThe application will automatically create all tables on startup.")
        
        return True
        
    except psycopg2.OperationalError as e:
        logger.error("\n" + "="*60)
        logger.error("CONNECTION FAILED!")
        logger.error("="*60)
        logger.error(f"\nError: {e}")
        logger.error("\nPlease check:")
        logger.error("  1. PostgreSQL is running")
        logger.error("  2. Database credentials in .env file are correct:")
        logger.error(f"     DB_HOST={db_config.host}")
        logger.error(f"     DB_PORT={db_config.port}")
        logger.error(f"     DB_USER={db_config.username}")
        logger.error("     DB_PASSWORD=<your password>")
        logger.error("\nTo start PostgreSQL (if using Homebrew on macOS):")
        logger.error("  brew services start postgresql")
        return False
        
    except Exception as e:
        logger.error(f"\nUnexpected error: {e}")
        return False


if __name__ == "__main__":
    print("\n" + "="*60)
    print("Multi-Agent AI Recovery System - Database Setup")
    print("="*60 + "\n")
    
    print(f"This script will create the following databases:")
    print(f"  • {db_config.staging_db}")
    print(f"  • {db_config.transform_db}")
    print(f"  • {db_config.production_db}")
    print()
    
    response = input("Continue? (y/n): ").strip().lower()
    if response != 'y':
        print("Setup cancelled.")
        exit(0)
    
    print()
    success = create_databases()
    
    if not success:
        exit(1)
