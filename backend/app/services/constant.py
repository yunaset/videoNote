from app.downloaders.bilibili_downloader import BilibiliDownloader
from app.downloaders.douyin_smart import SmartDouyinDownloader
from app.downloaders.kuaishou_downloader import KuaiShouDownloader
from app.downloaders.local_downloader import LocalDownloader
from app.downloaders.youtube_downloader import YoutubeDownloader
from app.downloaders.xhs_downloader import XHSDownloader

# 使用智能抖音下载器，包含yt-dlp备用方案
smart_douyin = SmartDouyinDownloader()

SUPPORT_PLATFORM_MAP = {
    'youtube':YoutubeDownloader(),
    'bilibili':BilibiliDownloader(),
    'tiktok':smart_douyin,
    'kuaishou':KuaiShouDownloader(),
    'douyin':smart_douyin,
    'xiaohongshu':XHSDownloader(),
    'local':LocalDownloader()
}