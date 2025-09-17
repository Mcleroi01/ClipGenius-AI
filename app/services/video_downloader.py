import os
import ssl
import certifi
import urllib3
from pathlib import Path
from typing import Optional, Tuple, Dict, Any
import yt_dlp
from loguru import logger

# Disable SSL warnings
urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)

# Configure SSL to use certifi's certificates with more permissive settings
ssl_context = ssl.create_default_context()
ssl_context.check_hostname = False
ssl_context.verify_mode = ssl.CERT_NONE  # Disable certificate verification

# Try to load certifi's certificates, but don't fail if it doesn't work
try:
    ssl_context.load_verify_locations(certifi.where())
except Exception as e:
    logger.warning(f"Could not load certifi certificates: {e}")
    # Continue without certifi certificates

class VideoDownloader:
    """
    Handles downloading videos from YouTube and extracting audio.
    """
    
    def __init__(self, output_dir: str = "downloads"):
        """
        Initialize the VideoDownloader.
        
        Args:
            output_dir: Directory to save downloaded files
        """
        self.output_dir = Path(output_dir)
        self.output_dir.mkdir(parents=True, exist_ok=True)
        
        # Set environment variables for SSL
        os.environ['PYTHONHTTPSVERIFY'] = '0'  # Disable HTTPS verification
        os.environ['SSL_CERT_FILE'] = certifi.where()  # Use certifi's certificates
        
        # Patch the default SSL context
        ssl._create_default_https_context = ssl._create_unverified_context
        
    def download_video(self, url: str, quality: str = 'best') -> Tuple[Optional[str], Optional[str]]:
        """
        Download a video from YouTube and extract audio.
        
        Args:
            url: YouTube video URL
            quality: Video quality (e.g., 'best', 'worst', '720p')
            
        Returns:
            Tuple containing (video_path, audio_path) if successful, (None, None) otherwise
        """
        video_id = self._extract_video_id(url)
        if not video_id:
            logger.error(f"Invalid YouTube URL: {url}")
            return None, None
            
        video_path = self.output_dir / f"{video_id}.mp4"
        audio_path = self.output_dir / f"{video_id}.mp3"
        
        # If video already exists, check if we need to extract audio
        if video_path.exists() and video_path.stat().st_size > 0:
            logger.info(f"Video already exists at {video_path}")
            if not audio_path.exists() or audio_path.stat().st_size == 0:
                logger.info("Audio file not found or empty, extracting from video...")
                if not self._extract_audio(video_path, audio_path):
                    logger.error("Failed to extract audio from existing video")
                    return None, None
            return str(video_path), str(audio_path)
        
        # Configuration for downloading best quality video and audio
        ydl_opts = {
            'format': 'bestvideo[ext=mp4]+bestaudio[ext=m4a]/best[ext=mp4]/best',
            'nocheckcertificate': True,
            'outtmpl': str(self.output_dir / '%(id)s.%(ext)s'),
            'merge_output_format': 'mp4',
            'quiet': False,
            'no_warnings': False,
            'ignoreerrors': False,
            'extract_audio': False,
            'cachedir': False,
            'source_address': '0.0.0.0',
            'force_generic_extractor': True,
            'extractor_retries': 3,
            'retries': 10,
            'fragment_retries': 10,
            'skip_unavailable_fragments': True,
            'keep_fragments': False,
            'noprogress': False,
            'writethumbnail': False,
            'writesubtitles': False,
            'writeautomaticsub': False,
            'allsubtitles': False,
            'prefer_ffmpeg': True,
            'ffmpeg_location': None,
            'http_chunk_size': 1048576,
            'continuedl': True,
            'nopart': False,
            'no_color': False,
            'simulate': False,
            'format_sort': ['res:1080', 'res:720', 'res:480', 'res:360', 'res:240', 'res:144'],
            'socket_timeout': 60,
            'extract_flat': False,
            'youtube_include_dash_manifest': False,
            'youtube_include_hls_manifest': False,
            'prefer_insecure': True,
            'http_headers': {
                'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36',
                'Accept': 'text/html,application/xhtml+xml,application/xml;q=0.9,image/webp,*/*;q=0.8',
                'Accept-Language': 'en-US,en;q=0.5',
            },
            'postprocessors': [
                # Extract audio using ffmpeg
                {
                    'key': 'FFmpegExtractAudio',
                    'preferredcodec': 'mp3',
                    'preferredquality': '192',
                },
                # Ensure video is in mp4 format
                {
                    'key': 'FFmpegVideoConvertor',
                    'preferedformat': 'mp4',
                }
            ]
        }
        
        try:
            # Set the SSL context for urllib
            import urllib.request
            urllib.request.install_opener(urllib.request.build_opener(
                urllib.request.HTTPSHandler(context=ssl_context)
            ))
            
            with yt_dlp.YoutubeDL(ydl_opts) as ydl:
                # Set the SSL context for yt-dlp
                ydl._opener.add_handler(urllib.request.HTTPSHandler(context=ssl_context))
                
                # Download the video
                info = ydl.extract_info(url, download=True)
                if not info:
                    logger.error("Failed to extract video info")
                    return None, None
                    
                # Get the downloaded video path
                video_path = self.output_dir / f"{video_id}.mp4"
                audio_path = self.output_dir / f"{video_id}.mp3"
                
                # If audio wasn't extracted automatically, extract it now
                if not audio_path.exists():
                    try:
                        import subprocess
                        subprocess.run(
                            ['ffmpeg', '-i', str(video_path), '-q:a', '0', '-map', 'a', str(audio_path)],
                            check=True
                        )
                    except Exception as e:
                        logger.error(f"Error extracting audio: {e}")
                        return None, None
                logger.info(f"Successfully downloaded video to {video_path}")
                return str(video_path), str(audio_path)
                
        except Exception as e:
            logger.error(f"Error downloading video: {str(e)}")
            logger.exception("Detailed error:")
            return None, None
    
    def _extract_audio(self, video_path: Path, output_path: Path) -> bool:
        """Extract audio from video file using moviepy."""
        try:
            from moviepy.editor import VideoFileClip
            import os
            
            # Create parent directory if it doesn't exist
            output_path.parent.mkdir(parents=True, exist_ok=True)
            
            logger.info(f"Extracting audio from {video_path} to {output_path}")
            
            try:
                # Load the video file
                video = VideoFileClip(str(video_path))
                
                # Extract audio and save as MP3
                video.audio.write_audiofile(
                    str(output_path),
                    codec='libmp3lame',
                    bitrate='192k',
                    fps=44100,
                    verbose=False,
                    logger=None
                )
                
                # Close the video file to free resources
                video.close()
                
                # Verify the output file was created and has content
                if not output_path.exists() or output_path.stat().st_size == 0:
                    logger.error("Failed to create non-empty audio file")
                    return False
                    
                logger.info(f"Successfully extracted audio to {output_path}")
                return True
                
            except Exception as e:
                logger.error(f"Error during audio extraction: {str(e)}")
                return False
            
        except Exception as e:
            logger.error(f"Error initializing audio extraction: {e}")
            logger.exception("Detailed error:")
            return False
    
    @staticmethod
    def _extract_video_id(url: str) -> Optional[str]:
        """Extract video ID from YouTube URL."""
        import re
        
        patterns = [
            r'(?:youtube\.com/watch\?v=|youtu\.be/|youtube\.com/embed/|youtube\.com/v/|youtube\.com/watch/\?v=)([^&\n?#]+)',
        ]
        
        for pattern in patterns:
            match = re.search(pattern, url)
            if match:
                return match.group(1)
                
        return None
