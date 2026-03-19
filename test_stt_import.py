try:
    from faster_whisper import WhisperModel
    print("Success: faster_whisper imported")
except ImportError as e:
    print(f"Error: {e}")
