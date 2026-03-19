#!/usr/bin/env python3
"""
End-to-End Pipeline Test
Creates a mock audio file, processes it through the pipeline, and verifies DB storage.
"""
import sys
import os
import time
import shutil

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from core.orchestrator import Orchestrator
from core.db import get_session, Case
from sqlmodel import select

# Directories
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DATA_DIR = os.path.join(BASE_DIR, "data")
INGEST_DIR = os.path.join(DATA_DIR, "ingest")
PROCESSING_DIR = os.path.join(DATA_DIR, "processing")
PROCESSED_DIR = os.path.join(DATA_DIR, "processed")
ERROR_DIR = os.path.join(DATA_DIR, "error")

def setup_directories():
    """Create necessary directories."""
    for d in [INGEST_DIR, PROCESSING_DIR, PROCESSED_DIR, ERROR_DIR]:
        os.makedirs(d, exist_ok=True)
        
def create_mock_audio():
    """Create a mock audio file for testing."""
    mock_file = os.path.join(INGEST_DIR, "test_call.mp3")
    with open(mock_file, 'w') as f:
        f.write("Mock audio content for testing")
    print(f"Created mock audio file: {mock_file}")
    return mock_file

def move_to_processing(filepath):
    """Simulate the watcher moving file to processing."""
    filename = os.path.basename(filepath)
    dest = os.path.join(PROCESSING_DIR, filename)
    shutil.move(filepath, dest)
    print(f"Moved to processing: {dest}")
    return dest

def process_and_verify():
    """Run the orchestrator to process the file."""
    print("\nStarting orchestrator for single-pass processing...")
    orchestrator = Orchestrator()
    
    # Process files in queue (single poll)
    orchestrator.poll_directory()
    
    # Give threads time to complete
    time.sleep(3)
    orchestrator.stop()
    
    print("\nVerifying database storage...")
    with get_session() as session:
        statement = select(Case).order_by(Case.processed_at.desc())
        cases = session.exec(statement).all()
        
        if not cases:
            print("❌ ERROR: No cases found in database!")
            return False
        
        latest_case = cases[0]
        print(f"✅ Case created: ID={latest_case.id}, File={latest_case.filename}")
        print(f"   Flags detected: {len(latest_case.flags)}")
        
        for flag in latest_case.flags:
            print(f"   - {flag.category} (confidence: {flag.confidence:.2f}, source: {flag.source})")
        
        return True

def main():
    print("=== End-to-End Pipeline Test ===\n")
    
    # Setup
    setup_directories()
    
    # Create and move test file
    mock_audio = create_mock_audio()
    processing_file = move_to_processing(mock_audio)
    
    # Process
    success = process_and_verify()
    
    if success:
        print("\n✅ Pipeline test completed successfully!")
        return 0
    else:
        print("\n❌ Pipeline test failed!")
        return 1

if __name__ == "__main__":
    sys.exit(main())
