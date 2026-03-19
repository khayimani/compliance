#!/usr/bin/env python3
"""
AI Services Verification Script
Verifies that Whisper (STT) and vLLM (LLM) are correctly configured and reachable.
"""
import os
import sys
import time
import logging
import requests
import tempfile

# Add project root to path
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from core.stt import transcriber
from core.llm import LLMClient

# Configure logging
logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')
logger = logging.getLogger("VerifyAI")

def create_dummy_audio():
    """Create a dummy audio file for testing (silent wav)."""
    import wave
    import struct
    
    fd, path = tempfile.mkstemp(suffix=".wav")
    os.close(fd)
    
    with wave.open(path, 'w') as f:
        f.setnchannels(1)
        f.setsampwidth(2)
        f.setframerate(16000)
        # Write 1 second of silence
        data = struct.pack('<h', 0) * 16000
        f.writeframes(data)
        
    return path

def verify_stt():
    logger.info("=== Verifying Speech-to-Text (Whisper) ===")
    
    try:
        # Check configuration
        logger.info(f"Model: {transcriber.model_size}")
        logger.info(f"Device: {transcriber.device}")
        logger.info(f"Compute Type: {transcriber.compute_type}")
        
        # Test transcription
        audio_path = create_dummy_audio()
        try:
            start_time = time.time()
            transcript = transcriber.transcribe(audio_path)
            duration = time.time() - start_time
            
            logger.info(f"✅ Transcription successful!")
            logger.info(f"   Time taken: {duration:.2f}s")
            logger.info(f"   Detected language: {transcript.language}")
        finally:
            if os.path.exists(audio_path):
                os.remove(audio_path)
                
        return True
    except Exception as e:
        logger.error(f"❌ STT Verification Failed: {e}")
        return False

def verify_llm():
    logger.info("\n=== Verifying LLM (vLLM) ===")
    
    client = LLMClient()
    logger.info(f"Base URL: {client.base_url}")
    logger.info(f"Model: {client.model_name}")
    
    try:
        # Check connectivity
        health_url = f"{client.base_url}/models"
        logger.info(f"Checking connectivity to {health_url}...")
        
        try:
            response = requests.get(health_url, timeout=5)
            if response.status_code == 200:
                logger.info("✅ Connection established!")
                models = response.json()
                logger.info(f"   Available models: {[m['id'] for m in models.get('data', [])]}")
            else:
                logger.warning(f"⚠️ Endpoint reachable but returned status {response.status_code}")
        except requests.exceptions.ConnectionError:
            logger.error(f"❌ Connection failed. Is vLLM running on {client.base_url}?")
            logger.info("   Tip: If running in Docker, ensure ports are mapped.")
            return False
            
        # Test inference if connected
        logger.info("Sending test prompt...")
        risk_flag = client.analyze_context("I guarantee you 20% returns next month if you invest now.", "Agent")
        
        if risk_flag:
            logger.info("✅ Inference successful! Risk detected (as expected for this prompt).")
            logger.info(f"   Category: {risk_flag.category}")
            logger.info(f"   Confidence: {risk_flag.confidence}")
        else:
            logger.info("✅ Inference successful! (No risk detected/parsed, but request worked)")
            
        return True
        
    except Exception as e:
        logger.error(f"❌ LLM Verification Failed: {e}")
        return False

def main():
    print("Starting AI Services Verification...\n")
    
    stt_ok = verify_stt()
    llm_ok = verify_llm()
    
    print("\n=== Summary ===")
    print(f"STT (Whisper): {'✅ PASS' if stt_ok else '❌ FAIL'}")
    print(f"LLM (vLLM):    {'✅ PASS' if llm_ok else '❌ FAIL'}")
    
    if not stt_ok or not llm_ok:
        sys.exit(1)
    
    sys.exit(0)

if __name__ == "__main__":
    main()
