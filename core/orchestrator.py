import time
import os
import shutil
import logging
import json
from concurrent.futures import ThreadPoolExecutor

from .analyzer import RiskAnalyzer

# Configure logging
logging.basicConfig(level=logging.INFO,
                    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
                    datefmt='%Y-%m-%d %H:%M:%S')
logger = logging.getLogger("Orchestrator")

PROCESSING_DIR = "../data/processing"
PROCESSED_DIR = "../data/processed"
ERROR_DIR = "../data/error"
RESULTS_DIR = "../data/results"

class Orchestrator:
    def __init__(self):
        self.executor = ThreadPoolExecutor(max_workers=3)
        self.running = True
        
        # Initialize engines
        self.analyzer = RiskAnalyzer()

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
            
            # 2. Save Results
            os.makedirs(RESULTS_DIR, exist_ok=True)
            result_file = os.path.join(RESULTS_DIR, os.path.basename(filepath) + ".json")
            with open(result_file, 'w') as f:
                f.write(result.model_dump_json(indent=2))
            
            # 3. Move to Processed
            filename = os.path.basename(filepath)
            shutil.move(filepath, os.path.join(PROCESSED_DIR, filename))
            logger.info(f"Successfully processed {filename}. Results saved to {result_file}")
            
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
