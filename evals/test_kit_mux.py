"""Muxed music stays aligned when source containers have different time origins."""

import array
import json
import math
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest
import wave


FRAMES = Path(__file__).resolve().parents[1] / "skills/cinetic/kit/scripts/frames.mjs"
RATE = 48000


def probe(file):
    return json.loads(subprocess.check_output([
        "ffprobe", "-v", "error", "-show_streams", "-of", "json", str(file),
    ]))["streams"]


@unittest.skipUnless(shutil.which("node") and shutil.which("ffmpeg") and shutil.which("ffprobe"),
                     "requires Node and FFmpeg")
class MuxClock(unittest.TestCase):
    def test_source_time_origins(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            audio = root / "music.wav"
            samples = array.array("h", [0]) * (2 * RATE)
            for start, stop in ((.25, .45), (1.5, 1.7)):
                for i in range(round(start * RATE), round(stop * RATE)):
                    samples[i] = round(6000 * math.sin(2 * math.pi * 1000 * i / RATE))
            if sys.byteorder == "big":
                samples.byteswap()
            with wave.open(str(audio), "wb") as file:
                file.setparams((1, 2, RATE, len(samples), "NONE", "not compressed"))
                file.writeframes(samples.tobytes())
            music = {0: audio}
            for offset in (.7, -.5):
                target = root / f"music-{offset}.mka"
                subprocess.run([
                    "ffmpeg", "-nostdin", "-v", "error", "-n", "-i", str(audio),
                    "-c:a", "pcm_s16le", "-output_ts_offset", str(offset),
                    "-avoid_negative_ts", "disabled", str(target),
                ], check=True)
                self.assertAlmostEqual(float(probe(target)[0]["start_time"]), offset, places=3)
                music[offset] = target
            for offset, replace_track in ((0, False), (1, False), (1, True)):
                video = root / f"picture-{offset}-{replace_track}.mp4"
                subprocess.run([
                    "ffmpeg", "-nostdin", "-v", "error", "-n", "-f", "lavfi", "-i",
                    "testsrc2=size=100x100:rate=10:duration=2", "-c:v", "libx264",
                    "-threads:v", "1", "-output_ts_offset", str(offset), str(video),
                ], check=True)
                self.assertAlmostEqual(float(probe(video)[0]["start_time"]), offset, places=3)
                if replace_track:
                    with_old_audio = root / "earlier-audio.mp4"
                    subprocess.run([
                        "ffmpeg", "-nostdin", "-v", "error", "-n", "-copyts", "-i", str(video),
                        "-f", "lavfi", "-i", "anullsrc=r=48000:cl=mono:d=2", "-map", "0:v", "-map", "1:a",
                        "-c:v", "copy", "-c:a", "aac", str(with_old_audio),
                    ], check=True)
                    video = with_old_audio
                    self.assertEqual([float(t["start_time"]) for t in probe(video)], [1.0, 0.0])
                for audio_offset, recording in music.items():
                    with self.subTest(video_start=offset, audio_start=audio_offset, replace_track=replace_track):
                        output = root / f"mux-{offset}-{audio_offset}-{replace_track}.mp4"
                        subprocess.run([
                            "node", str(FRAMES), "mux", str(video), "--audio", str(recording),
                            "--out", str(output),
                        ], cwd=root, check=True, capture_output=True)
                        streams = probe(output)
                        picture = next(s for s in streams if s["codec_type"] == "video")
                        sound = next(s for s in streams if s["codec_type"] == "audio")
                        self.assertEqual(int(picture["nb_frames"]), 20)
                        self.assertAlmostEqual(float(picture["duration"]), 2, places=3)
                        pcm = array.array("f", subprocess.check_output([
                            "ffmpeg", "-nostdin", "-v", "error", "-i", str(output),
                            "-map", "0:a:0", "-ar", str(RATE), "-ac", "1", "-f", "f32le", "-",
                        ]))
                        if sys.byteorder == "big":
                            pcm.byteswap()
                        active = [i for i, sample in enumerate(pcm) if abs(sample) > .01]
                        starts = [i for j, i in enumerate(active)
                                  if not j or i - active[j - 1] > RATE / 10]
                        self.assertEqual(len(starts), 2, "both early and late musical contacts must survive")
                        delta = float(sound["start_time"]) - float(picture["start_time"])
                        for actual, expected in zip(starts, (.25, 1.5)):
                            self.assertAlmostEqual(actual / RATE + delta, expected, delta=.015)


if __name__ == "__main__":
    unittest.main()
