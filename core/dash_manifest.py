"""
BOOB Player - DASH Manifest Reader

FFmpeg's DASH demuxer in the bundled libmpv freezes on seek and is slow to open. Instead,
an on-demand .mpd is read here and handed to mpv as an EDL (its own segment list format),
so mpv fetches and seeks the segments itself and only downloads the selected tracks.

Anything this does not cover (live, DRM, several periods, byte-range addressing) returns
None and the URL is left to FFmpeg.
"""

import re
import urllib.request
import xml.etree.ElementTree as ET
from typing import List, Optional, Tuple
from urllib.parse import urljoin, urlsplit

NS = "{urn:mpeg:dash:schema:mpd:2011}"
MAX_MANIFEST_BYTES = 16 * 1024 * 1024
MAX_SEGMENTS = 100_000  # per representation
CODEC_NAMES = {
    "ec-3": "Dolby Digital Plus", "ac-3": "Dolby Digital", "mp4a": "AAC", "opus": "Opus",
    "flac": "FLAC",
}


class _Unsupported(Exception):
    pass


def is_dash_url(uri: str) -> bool:
    parts = urlsplit(uri or "")
    return parts.scheme.lower() in ("http", "https") and parts.path.lower().endswith(".mpd")


def fetch_edl(url: str, timeout: float = 20.0) -> Optional[str]:
    """Download a manifest and convert it. Returns None on any failure; never raises."""
    try:
        request = urllib.request.Request(url, headers={"User-Agent": "libmpv"})
        with urllib.request.urlopen(request, timeout=timeout) as response:
            data = response.read(MAX_MANIFEST_BYTES + 1)
            final_url = response.geturl()
        if len(data) > MAX_MANIFEST_BYTES:
            return None
        return manifest_to_edl(data, final_url)
    except Exception as e:
        print(f"[DASH] Could not read manifest, leaving it to FFmpeg: {e}")
        return None


def manifest_to_edl(xml_data, manifest_url: str) -> Optional[str]:
    """Convert an on-demand, unencrypted MPD to an ``edl://`` source, or None if unsupported."""
    try:
        return _convert(ET.fromstring(xml_data), manifest_url)
    except (_Unsupported, ET.ParseError, ValueError, TypeError, ZeroDivisionError) as e:
        print(f"[DASH] Manifest not handled here, leaving it to FFmpeg: {e}")
        return None


def _seconds(duration: str) -> float:
    """ISO 8601 duration such as PT2H26M43.2S."""
    m = re.fullmatch(r"P(?:(\d+)D)?(?:T(?:(\d+)H)?(?:(\d+)M)?(?:([\d.]+)S)?)?", duration or "")
    if not m:
        return 0.0
    days, hours, minutes, seconds = (float(g or 0) for g in m.groups())
    return days * 86400 + hours * 3600 + minutes * 60 + seconds


def _quote(text: str) -> str:
    """EDL length-prefixed escaping, so URLs and titles cannot break out of their field."""
    if any(ord(c) < 32 for c in text):
        raise _Unsupported("control character in manifest value")
    return f"%{len(text.encode('utf-8'))}%{text}"


def _join(base: str, element) -> str:
    node = element.find(NS + "BaseURL")
    return urljoin(base, node.text.strip()) if node is not None and node.text else base


def _url(base: str, relative: str) -> str:
    url = urljoin(base, relative)
    # A remote manifest must not be able to point the player at local files or other protocols
    if urlsplit(url).scheme.lower() not in ("http", "https"):
        raise _Unsupported("segment address is not http(s)")
    return url


def _fill(template: str, values: dict) -> str:
    def replace(m):
        if m.group(1) is None:
            return "$"
        value = values.get(m.group(1))
        if value is None:
            raise _Unsupported(f"unknown template field {m.group(1)}")
        return (m.group(2) % int(value)) if m.group(2) else str(value)
    return re.sub(r"\$(?:(\w+)(%0\d+d)?)?\$", replace, template)


def _segment_template(*levels) -> Tuple[dict, Optional[ET.Element]]:
    """Merge SegmentTemplate attributes from AdaptationSet down to Representation."""
    attrs, timeline, found = {}, None, False
    for level in levels:
        node = level.find(NS + "SegmentTemplate")
        if node is None:
            continue
        found = True
        attrs.update(node.attrib)
        own = node.find(NS + "SegmentTimeline")
        timeline = own if own is not None else timeline
    if not found or "media" not in attrs:
        raise _Unsupported("only SegmentTemplate addressing is supported")
    return attrs, timeline


