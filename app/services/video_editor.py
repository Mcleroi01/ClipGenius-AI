import os
from pathlib import Path
from typing import Dict, List, Optional, Tuple, Union
import cv2
import numpy as np
from moviepy.editor import VideoFileClip, TextClip, CompositeVideoClip, ColorClip
from moviepy.video.fx.all import crop, resize
from moviepy.config import change_settings
from loguru import logger

# Set ImageMagick path if needed
# change_settings({"IMAGEMAGICK_BINARY": r"C:\Path\To\ImageMagick\magick.exe"})

class VideoEditor:
    """
    Handles video editing operations including cropping, resizing, and adding subtitles.
    """
    
    def __init__(self, output_dir: str = "output"):
        """
        Initialize the VideoEditor.
        
        Args:
            output_dir: Directory to save processed videos
        """
        self.output_dir = Path(output_dir)
        self.output_dir.mkdir(parents=True, exist_ok=True)
    
    def create_clip(
        self,
        video_path: str,
        start_time: float,
        end_time: float,
        output_path: Optional[str] = None,
        target_aspect_ratio: float = 9/16,  # 9:16 for vertical video
        add_subtitles: bool = True,
        subtitle_style: Dict = None,
        add_background: bool = True,
        background_color: str = "#000000",
        max_height: int = 1920
    ) -> str:
        """
        Create a clip from a video file.
        
        Args:
            video_path: Path to the source video
            start_time: Start time in seconds
            end_time: End time in seconds
            output_path: Output file path (default: auto-generated)
            target_aspect_ratio: Target aspect ratio (width/height)
            add_subtitles: Whether to add subtitles
            subtitle_style: Dictionary of subtitle styling options
            add_background: Whether to add background bars
            background_color: Background color in hex format
            max_height: Maximum height of the output video
            
        Returns:
            Path to the generated clip
        """
        try:
            # Set default subtitle style
            if subtitle_style is None:
                subtitle_style = {
                    'font': 'Arial-Bold',
                    'fontsize': 48,
                    'color': 'white',
                    'stroke_color': 'black',
                    'stroke_width': 2,
                    'method': 'caption',
                    'align': 'center',
                    'size': (None, 200),  # Width will be calculated
                    'position': ('center', 0.85),  # 85% from the top (near bottom)
                }
            
            # Generate output path if not provided
            if output_path is None:
                video_name = Path(video_path).stem
                output_path = self.output_dir / f"{video_name}_{int(start_time)}_{int(end_time)}.mp4"
            else:
                output_path = Path(output_path)
                output_path.parent.mkdir(parents=True, exist_ok=True)
            
            logger.info(f"Creating clip: {start_time:.1f}s - {end_time:.1f}s from {video_path}")
            
            # Load the video clip
            clip = VideoFileClip(str(video_path)).subclip(start_time, end_time)
            
            # Resize the clip to fit the target aspect ratio
            processed_clip = self._resize_for_aspect_ratio(
                clip,
                target_aspect_ratio=target_aspect_ratio,
                add_background=add_background,
                background_color=background_color,
                max_height=max_height
            )
            
            # Add subtitles if requested and available
            if add_subtitles:
                srt_path = str(Path(video_path).with_suffix('.srt'))
                if os.path.exists(srt_path):
                    processed_clip = self._add_subtitles(
                        processed_clip,
                        srt_path,
                        start_time,
                        end_time,
                        style=subtitle_style
                    )
            
            # Write the result to a file
            processed_clip.write_videofile(
                str(output_path),
                codec='libx264',
                audio_codec='aac',
                temp_audiofile='temp-audio.m4a',
                remove_temp=True,
                threads=4,
                preset='fast',
                ffmpeg_params=[
                    '-crf', '23',  # Constant Rate Factor (lower = better quality, 23 is default)
                    '-pix_fmt', 'yuv420p'  # Ensures compatibility with most devices
                ]
            )
            
            # Close the clips to free resources
            clip.close()
            processed_clip.close()
            
            logger.info(f"Clip saved to: {output_path}")
            return str(output_path)
            
        except Exception as e:
            logger.error(f"Error creating clip: {str(e)}")
            raise
    
    def _resize_for_aspect_ratio(
        self,
        clip,
        target_aspect_ratio: float = 9/16,
        add_background: bool = True,
        background_color: str = "#000000",
        max_height: int = 1920
    ):
        """
        Resize a clip to fit the target aspect ratio, optionally adding background bars.
        """
        # Calculate target dimensions
        original_width, original_height = clip.size
        original_aspect_ratio = original_width / original_height
        
        if original_aspect_ratio > target_aspect_ratio:
            # Video is wider than target (add top/bottom bars)
            new_width = int(original_height * target_aspect_ratio)
            new_height = original_height
            x_offset = (original_width - new_width) // 2
            y_offset = 0
        else:
            # Video is taller than target (add left/right bars)
            new_width = original_width
            new_height = int(original_width / target_aspect_ratio)
            x_offset = 0
            y_offset = (original_height - new_height) // 2
        
        # Crop the video
        cropped_clip = crop(
            clip,
            x1=x_offset,
            y1=y_offset,
            x2=x_offset + new_width,
            y2=y_offset + new_height
        )
        
        # Resize to target resolution if needed
        if max_height and new_height > max_height:
            scale_factor = max_height / new_height
            cropped_clip = resize(cropped_clip, scale_factor)
            new_width, new_height = cropped_clip.size
        
        if not add_background:
            return cropped_clip
        
        # Create background
        final_width = int(new_height * target_aspect_ratio)
        final_clip = ColorClip(
            size=(final_width, new_height),
            color=self._hex_to_rgb(background_color)
        ).set_duration(clip.duration)
        
        # Center the video on the background
        video_x = (final_width - new_width) // 2
        video_y = 0
        
        # Composite the video on top of the background
        return CompositeVideoClip([
            final_clip,
            cropped_clip.set_position((video_x, video_y))
        ])
    
    def _add_subtitles(
        self,
        clip,
        srt_path: str,
        start_time: float,
        end_time: float,
        style: Dict
    ):
        """
        Add subtitles to a video clip from an SRT file.
        """
        try:
            from pysrt import open as opensrt
            
            # Load subtitles
            subs = opensrt(srt_path)
            
            # Filter subtitles within the clip's time range
            clip_subs = [
                sub for sub in subs
                if sub.start.ordinal / 1000 >= start_time and
                   sub.end.ordinal / 1000 <= end_time
            ]
            
            if not clip_subs:
                logger.warning("No subtitles found in the specified time range")
                return clip
            
            # Create text clips for each subtitle
            text_clips = []
            for sub in clip_subs:
                # Calculate relative timings for the clip
                sub_start = sub.start.ordinal / 1000 - start_time
                sub_end = sub.end.ordinal / 1000 - start_time
                
                # Skip if the subtitle is outside the clip
                if sub_end < 0 or sub_start > clip.duration:
                    continue
                
                # Create text clip
                txt_clip = TextClip(
                    sub.text,
                    font=style.get('font', 'Arial-Bold'),
                    fontsize=style.get('fontsize', 48),
                    color=style.get('color', 'white'),
                    stroke_color=style.get('stroke_color', 'black'),
                    stroke_width=style.get('stroke_width', 2),
                    method=style.get('method', 'caption'),
                    align=style.get('align', 'center'),
                    size=style.get('size', (None, 200)),
                )
                
                # Set position and duration
                txt_clip = txt_clip.set_position(style.get('position', ('center', 0.85)), relative=True)
                txt_clip = txt_clip.set_start(sub_start).set_end(sub_end)
                
                text_clips.append(txt_clip)
            
            if not text_clips:
                return clip
                
            # Composite the video with subtitles
            return CompositeVideoClip([clip] + text_clips)
            
        except ImportError:
            logger.warning("pysrt not installed. Subtitles will not be added.")
            return clip
        except Exception as e:
            logger.error(f"Error adding subtitles: {str(e)}")
            return clip
    
    @staticmethod
    def _hex_to_rgb(hex_color: str) -> Tuple[int, int, int]:
        """Convert hex color to RGB tuple."""
        hex_color = hex_color.lstrip('#')
        return tuple(int(hex_color[i:i+2], 16) for i in (0, 2, 4))
    
    def generate_thumbnail(
        self,
        video_path: str,
        output_path: Optional[str] = None,
        time_sec: float = 5.0,
        size: Tuple[int, int] = (1080, 1920)  # Width, Height for 9:16
    ) -> str:
        """
        Generate a thumbnail from a video.
        
        Args:
            video_path: Path to the video file
            output_path: Output file path (default: same as video with _thumb.jpg)
            time_sec: Timestamp to capture (in seconds)
            size: Target size (width, height)
            
        Returns:
            Path to the generated thumbnail
        """
        try:
            if output_path is None:
                output_path = str(Path(video_path).with_suffix('')) + '_thumb.jpg'
            
            # Load the video
            cap = cv2.VideoCapture(video_path)
            fps = cap.get(cv2.CAP_PROP_FPS)
            frame_number = int(time_sec * fps)
            
            # Set the frame position
            cap.set(cv2.CAP_PROP_POS_FRAMES, frame_number)
            ret, frame = cap.read()
            cap.release()
            
            if not ret:
                raise ValueError(f"Could not read frame at {time_sec} seconds")
            
            # Convert BGR to RGB
            frame = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
            
            # Resize if needed
            if size:
                frame = cv2.resize(frame, size, interpolation=cv2.INTER_AREA)
            
            # Save the thumbnail
            cv2.imwrite(output_path, cv2.cvtColor(frame, cv2.COLOR_RGB2BGR), 
                       [int(cv2.IMWRITE_JPEG_QUALITY), 90])
            
            return output_path
            
        except Exception as e:
            logger.error(f"Error generating thumbnail: {str(e)}")
            raise
