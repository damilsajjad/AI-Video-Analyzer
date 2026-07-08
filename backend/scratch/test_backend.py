import os
import sys

# Add backend directory to path
sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..")))

# Import core modules
from backend.core.downloader import download_video
from backend.core.converter import extract_audio
from backend.core.transcriber import transcribe_audio

def main():
    print("AI Video Analyzer Integration Test")
    print("---------------------------------")
    
    # Setup test folder
    test_dir = os.path.abspath(os.path.join(os.path.dirname(__file__), "test_temp"))
    os.makedirs(test_dir, exist_ok=True)
    
    # We will test downloading a very short sample video or direct audio link if possible
    # For testing, we can use a small public video file URL:
    test_url = "https://raw.githubusercontent.com/intel-iot-devkit/sample-videos/master/person-bicycle-car-detection.mp4"
    
    try:
        print(f"Step 1: Downloading test video from {test_url}...")
        video_path = download_video(test_url, test_dir)
        print(f"Downloaded successfully to: {video_path}")
        
        print("\nStep 2: Extracting audio stream...")
        audio_path = os.path.join(test_dir, "test_audio.mp3")
        audio_filepath = extract_audio(video_path, audio_path)
        print(f"Audio extracted successfully to: {audio_filepath}")
        
        print("\nStep 3: Transcribing audio with faster-whisper base model...")
        print("Note: If this is the first run, the Whisper base model will be downloaded automatically (~140MB).")
        transcript = transcribe_audio(audio_filepath, model_size="base")
        print("\nTranscription complete!")
        print("-----------------------")
        print(transcript)
        print("-----------------------")
        
        print("\nIntegration test finished successfully!")
        
    except Exception as e:
        print(f"\nERROR: Test failed: {e}")
        import traceback
        traceback.print_exc()

if __name__ == "__main__":
    main()
