import time
import os
import shutil
import logging
from watchdog.observers import Observer
from watchdog.events import FileSystemEventHandler

# Configure logging
logging.basicConfig(level=logging.INFO,
                    format='%(asctime)s - %(message)s',
                    datefmt='%Y-%m-%d %H:%M:%S')

INGEST_DIR = "../data/ingest"
PROCESSING_DIR = "../data/processing"
PROCESSED_DIR = "../data/processed"
ERROR_DIR = "../data/error"

AUDIO_EXTENSIONS = ('.mp3', '.wav', '.m4a', '.flac')

class AudioHandler(FileSystemEventHandler):
    def on_created(self, event):
        if event.is_directory:
            return
        
        filename = event.src_path
        if filename.lower().endswith(AUDIO_EXTENSIONS):
            logging.info(f"New audio file detected: {filename}")
            self.process_file(filename)

    def process_file(self, filepath):
        try:
            # Wait for file to be completely written (simple check)
            initial_size = -1
            while initial_size != os.path.getsize(filepath):
                initial_size = os.path.getsize(filepath)
                time.sleep(1)

            filename = os.path.basename(filepath)
            dest_path = os.path.join(PROCESSING_DIR, filename)
            
            logging.info(f"Moving {filename} to processing queue...")
            shutil.move(filepath, dest_path)
            
            # TODO: Trigger processing pipeline (API call or queue push)
            logging.info(f"File ready for processing: {dest_path}")

        except Exception as e:
            logging.error(f"Error processing file {filepath}: {e}")
            try:
                shutil.move(filepath, os.path.join(ERROR_DIR, os.path.basename(filepath)))
            except:
                pass

def setup_directories():
    for d in [INGEST_DIR, PROCESSING_DIR, PROCESSED_DIR, ERROR_DIR]:
        if not os.path.exists(d):
            os.makedirs(d)
            logging.info(f"Created directory: {d}")

if __name__ == "__main__":
    setup_directories()
    event_handler = AudioHandler()
    observer = Observer()
    observer.schedule(event_handler, INGEST_DIR, recursive=False)
    observer.start()
    logging.info(f"Monitoring {INGEST_DIR} for audio files...")
    
    try:
        while True:
            time.sleep(1)
    except KeyboardInterrupt:
        observer.stop()
    observer.join()
