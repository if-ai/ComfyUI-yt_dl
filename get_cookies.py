#!/usr/bin/env python3
"""
Helper script to extract cookies from browser for YouTube downloads.
This can help with HTTP 403 errors when YouTube blocks anonymous requests.
"""

import os
import sys
import subprocess
from pathlib import Path

def get_browser_cookies():
    """Try to extract cookies from various browsers."""
    output_dir = Path(__file__).parent / "output" / "yt_dl"
    output_dir.mkdir(parents=True, exist_ok=True)
    cookies_file = output_dir / "cookies.txt"
    
    browsers = [
        ("chrome", ["--chrome"]),
        ("firefox", ["--firefox"]),
        ("safari", ["--safari"]),
        ("edge", ["--edge"]),
    ]
    
    for browser_name, args in browsers:
        try:
            print(f"Trying to extract cookies from {browser_name}...")
            result = subprocess.run([
                "yt-dlp", 
                *args,
                "--cookies", str(cookies_file),
                "--no-download",
                "https://www.youtube.com"
            ], capture_output=True, text=True, timeout=30)
            
            if result.returncode == 0 and cookies_file.exists():
                print(f"✓ Successfully extracted cookies from {browser_name}")
                print(f"✓ Cookies saved to: {cookies_file}")
                return str(cookies_file)
            else:
                print(f"✗ Failed to extract cookies from {browser_name}")
                
        except subprocess.TimeoutExpired:
            print(f"✗ Timeout extracting cookies from {browser_name}")
        except FileNotFoundError:
            print(f"✗ yt-dlp not found in PATH")
            return None
        except Exception as e:
            print(f"✗ Error extracting cookies from {browser_name}: {e}")
    
    print("\n❌ Could not extract cookies from any browser.")
    print("\nAlternative methods:")
    print("1. Install a browser extension to export cookies:")
    print("   - Chrome: 'Get cookies.txt LOCALLY'")
    print("   - Firefox: 'Export Cookies'")
    print("2. Manually export cookies from YouTube.com")
    print("3. Save the exported cookies to:", cookies_file)
    print("\nNote: Cookies are optional - the downloader will work without them,")
    print("but they may help with certain blocked videos.")
    
    return None

if __name__ == "__main__":
    print("YouTube Cookies Extractor for ComfyUI-yt_dl")
    print("=" * 50)
    get_browser_cookies()