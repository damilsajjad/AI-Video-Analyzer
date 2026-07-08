import os
from faster_whisper import WhisperModel

def transcribe_audio(audio_path: str, model_size: str = "base") -> str:
    """
    Transcribes an audio file using faster-whisper on CPU.
    """
    if not os.path.exists(audio_path):
        raise FileNotFoundError(f"Audio file not found: {audio_path}")
        
    # Load Whisper model on CPU with INT8 quantization for efficiency
    # device="cpu", compute_type="int8" is the standard fast configuration for CPUs
    model = WhisperModel(model_size, device="cpu", compute_type="int8")
    
    # Transcribe the audio
    segments, info = model.transcribe(
        audio_path,
        beam_size=5,
        word_timestamps=False
    )
    
    # Iterate through segments and combine the text
    transcript_segments = []
    for segment in segments:
        # segment.text contains the transcribed string
        transcript_segments.append(segment.text.strip())
        
    return " ".join(transcript_segments)
