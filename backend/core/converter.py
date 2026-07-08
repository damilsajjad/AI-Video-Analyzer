import os
import subprocess
import static_ffmpeg

# Add static ffmpeg binaries to the PATH
static_ffmpeg.add_paths()

def extract_audio(video_path: str, audio_path: str) -> str:
    """
    Extracts audio from a video file and saves it as an MP3.
    """
    # Create the output directory if it does not exist
    output_dir = os.path.dirname(audio_path)
    if output_dir:
        os.makedirs(output_dir, exist_ok=True)
        
    # ffmpeg command to extract audio and convert to MP3
    # -y: overwrite output files without asking
    # -i: input file
    # -vn: disable video recording
    # -acodec libmp3lame: use MP3 encoder
    # -ar 16000: set audio sampling rate to 16kHz (optimal for Whisper)
    # -ac 1: set audio channels to 1 (mono, optimal for Whisper)
    # -q:a 4: set variable bitrate quality (4 is a good balance, ~128kbps)
    command = [
        "ffmpeg",
        "-nostdin",
        "-y",
        "-i", video_path,
        "-vn",
        "-acodec", "libmp3lame",
        "-ar", "16000",
        "-ac", "1",
        "-q:a", "4",
        audio_path
    ]
    
    try:
        result = subprocess.run(
            command,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
            check=True
        )
        return os.path.abspath(audio_path)
    except subprocess.CalledProcessError as e:
        raise RuntimeError(f"FFmpeg audio extraction failed: {e.stderr}")
