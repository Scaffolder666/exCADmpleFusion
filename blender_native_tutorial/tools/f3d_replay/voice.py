"""The teacher's voice for the Studio: one line of text in, one MP3 out (its length in 4 bytes, then the bytes; length 0: failed).
Piper (free, no AI service) with the LJ Speech voice (public domain). server.py keeps one of these running.
  python voice.py VOICE.onnx"""
import struct
import sys

import lameenc
from piper_tts import PiperVoice, SynthesisConfig

PACE = SynthesisConfig(length_scale=1.1)       # a calm pace


def mp3(voice, text):
    pcm = b"".join(c.audio_int16_bytes for c in voice.synthesize(text, PACE))
    enc = lameenc.Encoder()
    enc.set_bit_rate(48)
    enc.set_in_sample_rate(voice.config.sample_rate)
    enc.set_channels(1)
    enc.silence()
    return bytes(enc.encode(pcm) + enc.flush())


if __name__ == "__main__":
    speaker = PiperVoice.load(sys.argv[1])
    for line in sys.stdin.buffer:
        try:
            out = mp3(speaker, line.decode("utf-8").strip())
        except Exception as e:
            print("[voice] %s" % e, file=sys.stderr, flush=True)
            out = b""
        sys.stdout.buffer.write(struct.pack(">I", len(out)) + out)
        sys.stdout.buffer.flush()
