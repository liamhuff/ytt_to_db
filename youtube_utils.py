import typing as T
import scrapetube


def get_videoIDs_from_channel(channel_id: str) -> T.List[str]:
    videos = scrapetube.get_channel(channel_id)
    return [video["videoId"] for video in videos]