def _segments(attrs: dict, timeline, period_seconds: float) -> List[Tuple[int, int, float]]:
    """(number, start time in timescale units, length in seconds) for every segment."""
    scale = int(attrs.get("timescale", 1))
    number = int(attrs.get("startNumber", 1))
    end = int(attrs.get("presentationTimeOffset", 0)) + period_seconds * scale
    out: List[Tuple[int, int, float]] = []

    def add(time: int, length: int):
        nonlocal number
        if length <= 0 or len(out) >= MAX_SEGMENTS:
            raise _Unsupported("implausible segment list")
        out.append((number, time, length / scale))
        number += 1

    if timeline is not None:
        entries = timeline.findall(NS + "S")
        time = 0
        for i, entry in enumerate(entries):
            time = int(entry.get("t", time))
            length = int(entry.get("d", 0))
            repeat = int(entry.get("r", 0))
            if repeat < 0:  # repeat until the next entry, or the end of the period
                following = entries[i + 1].get("t") if i + 1 < len(entries) else None
                limit = int(following) if following is not None else end
                repeat = max(0, -int(-(limit - time) // max(1, length)) - 1)
            if repeat >= MAX_SEGMENTS:
                raise _Unsupported("implausible repeat count")
            for _ in range(repeat + 1):
                add(time, length)
                time += length
    else:
        length = int(attrs.get("duration", 0))
        if length <= 0 or period_seconds <= 0:
            raise _Unsupported("segment length unknown")
        time = 0
        total = period_seconds * scale
        while total - time > 0.001 * scale:
            add(time, length)
            time += length
    if not out:
        raise _Unsupported("no segments")
    return out


def _track(manifest_base: str, period_seconds: float, aset, rep, kind: str) -> dict:
    attrs, timeline = _segment_template(aset, rep)
    base = _join(_join(manifest_base, aset), rep)
    fields = {"RepresentationID": rep.get("id"), "Bandwidth": rep.get("bandwidth")}

    parts = ["!no_clip"]  # segments carry their own timestamps
    codec = (rep.get("codecs") or aset.get("codecs") or "").split(".")[0]
    bandwidth = int(rep.get("bandwidth", 0))
    height = int(rep.get("height") or aset.get("height") or 0)
    channels_node = rep.find(NS + "AudioChannelConfiguration")
    if channels_node is None:
        channels_node = aset.find(NS + "AudioChannelConfiguration")
    channels = channels_node.get("value", "") if channels_node is not None else ""

    if kind == "video":
        title = f"{height}p" if height else "Video"
    else:
        layout = {"1": "Mono", "2": "Stereo", "6": "5.1", "8": "7.1"}.get(channels, "")
        title = f"{CODEC_NAMES.get(codec, codec or 'Audio')} {layout}".strip()
    meta = f"!track_meta,title={_quote(title)},byterate={bandwidth // 8}"
    lang = aset.get("lang")
    if lang:
        meta += f",lang={_quote(lang)}"
    parts.append(meta)

    if attrs.get("initialization"):
        parts.append("!mp4_dash,init=" + _quote(_url(base, _fill(attrs["initialization"], fields))))
    else:
        parts.append("!mp4_dash")
    for number, time, length in _segments(attrs, timeline, period_seconds):
        address = _url(base, _fill(attrs["media"], dict(fields, Number=number, Time=time)))
        parts.append(f"{_quote(address)},length={length:.6f}")
    return {"kind": kind, "bandwidth": bandwidth, "height": height, "edl": ";".join(parts)}


def _convert(root, manifest_url: str) -> str:
    if root.tag != NS + "MPD":
        raise _Unsupported("not an MPD")
    if root.get("type", "static") != "static":
        raise _Unsupported("live stream")
    if next(root.iter(NS + "ContentProtection"), None) is not None:
        raise _Unsupported("protected (DRM) content")
    periods = root.findall(NS + "Period")
    if len(periods) != 1:
        raise _Unsupported("expected exactly one period")
    period = periods[0]
    if period.find(NS + "SegmentTemplate") is not None:
        raise _Unsupported("period-level SegmentTemplate")
    seconds = _seconds(period.get("duration") or root.get("mediaPresentationDuration"))
    base = _join(_join(manifest_url, root), period)

    video, audio = [], []
    for aset in period.findall(NS + "AdaptationSet"):
        group = []
        for rep in aset.findall(NS + "Representation"):
            mime = rep.get("mimeType") or aset.get("mimeType") or ""
            kind = aset.get("contentType") or mime.split("/")[0]
            if kind not in ("video", "audio"):
                continue  # subtitle and thumbnail sets
            if not mime.endswith("/mp4"):
                raise _Unsupported(f"{mime or 'unknown'} segments")
            group.append(_track(base, seconds, aset, rep, kind))
        # Best first within a set; sets keep the provider's order (its default audio first)
        group.sort(key=lambda t: t["bandwidth"], reverse=True)
        for track in group:
            (video if track["kind"] == "video" else audio).append(track)
    if not video and not audio:
        raise _Unsupported("no playable tracks")
    # mpv selects the first video track, so the highest quality goes first
    video.sort(key=lambda t: (t["height"], t["bandwidth"]), reverse=True)
    return "edl://" + ";!new_stream;".join(t["edl"] for t in video + audio)
