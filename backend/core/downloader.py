import os
import urllib.request
import urllib.parse
import yt_dlp

def download_video(url: str, output_dir: str) -> str:
    """
    Downloads a video from a URL.
    Uses urllib.request for direct video files (e.g., ending in .mp4, .mkv, .mp3),
    and falls back to yt-dlp for video streaming services (e.g. YouTube, Vimeo).
    Returns the absolute path to the downloaded video file.
    """
    os.makedirs(output_dir, exist_ok=True)
    
    # Standard video/audio extensions to detect direct files
    direct_extensions = ('.mp4', '.mkv', '.avi', '.mov', '.flv', '.webm', '.mp3', '.wav', '.m4a', '.aac')
    
    # Parse URL to check extension
    parsed_url = urllib.parse.urlparse(url)
    url_path = parsed_url.path.lower()
    
    is_direct = any(url_path.endswith(ext) for ext in direct_extensions)
    
    if is_direct:
        # Extract filename from path
        filename = os.path.basename(parsed_url.path)
        if not filename:
            filename = "downloaded_media.mp4"
            
        filepath = os.path.join(output_dir, filename)
        
        # Download directly using urllib with a generic User-Agent
        opener = urllib.request.build_opener()
        opener.addheaders = [('User-Agent', 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36')]
        urllib.request.install_opener(opener)
        
        urllib.request.urlretrieve(url, filepath)
        return os.path.abspath(filepath)
    
    # Fallback to yt-dlp for video platforms
    ydl_opts = {
        'format': 'bestvideo[ext=mp4]+bestaudio[ext=m4a]/best[ext=mp4]/best',
        'outtmpl': os.path.join(output_dir, '%(id)s.%(ext)s'),
        'noplaylist': True,
        'quiet': True,
        'no_warnings': True,
    }
    
    with yt_dlp.YoutubeDL(ydl_opts) as ydl:
        info = ydl.extract_info(url, download=True)
        filepath = ydl.prepare_filename(info)
        
        if not os.path.exists(filepath):
            base_name = os.path.splitext(os.path.basename(filepath))[0]
            for file in os.listdir(output_dir):
                if file.startswith(base_name):
                    filepath = os.path.join(output_dir, file)
                    break
                    
        return os.path.abspath(filepath)
