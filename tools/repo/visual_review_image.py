"""Pure-stdlib PNG decoding/encoding, squint-test blur, and pixel metrics (Task P12)."""

from __future__ import annotations

import colorsys
import struct
import zlib
from dataclasses import dataclass
from pathlib import Path

PNG_SIGNATURE = b"\x89PNG\r\n\x1a\n"
MAX_SQUINT_WIDTH = 240
SQUINT_BLUR_RADIUS = 6
SATURATED_MIN_S = 0.45
SATURATED_MIN_V = 0.25


@dataclass(frozen=True)
class RGBImage:
    """Immutable 8-bit RGB raster decoded from a PNG screenshot."""

    width: int
    height: int
    pixels: bytes  # length == width * height * 3


@dataclass(frozen=True)
class SquintMetrics:
    """Pixel-level metrics extracted from a screenshot and its squint-blurred copy."""

    width: int
    height: int
    squint_width: int
    squint_height: int
    mean_luminance: float
    background_saturation_ratio: float
    canvas_saturation_ratio: float
    squint_contrast_range: float
    distinct_luminance_bands: int
    squint_identifiable: bool

    def to_dict(self) -> dict[str, int | float | bool]:
        return {
            "width": self.width,
            "height": self.height,
            "squint_width": self.squint_width,
            "squint_height": self.squint_height,
            "mean_luminance": round(self.mean_luminance, 4),
            "background_saturation_ratio": round(self.background_saturation_ratio, 4),
            "canvas_saturation_ratio": round(self.canvas_saturation_ratio, 4),
            "squint_contrast_range": round(self.squint_contrast_range, 4),
            "distinct_luminance_bands": self.distinct_luminance_bands,
            "squint_identifiable": self.squint_identifiable,
        }


def _paeth(a: int, b: int, c: int) -> int:
    p = a + b - c
    pa = abs(p - a)
    pb = abs(p - b)
    pc = abs(p - c)
    if pa <= pb and pa <= pc:
        return a
    return b if pb <= pc else c


def _unfilter_scanlines(raw: bytes, width: int, height: int, bpp: int) -> bytearray:
    stride = width * bpp
    expected = height * (stride + 1)
    if len(raw) < expected:
        raise ValueError(f"Truncated PNG image data: expected {expected} bytes, got {len(raw)}")
    out = bytearray(height * stride)
    prev = bytearray(stride)
    pos = 0
    for row in range(height):
        ftype = raw[pos]
        pos += 1
        cur = bytearray(raw[pos : pos + stride])
        pos += stride
        if ftype == 1:
            for i in range(bpp, stride):
                cur[i] = (cur[i] + cur[i - bpp]) & 0xFF
        elif ftype == 2:
            for i in range(stride):
                cur[i] = (cur[i] + prev[i]) & 0xFF
        elif ftype == 3:
            for i in range(stride):
                left = cur[i - bpp] if i >= bpp else 0
                cur[i] = (cur[i] + ((left + prev[i]) >> 1)) & 0xFF
        elif ftype == 4:
            for i in range(stride):
                left = cur[i - bpp] if i >= bpp else 0
                up_left = prev[i - bpp] if i >= bpp else 0
                cur[i] = (cur[i] + _paeth(left, prev[i], up_left)) & 0xFF
        elif ftype != 0:
            raise ValueError(f"Unsupported PNG scanline filter type: {ftype}")
        out[row * stride : (row + 1) * stride] = cur
        prev = cur
    return out


def _convert_to_rgb(
    unfiltered: bytearray,
    width: int,
    height: int,
    color_type: int,
    palette: bytes,
) -> bytes:
    if color_type == 2:
        return bytes(unfiltered)
    rgb = bytearray(width * height * 3)
    if color_type == 6:
        for i in range(width * height):
            src = i * 4
            dst = i * 3
            alpha = unfiltered[src + 3]
            if alpha == 255:
                rgb[dst] = unfiltered[src]
                rgb[dst + 1] = unfiltered[src + 1]
                rgb[dst + 2] = unfiltered[src + 2]
            else:
                inv = 255 - alpha
                rgb[dst] = (unfiltered[src] * alpha + 255 * inv) // 255
                rgb[dst + 1] = (unfiltered[src + 1] * alpha + 255 * inv) // 255
                rgb[dst + 2] = (unfiltered[src + 2] * alpha + 255 * inv) // 255
        return bytes(rgb)
    if color_type == 0:
        for i, gray in enumerate(unfiltered):
            dst = i * 3
            rgb[dst] = rgb[dst + 1] = rgb[dst + 2] = gray
        return bytes(rgb)
    if color_type == 4:
        for i in range(width * height):
            gray = unfiltered[i * 2]
            dst = i * 3
            rgb[dst] = rgb[dst + 1] = rgb[dst + 2] = gray
        return bytes(rgb)
    if color_type == 3:
        if len(palette) < 3:
            raise ValueError("Indexed PNG missing PLTE palette chunk")
        for i, idx in enumerate(unfiltered):
            p_off = idx * 3
            dst = i * 3
            rgb[dst : dst + 3] = palette[p_off : p_off + 3]
        return bytes(rgb)
    raise ValueError(f"Unsupported PNG color type: {color_type}")


