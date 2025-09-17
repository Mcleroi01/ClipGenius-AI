import argparse
import json
import os
import sys
from pathlib import Path
from typing import Dict, List, Optional
from dotenv import load_dotenv

from loguru import logger

# Load environment variables from .env file
load_dotenv()

from app.services.video_downloader import VideoDownloader
from app.services.audio_processor import AudioProcessor
from app.services.content_analyzer import ContentAnalyzer
from app.services.video_editor import VideoEditor

# Configure logger
logger.remove()
logger.add(
    sys.stderr,
    format="<green>{time:YYYY-MM-DD HH:mm:ss}</green> | <level>{level: <8}</level> | <level>{message}</level>"
)
logger.add("clipgenius.log", rotation="10 MB", level="DEBUG")

class ClipGenius:
    """
    Main application class for ClipGenius AI.
    """
    
    def __init__(self, output_dir: str = "output"):
        """
        Initialize the ClipGenius application.
        
        Args:
            output_dir: Base directory for all outputs
        """
        self.output_dir = Path(output_dir)
        self.output_dir.mkdir(parents=True, exist_ok=True)
        
        # Initialize components
        self.downloader = VideoDownloader(output_dir=self.output_dir / "downloads")
        self.audio_processor = AudioProcessor(model_size="base")
        self.content_analyzer = ContentAnalyzer()
        self.editor = VideoEditor(output_dir=self.output_dir / "clips")
        
        # Create necessary directories
        (self.output_dir / "transcripts").mkdir(exist_ok=True)
        (self.output_dir / "metadata").mkdir(exist_ok=True)
    
    def process_video(
        self,
        youtube_url: str,
        max_clips: int = 5,
        min_duration: int = 15,
        max_duration: int = 60,
        language: str = "fr",
        keep_files: bool = False
    ) -> List[Dict]:
        """
        Process a YouTube video and generate short clips.
        
        Args:
            youtube_url: URL of the YouTube video
            max_clips: Maximum number of clips to generate
            min_duration: Minimum duration of each clip in seconds
            max_duration: Maximum duration of each clip in seconds
            language: Language code for transcription
            keep_files: Whether to keep intermediate files
            
        Returns:
            List of dictionaries containing information about generated clips
        """
        try:
            logger.info(f"Starting processing for: {youtube_url}")
            
            # Step 1: Download the video and extract audio
            logger.info("Downloading video...")
            video_path, audio_path = self.downloader.download_video(youtube_url)
            if not video_path or not audio_path:
                raise Exception("Failed to download video or extract audio")
            
            logger.info(f"Video downloaded to: {video_path}")
            logger.info(f"Audio extracted to: {audio_path}")
            
            # Step 2: Transcribe the audio
            logger.info("Transcribing audio...")
            transcription = self.audio_processor.transcribe_audio(
                audio_path=audio_path,
                language=language,
                word_timestamps=True
            )
            
            # Save transcription
            transcript_path = self.output_dir / "transcripts" / f"{Path(video_path).stem}.json"
            with open(transcript_path, 'w', encoding='utf-8') as f:
                json.dump(transcription, f, ensure_ascii=False, indent=2)
            logger.info(f"Transcription saved to: {transcript_path}")
            
            # Step 3: Find key moments
            logger.info("Analyzing content for key moments...")
            key_moments = self.content_analyzer.find_key_moments(
                transcription=transcription,
                max_clips=max_clips,
                min_duration=min_duration,
                max_duration=max_duration
            )
            
            if not key_moments:
                logger.warning("No key moments found in the video")
                return []
            
            logger.info(f"Found {len(key_moments)} potential clips")
            
            # Step 4: Generate clips
            logger.info("Generating clips...")
            results = []
            
            for i, moment in enumerate(key_moments, 1):
                try:
                    logger.info(f"Processing clip {i}/{len(key_moments)}: {moment.get('title', 'Untitled')}")
                    
                    # Generate output filename
                    clip_name = f"clip_{i}_{int(moment['start_time'])}_{int(moment['end_time'])}"
                    output_path = self.output_dir / "clips" / f"{clip_name}.mp4"
                    
                    # Create the clip
                    clip_path = self.editor.create_clip(
                        video_path=video_path,
                        start_time=moment['start_time'],
                        end_time=moment['end_time'],
                        output_path=output_path,
                        target_aspect_ratio=9/16,
                        add_subtitles=True,
                        add_background=True
                    )
                    
                    # Generate thumbnail
                    thumbnail_path = self.editor.generate_thumbnail(
                        video_path=clip_path,
                        output_path=str(output_path).replace('.mp4', '_thumb.jpg'),
                        time_sec=min(5, (moment['end_time'] - moment['start_time']) / 2)
                    )
                    
                    # Generate metadata
                    metadata = {
                        'title': moment.get('title', f'Clip {i}'),
                        'description': self.content_analyzer.generate_video_description(moment),
                        'hashtags': self.content_analyzer.generate_hashtags(moment),
                        'start_time': moment['start_time'],
                        'end_time': moment['end_time'],
                        'duration': moment.get('duration', moment['end_time'] - moment['start_time']),
                        'video_path': str(clip_path),
                        'thumbnail_path': thumbnail_path,
                        'original_url': youtube_url
                    }
                    
                    # Save metadata
                    metadata_path = self.output_dir / "metadata" / f"{clip_name}.json"
                    with open(metadata_path, 'w', encoding='utf-8') as f:
                        json.dump(metadata, f, ensure_ascii=False, indent=2)
                    
                    results.append(metadata)
                    logger.info(f"Clip {i} created: {clip_path}")
                    
                except Exception as e:
                    logger.error(f"Error creating clip {i}: {str(e)}")
                    continue
            
            # Clean up temporary files if requested
            if not keep_files:
                logger.info("Cleaning up temporary files...")
                if os.path.exists(video_path):
                    os.remove(video_path)
                if os.path.exists(audio_path):
                    os.remove(audio_path)
            
            logger.info(f"Processing complete. Generated {len(results)} clips.")
            return results
            
        except Exception as e:
            logger.error(f"Error processing video: {str(e)}")
            raise

