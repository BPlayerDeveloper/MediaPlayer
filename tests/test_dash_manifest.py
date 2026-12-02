"""Reading on-demand DASH manifests into mpv's segment list format."""

import unittest

from core.dash_manifest import is_dash_url, manifest_to_edl

URL = "https://cdn.example.test/v/1/stream.mpd"


def mpd(sets: str, root_attrs: str = 'type="static" mediaPresentationDuration="PT25S"') -> str:
    return (f'<MPD xmlns="urn:mpeg:dash:schema:mpd:2011" {root_attrs}>'
            f'<Period>{sets}</Period></MPD>')


def rep(height, bandwidth, folder):
    return (f'<Representation id="{folder}" height="{height}" bandwidth="{bandwidth}" codecs="avc1.4d401f">'
            f'<SegmentTemplate timescale="1000" initialization="{folder}/init.mp4" media="{folder}/s_$Number$.m4s">'
            f'<SegmentTimeline><S t="0" d="10000" r="1"/><S d="5000"/></SegmentTimeline>'
            f'</SegmentTemplate></Representation>')


VIDEO = f'<AdaptationSet contentType="video" mimeType="video/mp4">{rep(360, 500000, "360")}{rep(1080, 4000000, "1080")}</AdaptationSet>'
AUDIO = ('<AdaptationSet contentType="audio" mimeType="audio/mp4" lang="hi">'
         '<SegmentTemplate timescale="48000" duration="480000" startNumber="0" '
         'initialization="$RepresentationID$/init.mp4" media="$RepresentationID$/$Number%03d$.m4s"/>'
         '<Representation id="a1" bandwidth="192000" codecs="ec-3">'
         '<AudioChannelConfiguration schemeIdUri="x" value="6"/></Representation></AdaptationSet>')


class TestDashManifest(unittest.TestCase):
    def test_url_detection(self):
        self.assertTrue(is_dash_url(URL))
        self.assertTrue(is_dash_url("HTTP://x.test/A.MPD?token=1"))
        for uri in ("https://x.test/a.m3u8", "https://x.test/a.mp4?n=b.mpd", r"C:\v\a.mpd", ""):
            self.assertFalse(is_dash_url(uri), uri)

    def test_tracks_segments_and_order(self):
        edl = manifest_to_edl(mpd(AUDIO + VIDEO), URL)
        self.assertTrue(edl.startswith("edl://!no_clip;"))
        tracks = edl[len("edl://"):].split(";!new_stream;")
        self.assertEqual(len(tracks), 3)
        # best video first (mpv picks the first), then audio
        self.assertIn("title=%5%1080p", tracks[0])
        self.assertIn("title=%4%360p", tracks[1])
        self.assertIn("title=%22%Dolby Digital Plus 5.1", tracks[2])
        self.assertIn("lang=%2%hi", tracks[2])
        self.assertIn("https://cdn.example.test/v/1/1080/s_3.m4s,length=5.000000", tracks[0])
        # fixed-duration template: 25 s of 10 s segments, zero-padded numbers from startNumber
        for name in ("a1/000.m4s", "a1/001.m4s", "a1/002.m4s"):
            self.assertIn(name, tracks[2])
        self.assertNotIn("a1/003.m4s", tracks[2])
        # delayed opening makes mpv double timestamps on seek with these segments
        self.assertNotIn("!delay_open", edl)

    def test_url_escaping_counts_bytes(self):
        edl = manifest_to_edl(mpd(VIDEO.replace("1080/s_", "1080/é;,_")), URL)
        address = "https://cdn.example.test/v/1/1080/é;,_1.m4s"
        self.assertIn(f"%{len(address.encode())}%{address},length=", edl)

    def test_unsupported_manifests_are_left_alone(self):
        cases = {
            "live": mpd(VIDEO, 'type="dynamic"'),
            "drm": mpd(VIDEO.replace("<Representation", "<ContentProtection/><Representation", 1)),
            "local file": mpd(VIDEO.replace('media="360/', 'media="file:///C:/secret/')),
            "two periods": mpd(VIDEO).replace("</MPD>", "<Period/></MPD>"),
            "webm": mpd(VIDEO.replace("video/mp4", "video/webm")),
            "huge repeat": mpd(VIDEO.replace('r="1"', 'r="999999999"')),
            "not xml": "<html>nope",
        }
        for name, text in cases.items():
            self.assertIsNone(manifest_to_edl(text, URL), name)


if __name__ == "__main__":
    unittest.main()
