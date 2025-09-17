import json
import os
from typing import Dict, List, Optional, Tuple
import openai
from loguru import logger

class ContentAnalyzer:
    """
    Analyzes transcript content to identify key moments using LLMs.
    """
    
    def __init__(self, api_key: Optional[str] = None, model: str = "gpt-4-turbo"):
        """
        Initialize the ContentAnalyzer.
        
        Args:
            api_key: OpenAI API key. If None, will try to get from environment.
            model: The LLM model to use for analysis.
        """
        self.api_key = api_key or os.getenv('OPENAI_API_KEY')
        if not self.api_key:
            raise ValueError("OpenAI API key is required. Set OPENAI_API_KEY in environment variables.")
            
        self.model = model
        openai.api_key = self.api_key
        
    def find_key_moments(
        self,
        transcription: Dict,
        max_clips: int = 10,
        min_duration: int = 15,
        max_duration: int = 60,
        context_seconds: int = 5
    ) -> List[Dict]:
        """
        Find key moments in the transcription that would make good clips.
        
        Args:
            transcription: The transcription result from AudioProcessor
            max_clips: Maximum number of clips to return
            min_duration: Minimum duration of a clip in seconds
            max_duration: Maximum duration of a clip in seconds
            context_seconds: Additional seconds to include before and after for context
            
        Returns:
            List of dictionaries containing clip information
        """
        try:
            # Prepare the transcript for analysis
            segments = transcription.get('segments', [])
            if not segments:
                logger.warning("No segments found in transcription")
                return []
                
            # Create a clean transcript with timestamps
            transcript = "\n".join(
                f"[{s['start']:.1f}s - {s['end']:.1f}s] {s['text']}" 
                for s in segments
            )
            
            # Create a prompt for the LLM
            system_prompt = """
            You are a professional video editor specializing in creating engaging short-form content 
            for platforms like TikTok, Instagram Reels, and YouTube Shorts. Your task is to identify 
            the most engaging, informative, or entertaining moments from a transcript that would 
            perform well as short video clips.
            
            For each clip, provide:
            1. A brief title summarizing the key point
            2. Start and end timestamps (in seconds)
            3. A short description of why this moment is engaging
            
            Look for moments that:
            - Contain interesting insights or surprising facts
            - Are emotionally engaging (funny, inspiring, controversial, etc.)
            - Have clear, self-contained messages
            - Would work well with visual elements
            - Are between 15-60 seconds long
            
            Format your response as a JSON array of objects with these fields:
            - title: Short title for the clip
            - start_time: Start time in seconds
            - end_time: End time in seconds
            - description: 1-2 sentences explaining why this is a good clip
            """
            
            user_prompt = f"""
            Here's the transcript with timestamps:
            
            {transcript}
            
            Please identify up to {max_clips} key moments that would make engaging short clips.
            Each clip should be between {min_duration} and {max_duration} seconds long.
            
            Return ONLY a valid JSON array of objects, with no other text or explanation.
            """
            
            # Call the OpenAI API
            response = openai.ChatCompletion.create(
                model=self.model,
                messages=[
                    {"role": "system", "content": system_prompt},
                    {"role": "user", "content": user_prompt}
                ],
                temperature=0.7,
                max_tokens=2000
            )
            
            # Parse the response
            content = response.choices[0].message.content
            try:
                clips = json.loads(content)
                if not isinstance(clips, list):
                    raise ValueError("Expected a list of clips")
                    
                # Add context to the clips
                for clip in clips:
                    clip['start_time'] = max(0, float(clip['start_time']) - context_seconds)
                    clip['end_time'] = min(
                        float(clip['end_time']) + context_seconds,
                        segments[-1]['end']  # Don't go beyond the end of the video
                    )
                    clip['duration'] = clip['end_time'] - clip['start_time']
                    
                return clips
                
            except (json.JSONDecodeError, KeyError, ValueError) as e:
                logger.error(f"Error parsing LLM response: {e}")
                logger.debug(f"Raw response: {content}")
                return []
                
        except Exception as e:
            logger.error(f"Error finding key moments: {str(e)}")
            return []
    
    def generate_video_description(self, clip_info: Dict) -> str:
        """
        Generate an engaging description for a video clip.
        
        Args:
            clip_info: Dictionary containing clip information
            
        Returns:
            Formatted description string
        """
        try:
            prompt = f"""
            Write an engaging video description for a short-form video with the following details:
            
            Title: {clip_info.get('title', 'Untitled')}
            Content: {clip_info.get('description', 'No description')}
            
            The description should be:
            - 1-2 sentences maximum
            - Include relevant hashtags (3-5)
            - Include a call-to-action
            - Be written in a conversational, engaging style
            - Be in the same language as the content
            
            Return ONLY the description text, with no additional formatting or explanations.
            """
            
            response = openai.ChatCompletion.create(
                model=self.model,
                messages=[
                    {"role": "system", "content": "You are a social media expert who writes engaging video descriptions."},
                    {"role": "user", "content": prompt}
                ],
                temperature=0.7,
                max_tokens=150
            )
            
            return response.choices[0].message.content.strip()
            
        except Exception as e:
            logger.error(f"Error generating video description: {str(e)}")
            return clip_info.get('description', 'Check out this clip!')
    
    def generate_hashtags(self, clip_info: Dict, count: int = 5) -> List[str]:
        """
        Generate relevant hashtags for a video clip.
        
        Args:
            clip_info: Dictionary containing clip information
            count: Number of hashtags to generate
            
        Returns:
            List of hashtags (without the # symbol)
        """
        try:
            if not clip_info or not clip_info.get('description'):
                return ["viral", "trending", "fyp"]
                
            prompt = f"""
            Generate {count} relevant hashtags for a video with this description:
            {clip_info.get('description', '')}
            
            Return ONLY a comma-separated list of hashtags, with no other text.
            Do not include the # symbol, just the words.
            """
            
            response = openai.ChatCompletion.create(
                model=self.model,
                messages=[
                    {"role": "system", "content": "You generate relevant social media hashtags."},
                    {"role": "user", "content": prompt}
                ],
                temperature=0.7,
                max_tokens=100
            )
            
            # Parse the response and clean up the hashtags
            tags = response.choices[0].message.content.strip().split(',')
            # Clean and validate hashtags
            clean_tags = []
            for tag in tags:
                tag = tag.strip().replace('#', '').replace(' ', '_')
                if tag and len(tag) <= 30:  # Max length for hashtags on most platforms
                    clean_tags.append(tag)
            
            # Return unique tags up to the requested count
            return list(dict.fromkeys(clean_tags))[:count]
            
        except Exception as e:
            logger.error(f"Error generating hashtags: {str(e)}")
            return ["viral", "trending", "fyp"]
