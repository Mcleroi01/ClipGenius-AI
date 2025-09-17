import json
import os
from pathlib import Path
from typing import Dict, List, Optional, Tuple
import torch
import whisper
from loguru import logger

class AudioProcessor:
    """
    Handles audio processing and transcription using OpenAI's Whisper.
    """
    
    def __init__(self, model_size: str = "base", device: Optional[str] = None):
        """
        Initialize the AudioProcessor.
        
        Args:
            model_size: Whisper model size (tiny, base, small, medium, large)
            device: Device to run the model on (cuda, cpu, mps)
        """
        self.model_size = model_size
        self.device = device or ('cuda' if torch.cuda.is_available() else 'mps' if torch.backends.mps.is_available() else 'cpu')
        self.model = None
        
    def load_model(self):
        """Load the Whisper model."""
        if self.model is None:
            logger.info(f"Loading Whisper {self.model_size} model on {self.device}...")
            self.model = whisper.load_model(self.model_size, device=self.device)
            
    def transcribe_audio(
        self,
        audio_path: str,
        language: str = "fr",
        word_timestamps: bool = True
    ) -> Dict:
        """
        Transcribe audio file using Whisper.
        
        Args:
            audio_path: Path to the audio file
            language: Language code (e.g., 'fr' for French, 'en' for English)
            word_timestamps: Whether to include word-level timestamps
            
        Returns:
            Dictionary containing transcription results
        """
        self.load_model()
        
        if not os.path.exists(audio_path):
            raise FileNotFoundError(f"Audio file not found: {audio_path}")
            
        logger.info(f"Transcribing audio: {audio_path}")
        
        try:
            # Load audio and pad/trim it to fit 30 seconds
            audio = whisper.load_audio(audio_path)
            audio = whisper.pad_or_trim(audio)
            
            # Make log-Mel spectrogram and move to the same device as the model
            mel = whisper.log_mel_spectrogram(audio).to(self.model.device)
            
            # Detect the spoken language
            _, probs = self.model.detect_language(mel)
            detected_language = max(probs, key=probs.get)
            logger.info(f"Detected language: {detected_language} (confidence: {probs[detected_language]:.2f})")
            
            # Decode the audio
            options = whisper.DecodingOptions(
                language=language if language != 'auto' else detected_language,
                fp16=False if self.device == 'cpu' else True,
                without_timestamps=False,
                word_timestamps=word_timestamps
            )
            
            # Transcribe
            result = whisper.transcribe(
                self.model,
                audio_path,
                verbose=False,
                word_timestamps=word_timestamps,
                **options.__dict__
            )
            
            # Save transcription to file
            output_path = Path(audio_path).with_suffix('.json')
            with open(output_path, 'w', encoding='utf-8') as f:
                json.dump(result, f, ensure_ascii=False, indent=2)
                
            logger.info(f"Transcription saved to: {output_path}")
            
            return {
                'text': result.get('text', ''),
                'language': detected_language,
                'segments': result.get('segments', []),
                'words': self._extract_words(result.get('segments', [])),
                'output_path': str(output_path)
            }
            
        except Exception as e:
            logger.error(f"Error transcribing audio: {str(e)}")
            raise
    
    @staticmethod
    def _extract_words(segments: List[dict]) -> List[dict]:
        """Extract words from segments with their timestamps."""
        words = []
        for segment in segments:
            for word_info in segment.get('words', []):
                words.append({
                    'word': word_info['word'].strip(),
                    'start': word_info['start'],
                    'end': word_info['end'],
                    'confidence': word_info.get('probability', 1.0)
                })
        return words
    
    def cleanup(self):
        """Clean up resources."""
        if self.model is not None:
            del self.model
            torch.cuda.empty_cache() if self.device == 'cuda' else None
            self.model = None