def parse_arguments():
    """Parse command line arguments."""
    parser = argparse.ArgumentParser(description='ClipGenius AI - Create short clips from long videos')
    
    # Required arguments
    parser.add_argument('--url', type=str, required=True, help='YouTube video URL')
    
    # Optional arguments
    parser.add_argument('--output-dir', type=str, default='output', help='Output directory')
    parser.add_argument('--max-clips', type=int, default=5, help='Maximum number of clips to generate')
    parser.add_argument('--min-duration', type=int, default=15, help='Minimum clip duration in seconds')
    parser.add_argument('--max-duration', type=int, default=60, help='Maximum clip duration in seconds')
    parser.add_argument('--language', type=str, default='fr', help='Video language code (e.g., fr, en)')
    parser.add_argument('--keep-files', action='store_true', help='Keep intermediate files')
    
    return parser.parse_args()

def main():
    """Main entry point for the application."""
    try:
        # Parse command line arguments
        args = parse_arguments()
        
        # Initialize and run the application
        app = ClipGenius(output_dir=args.output_dir)
        results = app.process_video(
            youtube_url=args.url,
            max_clips=args.max_clips,
            min_duration=args.min_duration,
            max_duration=args.max_duration,
            language=args.language,
            keep_files=args.keep_files
        )
        
        # Print results
        print("\n=== Processing Complete ===")
        print(f"Generated {len(results)} clips:")
        for i, clip in enumerate(results, 1):
            print(f"\nClip {i}: {clip['title']}")
            print(f"Duration: {clip['duration']:.1f}s ({clip['start_time']:.1f}s - {clip['end_time']:.1f}s)")
            print(f"Video: {clip['video_path']}")
            print(f"Thumbnail: {clip['thumbnail_path']}")
            print(f"Description: {clip['description']}")
            print(f"Hashtags: {' '.join(['#' + tag for tag in clip['hashtags']])}")
        
        return 0
        
    except Exception as e:
        logger.critical(f"Fatal error: {str(e)}")
        return 1

if __name__ == "__main__":
    sys.exit(main())
