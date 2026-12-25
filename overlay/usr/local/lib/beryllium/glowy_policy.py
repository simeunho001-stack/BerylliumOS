# SPDX-License-Identifier: MIT
"""Glowy Surfer policy definitions. No network or browser dependencies."""
import ipaddress
import json
import os
import re
import time
from dataclasses import dataclass
from pathlib import Path
from urllib.parse import urlsplit

SOCIAL = """instagram.com cdninstagram.com facebook.com fb.com fb.watch messenger.com
threads.net threads.com twitter.com x.com t.co twimg.com tiktok.com tiktokcdn.com
snapchat.com pinterest.com linkedin.com tumblr.com bsky.app bsky.social mastodon.social
discord.com discord.gg discordapp.com discordapp.net telegram.org t.me whatsapp.com
story.kakao.com open.kakao.com band.us weibo.com wechat.com
twitch.tv sooplive.co.kr chzzk.naver.com bereal.com vk.com""".split()
COMMUNITY = """reddit.com redd.it redditmedia.com redditstatic.com dcinside.com dcinside.co.kr
fmkorea.com instiz.net theqoo.net arca.live inven.co.kr ruliweb.com clien.net
ppomppu.co.kr todayhumor.co.kr dogdrip.net humoruniv.com mlbpark.donga.com
cafe.naver.com cafe.daum.net pann.nate.com ilbe.com bobaedream.co.kr quora.com
4chan.org 4channel.org blind.com teamblind.com everytime.kr orbi.kr etoland.co.kr
82cook.com slrclub.com coolenjoy.net quasarzone.com namu.live dmitory.com""".split()
AI = """chatgpt.com chat.com openai.com oaistatic.com oaiusercontent.com claude.ai
anthropic.com gemini.google.com bard.google.com aistudio.google.com notebooklm.google.com
copilot.microsoft.com copilot.com copilot.cloud.microsoft perplexity.ai poe.com grok.com x.ai
deepseek.com character.ai c.ai meta.ai mistral.ai huggingface.co you.com phind.com
wrtn.ai clova-x.naver.com clovax.naver.com cue.naver.com chat.qwen.ai qwenlm.ai
midjourney.com suno.com runwayml.com pi.ai kimi.com doubao.com genspark.ai
chat.z.ai zeta-ai.io huggingchat.com labs.google""".split()
YOUTUBE = """youtube.com youtube.co.kr youtu.be youtube-nocookie.com googlevideo.com
ytimg.com youtube.googleapis.com youtubei.googleapis.com youtubeeducation.com""".split()
DEFAULTS = {"kids_youtube":False, "kids_ai":False, "teen_block_ai":False, "block_downloads":False}
MODES = {"open","guided","kids","teen","kids13","kids14","kids16","teen18","teen19"}
ROOT = Path(os.getenv("XDG_CONFIG_HOME") or Path.home()/".config")/"tmibo"


def domain(text):
    if not isinstance(text,str) or not text or any(c.isspace() for c in text):
        raise ValueError("공백 없는 도메인을 입력하세요.")
    value = text.lower().rstrip(".").encode("idna").decode("ascii").rstrip(".")
    labels = value.split(".")
    if len(value)>253 or any(not re.fullmatch(r"[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?",s) for s in labels):
        raise ValueError("주소에서 도메인만 입력하세요. 예) example.org")
    if labels[-1].isdigit():
        return str(ipaddress.IPv4Address(value))
    return value


def station_policy(disabled=False, domains=()):
    if type(disabled) is not bool or not isinstance(domains,(list,tuple)) or len(domains)>100:
        raise ValueError("도메인은 최대 100개까지 입력할 수 있습니다.")
    return {"disabled":disabled, "domains":sorted({domain(s) for s in domains})}


def preferences(cfg):
    data = cfg.get("glowy",{})
    if not isinstance(data,dict) or any(k not in DEFAULTS or type(v) is not bool for k,v in data.items()):
        raise ValueError("초로미 설정을 확인하세요.")
    return {**DEFAULTS,**data}


@dataclass(frozen=True)
class Policy:
    mode: str
    disabled: bool
    groups: tuple
    block_downloads: bool = True

    def can_download(self,uri,page=None):
        if uri and uri.startswith("blob:"):
            if self.block_downloads or not page or self.reason(page) or self.reason(uri[5:]):
                return False
            source,blob = urlsplit(page),urlsplit(uri[5:])
            return ((source.scheme,source.netloc)==(blob.scheme,blob.netloc)
                    and bool(blob.path.strip("/")))
        return not self.block_downloads and not self.reason(uri)

    def reason(self, uri):
        if self.disabled:
            return "Orbit 스테이션에서 브라우저 사용을 일시 중지했습니다."
        try:
            u = urlsplit(uri)
            if u.scheme not in ("http","https") or not u.hostname or u.username is not None or "\\" in uri:
                raise ValueError
            _ = u.port
            host = str(ipaddress.IPv6Address(u.hostname)) if ":" in u.hostname else domain(u.hostname)
        except (ValueError,UnicodeError):
            return "올바른 HTTP 또는 HTTPS 주소가 필요합니다."
        for category,sites in self.groups:
            if any(host==site or host.endswith("."+site) for site in sites):
                return category+" 제한이 적용된 사이트입니다."
        return ""

    def rules(self):
        # Content blockers cover subframes, image, script and fetch requests as well.
        return [{"trigger":{"url-filter":r"^[a-z]+://([^/]*\.)?"+s.replace(".",r"\.")+r"\.*[:/]"},
                 "action":{"type":"block"}} for s in sorted({site for _,sites in self.groups for site in sites})]


def build(cfg,station=None):
    mode = cfg["mode"]
    if mode not in MODES:
        raise ValueError("알 수 없는 tmibo 모드")
    prefs = preferences(cfg)
    remote = station_policy(**(station if station is not None else {}))
    groups = []
    if remote["domains"]:
        groups.append(("Orbit 스테이션",tuple(remote["domains"])))
    if mode.startswith("kids"):
        groups += [("SNS",tuple(SOCIAL)),("커뮤니티",tuple(COMMUNITY))]
        if not prefs["kids_youtube"]:
            groups.append(("YouTube",tuple(YOUTUBE)))
        if not prefs["kids_ai"]:
            groups.append(("AI",tuple(AI)))
    if mode.startswith("teen") and prefs["teen_block_ai"]:
        groups.append(("AI",tuple(AI)))
    block_downloads = (prefs["block_downloads"] or mode not in ("open", "guided")
                       or remote["disabled"] or bool(remote["domains"]))
    return Policy(mode,remote["disabled"],tuple(groups),block_downloads)


def load(root=None):
    root = root or ROOT
    try:
        cfg = json.loads((root/"settings.json").read_text())
    except FileNotFoundError:
        cfg = {"mode":"open"}
    # Merge simultaneous sessions. One room cannot relax another room's settings.
    blocked = set()
    disabled = False
    for f in root.glob("glowy-room-*.json"):
        try:
            data = json.loads(f.read_text())
        except FileNotFoundError:
            continue
        if 0 < data["until"]-time.monotonic() <= 12:
            active = station_policy(**data["policy"])
            disabled |= active["disabled"]
            blocked.update(active["domains"])
    try:
        lease = json.loads((root/"station.json").read_text())
    except FileNotFoundError:
        lease = None
    if lease and 0 < lease["until"]-time.monotonic() <= 12:
        if lease.get("guided") or lease.get("limited"):
            cfg = {**cfg, "glowy":{**preferences(cfg),"block_downloads":True}}
    return build(cfg,station_policy(disabled,sorted(blocked)))
