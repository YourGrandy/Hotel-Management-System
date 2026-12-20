from __future__ import annotations

import math
import os
import ssl
import threading
import urllib.parse
import urllib.request
import webbrowser
from collections import OrderedDict
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from PIL import Image, ImageDraw

PROJECT_DIR = Path(__file__).resolve().parent.parent
TILE_CACHE_DIR = PROJECT_DIR / "data" / "map_tiles"
WORLD_MAP_PATH = PROJECT_DIR / "img" / "world-map.png"

TILE_SIZE = 256
MIN_ZOOM = 2
MAX_ZOOM = 18

# Google Maps tile layers: m=Road, s=Satellite, y=Hybrid (Satellite + Labels)
LAYERS = {
    "roadmap": ("m", "Harita"),
    "satellite": ("s", "Uydu"),
    "hybrid": ("y", "Hibrit"),
}


def clamp_lat(lat: float) -> float:
    return max(-85.0511, min(85.0511, float(lat)))


def wrap_lon(lon: float) -> float:
    return ((float(lon) + 180.0) % 360.0) - 180.0


def latlon_to_world_px(lat: float, lon: float, zoom: int) -> tuple[float, float]:
    """Web Mercator (EPSG:3857) -> global pixel coordinates at given zoom level."""
    lat = clamp_lat(lat)
    scale = TILE_SIZE * (2 ** zoom)
    x = (lon + 180.0) / 360.0 * scale
    sin_lat = math.sin(math.radians(lat))
    y = (0.5 - math.log((1.0 + sin_lat) / (1.0 - sin_lat)) / (4.0 * math.pi)) * scale
    return x, y


def world_px_to_latlon(wx: float, wy: float, zoom: int) -> tuple[float, float]:
    """Global Web Mercator pixel coordinates -> (lat, lon)."""
    scale = TILE_SIZE * (2 ** zoom)
    lon = wrap_lon(wx / scale * 360.0 - 180.0)
    n = math.pi - 2.0 * math.pi * (wy / scale)
    lat = math.degrees(math.atan(math.sinh(n)))
    return clamp_lat(lat), lon


def maps_place_url(branch) -> str:
    """Google Maps konum URL'si."""
    query = urllib.parse.quote(f"LoftHouse {branch.city}, {branch.address}")
    return f"https://www.google.com/maps/search/?api=1&query={branch.latitude:.6f},{branch.longitude:.6f}&query_place={query}"


def maps_directions_url(branch) -> str:
    """Google Maps yol tarifi URL'si."""
    return f"https://www.google.com/maps/dir/?api=1&destination={branch.latitude:.6f},{branch.longitude:.6f}"


def open_in_google_maps(branch, directions: bool = False) -> str:
    url = maps_directions_url(branch) if directions else maps_place_url(branch)
    webbrowser.open(url)
    return url


