import time
import os
import shutil
import logging
import json
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime

from .analyzer import RiskAnalyzer
from .db import create_db_and_tables, get_session, Case, RiskFlag

# Configure logging
logging.basicConfig(level=logging.INFO,
                    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
                    datefmt='%Y-%m-%d %H:%M:%S')
logger = logging.getLogger("Orchestrator")

# Get project root directory
import sys
PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA_DIR = os.path.join(PROJECT_ROOT, "data")

PROCESSING_DIR = os.path.join(DATA_DIR, "processing")
PROCESSED_DIR = os.path.join(DATA_DIR, "processed")
ERROR_DIR = os.path.join(DATA_DIR, "error")
RESULTS_DIR = os.path.join(DATA_DIR, "results")

class Orchestrator:
    def __init__(self):
        self.executor = ThreadPoolExecutor(max_workers=3)
        self.running = True
        
        # Initialize engines
        self.analyzer = RiskAnalyzer()
        
        # Initialize DB
        create_db_and_tables()

    def start(self):
        logger.info("Orchestrator started. Watching for files in processing queue...")
        try:
            while self.running:
                self.poll_directory()
                time.sleep(2)
        except KeyboardInterrupt:
            self.stop()

    def stop(self):
        logger.info("Stopping orchestrator...")
        self.running = False
        self.executor.shutdown(wait=True)

    def poll_directory(self):
        files = [f for f in os.listdir(PROCESSING_DIR) if os.path.isfile(os.path.join(PROCESSING_DIR, f))]
        for filename in files:
            filepath = os.path.join(PROCESSING_DIR, filename)
            # Submit to thread pool
            self.executor.submit(self.process_task, filepath)

    def process_task(self, filepath):
        logger.info(f"Starting processing for {filepath}")
        try:
            # 1. Analyze
            result = self.analyzer.process_file(filepath)
            
            # 2. Save Results (Database)
            with get_session() as session:
                # Create Case
                case = Case(
                    filename=filepath,
                    processed_at=datetime.utcnow(),
                    engine_version=result.metadata.get("engine_version", "unknown"),
                    duration=0.0, # TODO: Get from transcript
                    language="en"
                )
                session.add(case)
                session.commit()
                session.refresh(case)
                
                # Create Flags
                for flag_data in result.flags:
                    flag = RiskFlag(
                        category=flag_data.category,
                        confidence=flag_data.confidence,
                        transcript_excerpt=flag_data.transcript_excerpt,
                        timestamp_start=flag_data.timestamp_start,
                        timestamp_end=flag_data.timestamp_end,
                        regulation_reference=flag_data.regulation_reference,
                        explanation=flag_data.explanation,
                        source=flag_data.source,
                        case_id=case.id
                    )
                    session.add(flag)
                session.commit()
                
                # Get case ID before session closes
                case_id = case.id
                
            logger.info(f"Successfully processed {filepath}. Results saved to DB (Case ID: {case_id})")
            
        except Exception as e:
            logger.error(f"Failed to process {filepath}: {e}", exc_info=True)
            try:
                shutil.move(filepath, os.path.join(ERROR_DIR, os.path.basename(filepath)))
            except:
                pass

if __name__ == "__main__":
    # Ensure dirs exist
    for d in [PROCESSING_DIR, PROCESSED_DIR, ERROR_DIR, RESULTS_DIR]:
        os.makedirs(d, exist_ok=True)
        
    orchestrator = Orchestrator()
    orchestrator.start()