def decode_png_rgb(path: Path) -> RGBImage:
    """Decode an 8-bit non-interlaced PNG file into an immutable RGBImage."""
    data = path.read_bytes()
    if not data.startswith(PNG_SIGNATURE):
        raise ValueError(f"{path.name} is not a valid PNG file")
    offset = len(PNG_SIGNATURE)
    width = height = bit_depth = color_type = interlace = 0
    palette = b""
    idat_parts: list[bytes] = []
    while offset + 8 <= len(data):
        length, chunk_type = struct.unpack(">I4s", data[offset : offset + 8])
        offset += 8
        if offset + length + 4 > len(data):
            raise ValueError(f"Truncated PNG chunk {chunk_type!r} in {path.name}")
        chunk_data = data[offset : offset + length]
        offset += length + 4
        if chunk_type == b"IHDR":
            if len(chunk_data) != 13:
                raise ValueError(f"Invalid PNG IHDR chunk length ({len(chunk_data)}) in {path.name}")
            width, height, bit_depth, color_type, _, _, interlace = struct.unpack(">IIBBBBB", chunk_data)
        elif chunk_type == b"PLTE":
            palette = chunk_data
        elif chunk_type == b"IDAT":
            idat_parts.append(chunk_data)
        elif chunk_type == b"IEND":
            break
    if width <= 0 or height <= 0:
        raise ValueError(f"Invalid PNG dimensions in {path.name}: {width}x{height}")
    if bit_depth != 8 or interlace != 0:
        raise ValueError(f"Unsupported PNG format in {path.name} (bit_depth={bit_depth}, interlace={interlace})")
    bpp_map = {0: 1, 2: 3, 3: 1, 4: 2, 6: 4}
    if color_type not in bpp_map:
        raise ValueError(f"Unsupported PNG color type {color_type} in {path.name}")
    raw = zlib.decompress(b"".join(idat_parts))
    unfiltered = _unfilter_scanlines(raw, width, height, bpp_map[color_type])
    pixels = _convert_to_rgb(unfiltered, width, height, color_type, palette)
    return RGBImage(width=width, height=height, pixels=pixels)


def _png_chunk(chunk_type: bytes, payload: bytes) -> bytes:
    crc = zlib.crc32(chunk_type + payload) & 0xFFFFFFFF
    return struct.pack(">I", len(payload)) + chunk_type + payload + struct.pack(">I", crc)


def encode_png_rgb(image: RGBImage, path: Path) -> None:
    """Write an RGBImage as a valid 8-bit RGB PNG file."""
    stride = image.width * 3
    raw = bytearray(image.height * (stride + 1))
    for row in range(image.height):
        dst = row * (stride + 1)
        src = row * stride
        raw[dst] = 0
        raw[dst + 1 : dst + 1 + stride] = image.pixels[src : src + stride]
    ihdr = struct.pack(">IIBBBBB", image.width, image.height, 8, 2, 0, 0, 0)
    compressed = zlib.compress(bytes(raw), level=6)
    png_bytes = PNG_SIGNATURE + _png_chunk(b"IHDR", ihdr) + _png_chunk(b"IDAT", compressed) + _png_chunk(b"IEND", b"")
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(png_bytes)


def downsample_rgb(image: RGBImage) -> RGBImage:
    """Downsample an RGBImage via nearest-cell sampling to MAX_SQUINT_WIDTH."""
    if image.width <= MAX_SQUINT_WIDTH:
        return image
    scale = image.width / MAX_SQUINT_WIDTH
    dst_w = MAX_SQUINT_WIDTH
    dst_h = max(1, round(image.height / scale))
    out = bytearray(dst_w * dst_h * 3)
    for y in range(dst_h):
        sy = min(image.height - 1, int(y * scale))
        row_off = sy * image.width * 3
        for x in range(dst_w):
            sx = min(image.width - 1, int(x * scale))
            src = row_off + sx * 3
            dst = (y * dst_w + x) * 3
            out[dst : dst + 3] = image.pixels[src : src + 3]
    return RGBImage(width=dst_w, height=dst_h, pixels=bytes(out))


