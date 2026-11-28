"""Write categorical surface tiles on the NordicCiv terrain grid."""
import struct
import gzip

import numpy as np

from d05_landcover import digest

SPAN_KM = 3.84
STEP_M = 10
SAMPLES = round(SPAN_KM * 1000 / STEP_M)


def encode_raster(data):
    if data.shape != (SAMPLES, SAMPLES) or data.dtype != np.uint8:
        raise ValueError("Expected a 384 by 384 uint8 surface tile")
    flat = np.ascontiguousarray(data).ravel()
    breaks = np.flatnonzero(flat[1:] != flat[:-1]) + 1
    payload = bytearray()
    start = 0
    for end in (*breaks, flat.size):
        while start < end:
            count = min(int(end) - start, 65535)
            payload.extend(struct.pack("<HB", count, flat[start]))
            start += count
    return payload


def write_tile(directory, tag, x, y, data, lines=(), compress=False):
    raster = encode_raster(data)
    payload = bytearray(struct.pack("<4sI", tag, len(raster)))
    payload.extend(raster)
    for coords in lines:
        payload.extend(struct.pack("<H", len(coords)))
        payload.extend(coords.astype("<u2").tobytes())
    path = directory / f"{x}-{y}.bin"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(gzip.compress(payload, mtime=0) if compress else payload)
    sha = digest(path)
    final = path.with_name(f"{x}-{y}-{sha[:12]}.bin")
    path.replace(final)
    return dict(level=0, x=x, y=y, key=f"0-{x}-{y}", path=f"tiles/{final.name}", bytes=final.stat().st_size, sha256=sha)
