import sys
import os

# Add parent directory to path to import core module
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from core.db import get_session, Case
from sqlmodel import select

def test_db_connection():
    print("Testing database connection from Dashboard context...")
    try:
        with get_session() as session:
            statement = select(Case)
            results = session.exec(statement).all()
            print(f"SUCCESS: Database connection working. Found {len(results)} cases.")
            return True
    except Exception as e:
        print(f"ERROR: Database connection failed: {e}")
        return False

if __name__ == "__main__":
    success = test_db_connection()
    sys.exit(0 if success else 1)
