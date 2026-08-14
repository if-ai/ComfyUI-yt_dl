#!/usr/bin/env python3
"""
Test script to verify the YouTube download fix works.
This tests the same URL that was failing in the original error.
"""

import os
import sys
from pathlib import Path

# Add ComfyUI directory to Python path to access folder_paths
# (this file lives in ComfyUI/custom_nodes/ComfyUI-yt_dl/)
_here = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(os.path.dirname(_here)))
sys.path.insert(0, _here)

from YouTubeDL import YouTubeDownloader

def test_youtube_download():
    """Test the problematic YouTube URL from the error log."""
    
    # The URL that was failing in the original error
    test_url = "https://www.youtube.com/watch?v=UpqUHjSlUvU"
    
    print("Testing YouTube download fix...")
    print(f"URL: {test_url}")
    print("-" * 50)
    
    try:
        # Create the downloader instance
        downloader = YouTubeDownloader()
        
        # Test video download with highest quality
        print("Testing video download (highest quality)...")
        result = downloader.download(test_url, mode="video", quality="highest")
        
        if result and result[0]:
            file_path = result[0]
            print(f"✓ SUCCESS: Downloaded to {file_path}")
            
            # Check if file exists and get size
            if os.path.exists(file_path):
                file_size = os.path.getsize(file_path)
                print(f"✓ File size: {file_size:,} bytes ({file_size / (1024*1024):.1f} MB)")
            else:
                print("⚠ Warning: File path returned but file not found")
                
        else:
            print("✗ FAILED: No file path returned")
            return False
            
    except Exception as e:
        print(f"✗ FAILED: Exception occurred: {type(e).__name__}: {e}")
        return False
    
    print("-" * 50)
    print("✓ Test completed successfully!")
    return True

if __name__ == "__main__":
    success = test_youtube_download()
    sys.exit(0 if success else 1)