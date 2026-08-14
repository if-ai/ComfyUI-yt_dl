import os
import time
from typing import Tuple

try:
    import folder_paths
except Exception:
    folder_paths = None


def _log(message: str) -> None:
    # ComfyUI's stdout can be a closed pipe (detached launcher); never let a
    # log line abort a download.
    try:
        print(message)
    except (BrokenPipeError, OSError, ValueError):
        pass


class _YtDlpLogger:
    # Routes yt-dlp's own output through _log instead of stdout, and keeps
    # warnings so the node can react to them (e.g. the SABR experiment).
    def __init__(self):
        self.warnings = []

    def debug(self, msg):
        if not str(msg).startswith("[debug] "):
            _log(msg)

    def info(self, msg):
        _log(msg)

    def warning(self, msg):
        self.warnings.append(str(msg))
        _log(msg)

    def error(self, msg):
        _log(msg)


class YouTubeDownloader:
    DEFAULT_SUBTITLE_LANGS = "original,en"

    def __init__(self):
        pass

    @classmethod
    def INPUT_TYPES(s):
        return {
            "required": {
                "url": ("STRING", {"default": "", "multiline": False}),
                "mode": (["video", "audio", "subtitles"], {"default": "video"}),
                "quality": (["highest", "144p", "360p", "720p"], {"default": "highest"}),
            },
            "optional": {
                "subtitle_langs": ("STRING", {"default": s.DEFAULT_SUBTITLE_LANGS}),
            },
        }

    RETURN_TYPES = ("STRING",)
    RETURN_NAMES = ("file_path",)
    FUNCTION = "download"
    CATEGORY = "YouTube"

    @staticmethod
    def _get_output_dir() -> str:
        base_output = None
        if folder_paths and hasattr(folder_paths, "get_output_directory"):
            base_output = folder_paths.get_output_directory()
        elif folder_paths and hasattr(folder_paths, "get_temp_directory"):
            base_output = folder_paths.get_temp_directory()
        else:
            base_output = os.path.abspath(os.path.join(os.getcwd(), "output"))
        yt_dir = os.path.join(base_output, "yt_dl")
        os.makedirs(yt_dir, exist_ok=True)
        return yt_dir

    @staticmethod
    def _parse_subtitle_langs(value: str):
        langs = []
        for lang in (value or "").split(","):
            lang = lang.strip()
            if lang:
                langs.append(lang)
        if not langs:
            default = [
                lang.strip()
                for lang in YouTubeDownloader.DEFAULT_SUBTITLE_LANGS.split(",")
                if lang.strip()
            ]
            return default or ["original"]
        if len(langs) == 1 and langs[0].lower() == "all":
            return ["all"]
        return langs

    def download(self, url: str, mode: str = "video", quality: str = "highest", subtitle_langs: str = None) -> Tuple[str]:
        import yt_dlp

        output_dir = self._get_output_dir()

        def detect_site(u: str) -> str:
            u = (u or "").lower()
            if "twitter.com" in u or "x.com" in u:
                return "twitter"
            if "youtube.com" in u or "youtu.be" in u:
                return "youtube"
            return "generic"

        site = detect_site(url)

        # Choose format string based on site and mode
        format_string = None
        if site == "youtube":
            if mode == "video":
                if quality == "highest":
                    format_string = "bestvideo[ext=mp4]+bestaudio[ext=m4a]/best[ext=mp4]/best"
                else:
                    # quality arrives as "360p"; the height filter needs a bare number
                    # and must constrain every alternative, not just the last one.
                    h = quality.rstrip("p")
                    format_string = (
                        f"bestvideo[ext=mp4][height<={h}]+bestaudio[ext=m4a]"
                        f"/best[ext=mp4][height<={h}]"
                        f"/best[height<={h}]"
                    )
            elif mode == "audio":
                format_string = "bestaudio[ext=m4a]/best[ext=m4a]"
        elif site == "twitter":
            if mode == "subtitles":
                # Subtitles generally not available for Twitter; fall back to best video
                _log("[yt_dl] Subtitles not supported for Twitter URLs; downloading best video instead.")
                mode = "video"
            if mode == "video":
                # Prefer a direct MP4 if available
                format_string = "best[ext=mp4]/best"
            elif mode == "audio":
                format_string = "bestaudio[ext=m4a]/bestaudio/best"
        else:
            # Generic best as a fallback
            format_string = "best"

        outtmpl = os.path.join(output_dir, "%(title)s.%(ext)s")
        languages = self._parse_subtitle_langs(subtitle_langs or self.DEFAULT_SUBTITLE_LANGS)
        if languages == ["all"]:
            _log("[yt_dl] Warning: requesting subtitles for all languages. This may be slow or trigger rate limiting.")

        ydl_opts = {
            "format": format_string or "best",
            "outtmpl": outtmpl,
            "writethumbnail": True,
            "noplaylist": True,
            "merge_output_format": "mp4",
            "quiet": False,
            "logger": _YtDlpLogger(),
            "noprogress": True,
            # No http_headers override: yt-dlp sends a User-Agent matching whichever
            # player client it impersonates. Forcing a fixed browser UA makes YouTube
            # refuse the player response ("Failed to extract any player response").
            # Add retry options
            "retries": 10,
            "fragment_retries": 10,
            "skip_unavailable_fragments": False,
            # No extractor_args by default: pinning player_client and skipping the
            # webpage/configs hides the adaptive formats, which caps downloads at
            # 360p. The 403 handler below sets them only as a fallback.
            # Add sleep requests to avoid rate limiting
            "sleep_interval_requests": 1,
            "sleep_interval": 1,
            # Add cookie support
            "cookiefile": None,  # Will be set if cookies file exists
        }

        # Check if cookies file exists in the output directory
        cookies_file = os.path.join(output_dir, "cookies.txt")
        if os.path.exists(cookies_file):
            ydl_opts["cookiefile"] = cookies_file

        subtitle_options = None
        if languages:
            subtitle_options = {
                "writesubtitles": True,
                "writeautomaticsub": True,
                "subtitlesformat": "srt",
                "subtitleslangs": languages,
            }

        if mode == "video" and subtitle_options:
            # Always try to pull down subtitle tracks alongside the video
            ydl_opts.update(subtitle_options)

        if mode == "subtitles" and site == "youtube" and subtitle_options:
            ydl_opts.update({
                "skip_download": True,
                **subtitle_options,
            })

        paths = []
        heights = []

        class CaptureHook(yt_dlp.postprocessor.common.PostProcessor):
            def run(self, information):
                filepath = information.get("filepath") or information.get("requested_downloads", [{}])[0].get("filepath")
                if filepath:
                    paths.append(filepath)
                if information.get("height"):
                    heights.append(information["height"])
                return [], information

        def run_download(opts):
            with yt_dlp.YoutubeDL(opts) as ydl:
                try:
                    ydl.add_post_processor(CaptureHook(ydl))
                except Exception:
                    pass
                ydl.download([url])

        subtitle_retry_used = False
        player_client_retry_used = False

        # YouTube sometimes puts a session in its SABR-only streaming experiment
        # (yt-dlp #12482): adaptive formats come back without URLs and only
        # progressive <=360p remains. It is per-session, so a fresh attempt
        # usually recovers full quality. Detect it via yt-dlp's warning and the
        # resulting height, and retry a bounded number of times.
        sabr_retries_left = 2
        want_height = None if quality == "highest" else int(quality.rstrip("p"))

        while True:
            logger = _YtDlpLogger()
            ydl_opts["logger"] = logger
            try:
                run_download(ydl_opts)
            except yt_dlp.utils.DownloadError as e:
                error_msg = str(e)
                if "HTTP Error 403" in error_msg and not player_client_retry_used:
                    _log("[yt_dl] HTTP 403 error: YouTube is blocking the request. Trying alternative methods...")
                    extractor_args = ydl_opts.setdefault("extractor_args", {})
                    youtube_args = dict(extractor_args.get("youtube") or {})
                    youtube_args["player_client"] = ["android", "web"]
                    extractor_args["youtube"] = youtube_args
                    ydl_opts["extractor_args"] = extractor_args
                    player_client_retry_used = True
                    continue
                if (
                    "Unable to download video subtitles" in error_msg
                    and subtitle_options
                    and mode == "video"
                    and not subtitle_retry_used
                ):
                    _log(f"[yt_dl] Subtitle download failed ({error_msg}). Retrying without subtitles...")
                    for key in ("writesubtitles", "writeautomaticsub", "subtitleslangs", "subtitlesformat"):
                        ydl_opts.pop(key, None)
                    subtitle_options = None
                    subtitle_retry_used = True
                    continue

                _log(f"[yt_dl] Download error: {error_msg}")
                raise
            except Exception as e:
                _log(f"[yt_dl] Unexpected error during download: {str(e)}")
                raise

            got_height = max(heights, default=None)
            sabr_hit = any("SABR" in w for w in logger.warnings)
            degraded = (
                mode == "video"
                and sabr_hit
                and sabr_retries_left > 0
                and (got_height is None or got_height <= 360)
                and (want_height is None or want_height > 360)
            )
            if degraded:
                sabr_retries_left -= 1
                _log(f"[yt_dl] YouTube SABR experiment limited this session to {got_height or '<=360'}p; retrying with a fresh session...")
                for p in paths:
                    try:
                        os.remove(p)
                    except OSError:
                        pass
                paths.clear()
                heights.clear()
                time.sleep(2)
                continue
            break

        file_path = paths[-1] if paths else ""
        return (file_path or "",)


NODE_CLASS_MAPPINGS = {
    "YouTubeDownloader": YouTubeDownloader,
}

NODE_DISPLAY_NAME_MAPPINGS = {
    "YouTubeDownloader": "YouTube Download",
}