def _box_blur_pass(src: bytearray, width: int, height: int, radius: int) -> bytearray:
    if radius <= 0 or width < 2 or height < 2:
        return bytearray(src)
    horiz = bytearray(len(src))
    for y in range(height):
        row_off = y * width * 3
        for c in range(3):
            acc = sum(src[row_off + min(width - 1, max(0, x)) * 3 + c] for x in range(-radius, radius + 1))
            span = 2 * radius + 1
            for x in range(width):
                horiz[row_off + x * 3 + c] = acc // span
                rem_x = max(0, x - radius)
                add_x = min(width - 1, x + radius + 1)
                acc += src[row_off + add_x * 3 + c] - src[row_off + rem_x * 3 + c]
    out = bytearray(len(src))
    for x in range(width):
        for c in range(3):
            acc = sum(horiz[min(height - 1, max(0, y)) * width * 3 + x * 3 + c] for y in range(-radius, radius + 1))
            span = 2 * radius + 1
            for y in range(height):
                out[y * width * 3 + x * 3 + c] = acc // span
                rem_y = max(0, y - radius)
                add_y = min(height - 1, y + radius + 1)
                acc += horiz[add_y * width * 3 + x * 3 + c] - horiz[rem_y * width * 3 + x * 3 + c]
    return out


def blur_rgb_squint(image: RGBImage) -> RGBImage:
    """Apply a 3-pass separable box blur approximating a Gaussian blur for the squint test."""
    effective_r = max(1, min(SQUINT_BLUR_RADIUS, min(image.width, image.height) // 4))
    buf = bytearray(image.pixels)
    for _ in range(3):
        buf = _box_blur_pass(buf, image.width, image.height, effective_r)
    return RGBImage(width=image.width, height=image.height, pixels=bytes(buf))


def is_saturated_rgb(r: float, g: float, b: float) -> bool:
    """Return True when normalized [0, 1] RGB exceeds the saturated color threshold."""
    _, sat, val = colorsys.rgb_to_hsv(max(0.0, min(1.0, r)), max(0.0, min(1.0, g)), max(0.0, min(1.0, b)))
    return sat >= SATURATED_MIN_S and val >= SATURATED_MIN_V


def _relative_luminance(r: int, g: int, b: int) -> float:
    return (0.2126 * r + 0.7152 * g + 0.0722 * b) / 255.0


def generate_squint_copy_and_metrics(src_png: Path, dst_squint_png: Path) -> SquintMetrics:
    """Generate a blurred squint-test PNG copy and compute objective visual metrics."""
    img = decode_png_rgb(src_png)
    working = downsample_rgb(img)
    squint = blur_rgb_squint(working)
    encode_png_rgb(squint, dst_squint_png)

    total = working.width * working.height
    sat_total = 0
    bg_total = 0
    bg_sat = 0
    lum_sum = 0.0
    margin_x = max(1, working.width // 8)
    margin_y = max(1, working.height // 8)

    px = working.pixels
    for y in range(working.height):
        is_border_y = y < margin_y or y >= working.height - margin_y
        for x in range(working.width):
            off = (y * working.width + x) * 3
            r, g, b = px[off], px[off + 1], px[off + 2]
            lum_sum += _relative_luminance(r, g, b)
            is_sat = is_saturated_rgb(r / 255.0, g / 255.0, b / 255.0)
            if is_sat:
                sat_total += 1
            if is_border_y or x < margin_x or x >= working.width - margin_x:
                bg_total += 1
                if is_sat:
                    bg_sat += 1

    sq_lums = sorted(
        _relative_luminance(squint.pixels[i], squint.pixels[i + 1], squint.pixels[i + 2])
        for i in range(0, len(squint.pixels), 3)
    )
    p01 = sq_lums[max(0, int(len(sq_lums) * 0.01))]
    p99 = sq_lums[min(len(sq_lums) - 1, int(len(sq_lums) * 0.99))]
    contrast_range = p99 - p01
    # Count distinct 5%-wide luminance buckets populated in the blurred copy.
    buckets = {int(v * 20) for v in sq_lums}
    identifiable = contrast_range >= 0.025 and len(buckets) >= 2

    return SquintMetrics(
        width=img.width,
        height=img.height,
        squint_width=squint.width,
        squint_height=squint.height,
        mean_luminance=lum_sum / max(1, total),
        background_saturation_ratio=bg_sat / max(1, bg_total),
        canvas_saturation_ratio=sat_total / max(1, total),
        squint_contrast_range=contrast_range,
        distinct_luminance_bands=len(buckets),
        squint_identifiable=identifiable,
    )
