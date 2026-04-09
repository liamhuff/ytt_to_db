from youtube_transcript_api import YouTubeTranscriptApi, FetchedTranscript
from youtube_transcript_api.proxies import WebshareProxyConfig
import typing as T


def get_transcript_from_video_id(
    video_id: T.Union[int, str],
    proxy_username: str,
    proxy_password: str,
) -> FetchedTranscript:
    ytt_api = YouTubeTranscriptApi(
        proxy_config=WebshareProxyConfig(
            proxy_username=proxy_username,
            proxy_password=proxy_password,
        )
    )
    return ytt_api.fetch(str(video_id))