class GoogleMapsTileProvider:
    """Google Maps (mt0-mt3) 256x256 karolarını asenkron indirir, disk + RAM'de önbellekler."""

    def __init__(self, max_mem_tiles: int = 160):
        self._mem_cache: OrderedDict[tuple[str, int, int, int], Image.Image] = OrderedDict()
        self._max_mem = max_mem_tiles
        self._inflight: set[tuple[str, int, int, int]] = set()
        self._failed: set[tuple[str, int, int, int]] = set()
        self._lock = threading.Lock()
        self._pool = ThreadPoolExecutor(max_workers=6, thread_name_prefix="gmaps_tile")
        self._fallback_world = (
            Image.open(WORLD_MAP_PATH).convert("RGB") if WORLD_MAP_PATH.exists() else None
        )
        TILE_CACHE_DIR.mkdir(parents=True, exist_ok=True)

    def _tile_path(self, layer: str, z: int, x: int, y: int) -> Path:
        return TILE_CACHE_DIR / layer / f"{z}_{x}_{y}.png"

    def _get_cached(self, key: tuple[str, int, int, int]) -> Image.Image | None:
        with self._lock:
            img = self._mem_cache.get(key)
            if img is not None:
                self._mem_cache.move_to_end(key)
                return img

        layer, z, x, y = key
        path = self._tile_path(layer, z, x, y)
        if path.exists():
            try:
                with Image.open(path) as disk_img:
                    img = disk_img.convert("RGB")
                with self._lock:
                    self._mem_cache[key] = img
                    while len(self._mem_cache) > self._max_mem:
                        self._mem_cache.popitem(last=False)
                return img
            except Exception:
                try:
                    path.unlink(missing_ok=True)
                except OSError:
                    pass
        return None

    def _download_tile(self, key: tuple[str, int, int, int], on_ready):
        layer, z, x, y = key
        lyrs = LAYERS.get(layer, ("m", "Harita"))[0]
        server = (x + y) % 4
        url = f"https://mt{server}.google.com/vt/lyrs={lyrs}&hl=tr&x={x}&y={y}&z={z}"
        req = urllib.request.Request(
            url,
            headers={
                "User-Agent": (
                    "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) "
                    "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36"
                ),
                "Accept": "image/avif,image/webp,image/apng,image/*,*/*;q=0.8",
            },
        )
        data = None
        contexts = []
        if getattr(self, "_working_ssl_ctx", None) is not None:
            contexts.append(self._working_ssl_ctx)
        else:
            try:
                import certifi
                contexts.append(ssl.create_default_context(cafile=certifi.where()))
            except Exception:
                pass
            contexts.append(ssl.create_default_context())
            contexts.append(ssl._create_unverified_context())

        for ctx in contexts:
            try:
                with urllib.request.urlopen(req, timeout=6, context=ctx) as resp:
                    data = resp.read()
                self._working_ssl_ctx = ctx
                break
            except Exception as exc:
                reason = getattr(exc, "reason", None)
                if isinstance(exc, ssl.SSLError) or isinstance(reason, ssl.SSLError) or "CERTIFICATE_VERIFY_FAILED" in str(exc):
                    continue
                data = None
                break

        ok = False
        if data and len(data) > 200:
            path = self._tile_path(layer, z, x, y)
            try:
                path.parent.mkdir(parents=True, exist_ok=True)
                tmp = path.with_suffix(".tmp")
                tmp.write_bytes(data)
                os.replace(tmp, path)
                with Image.open(path) as disk_img:
                    img = disk_img.convert("RGB")
                with self._lock:
                    self._mem_cache[key] = img
                    while len(self._mem_cache) > self._max_mem:
                        self._mem_cache.popitem(last=False)
                ok = True
            except Exception:
                ok = False

        with self._lock:
            self._inflight.discard(key)
            if not ok:
                self._failed.add(key)

        if ok and on_ready:
            try:
                on_ready()
            except Exception:
                pass

    def tile_file(self, layer: str, z: int, x: int, y: int) -> Path | None:
        """Path of one cached tile, downloaded first if needed (used by the API for the mobile map).
        None when the tile does not exist or cannot be downloaded."""
        if layer not in LAYERS or not MIN_ZOOM <= z <= MAX_ZOOM or not 0 <= y < 2 ** z:
            return None
        key = (layer, z, x % (2 ** z), y)
        if self._get_cached(key) is None:
            self._download_tile(key, on_ready=None)
        path = self._tile_path(*key)
        return path if path.exists() else None

    def _placeholder_tile(self, bg_color: str = "#1C2128") -> Image.Image:
        img = Image.new("RGB", (TILE_SIZE, TILE_SIZE), bg_color)
        draw = ImageDraw.Draw(img)
        draw.rectangle((0, 0, TILE_SIZE - 1, TILE_SIZE - 1), outline="#2A313C", width=1)
        return img

    def render_viewport(
        self,
        center_lat: float,
        center_lon: float,
        zoom: int,
        width: int,
        height: int,
        layer: str = "roadmap",
        on_tile_ready=None,
    ) -> tuple[Image.Image, bool]:
        """Verilen merkez, zoom ve katman için Google Maps görüntüsünü birleştirir.
        Returns: (PIL.Image, is_loading)
        """
        zoom = max(MIN_ZOOM, min(MAX_ZOOM, int(zoom)))
        n_tiles = 2 ** zoom
        cx, cy = latlon_to_world_px(center_lat, center_lon, zoom)
        top_left_x = cx - width / 2.0
        top_left_y = cy - height / 2.0

        canvas = Image.new("RGB", (width, height), "#1B222C")
        tx_min = math.floor(top_left_x / TILE_SIZE)
        tx_max = math.floor((top_left_x + width - 1) / TILE_SIZE)
        ty_min = math.floor(top_left_y / TILE_SIZE)
        ty_max = math.floor((top_left_y + height - 1) / TILE_SIZE)

        loading = False
        placeholder = None

        for tx in range(tx_min, tx_max + 1):
            wrapped_x = tx % n_tiles
            for ty in range(ty_min, ty_max + 1):
                if ty < 0 or ty >= n_tiles:
                    continue
                key = (layer, zoom, wrapped_x, ty)
                tile_img = self._get_cached(key)
                px = int(round(tx * TILE_SIZE - top_left_x))
                py = int(round(ty * TILE_SIZE - top_left_y))

                if tile_img is not None:
                    canvas.paste(tile_img, (px, py))
                else:
                    if placeholder is None:
                        placeholder = self._placeholder_tile()
                    canvas.paste(placeholder, (px, py))
                    with self._lock:
                        if key not in self._inflight and key not in self._failed:
                            self._inflight.add(key)
                            loading = True
                            self._pool.submit(self._download_tile, key, on_tile_ready)
                        elif key in self._inflight:
                            loading = True

        return canvas, loading

    def branch_to_screen(
        self,
        branch_lat: float,
        branch_lon: float,
        center_lat: float,
        center_lon: float,
        zoom: int,
        width: int,
        height: int,
    ) -> tuple[float, float]:
        """Bir şubenin (lat, lon) koordinatını aktif harita görünümündeki (sx, sy) pikseline çevirir."""
        cx, cy = latlon_to_world_px(center_lat, center_lon, zoom)
        bx, by = latlon_to_world_px(branch_lat, branch_lon, zoom)
        world_w = TILE_SIZE * (2 ** zoom)
        dx = bx - cx
        if dx > world_w / 2.0:
            dx -= world_w
        elif dx < -world_w / 2.0:
            dx += world_w
        sx = width / 2.0 + dx
        sy = height / 2.0 + (by - cy)
        return sx, sy
