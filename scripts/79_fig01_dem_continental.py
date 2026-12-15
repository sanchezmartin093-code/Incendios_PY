"""Figure 1 (R1): study domain over a DEM with continental inset.

Renders the Paraguayan 1-km grid domain using a Terrarium/Web-Mercator DEM
tile mosaic (AWS elevation-tiles-prod, public), solid lines for the national
and Chaco/Oriental boundaries, dashed lines for internal departments, a
continental South America inset highlighting Paraguay, larger fonts, and
both 600-dpi PNG and vector PDF outputs.

Data are cached under ``datos/raw/``; rerunning the script is deterministic.
"""

from __future__ import annotations

import gzip
import math
import sys
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import numpy as np
import geopandas as gpd
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.colors import LightSource, Normalize
from matplotlib.lines import Line2D
from matplotlib.patches import Patch, Rectangle
from matplotlib.ticker import FuncFormatter
from rasterio.features import geometry_mask
from rasterio.transform import from_origin
import rasterio

from src.constantes import DIR_FIGURAS, DIR_RAW

Z = 7
PAD_DEG = 0.25
BBOX = (-62.64 - PAD_DEG, -27.60 - PAD_DEG, -54.25 + PAD_DEG, -19.29 + PAD_DEG)  # lon_min, lat_min, lon_max, lat_max


def _lonlat_to_tile(lon: float, lat: float, z: int) -> tuple[int, int]:
    n = 2 ** z
    x = int((lon + 180.0) / 360.0 * n)
    lat_r = math.radians(max(min(lat, 85.0511), -85.0511))
    y = int((1.0 - math.asinh(math.tan(lat_r)) / math.pi) / 2.0 * n)
    return x, y


def _tile_bounds_lonlat(x: int, y: int, z: int) -> tuple[float, float, float, float]:
    n = 2 ** z
    lon_w = x / n * 360.0 - 180.0
    lon_e = (x + 1) / n * 360.0 - 180.0
    lat_n = math.degrees(math.atan(math.sinh(math.pi * (1 - 2 * y / n))))
    lat_s = math.degrees(math.atan(math.sinh(math.pi * (1 - 2 * (y + 1) / n))))
    return lon_w, lat_s, lon_e, lat_n


def ensure_dem_tile_mosaic() -> Path:
    out = DIR_RAW / "dem" / f"terrarium_paraguay_z{Z}.tif"
    if out.exists():
        return out
    out.parent.mkdir(parents=True, exist_ok=True)
    lon_min, lat_min, lon_max, lat_max = BBOX
    x0, y0 = _lonlat_to_tile(lon_min, lat_max, Z)
    x1, y1 = _lonlat_to_tile(lon_max, lat_min, Z)
    nx, ny = x1 - x0 + 1, y1 - y0 + 1
    mosaic = np.zeros((ny * 256, nx * 256), dtype=np.float32)
    cache = out.parent / "tiles"
    cache.mkdir(exist_ok=True)
    for ix, tx in enumerate(range(x0, x1 + 1)):
        for iy, ty in enumerate(range(y0, y1 + 1)):
            tile_path = cache / f"{Z}_{tx}_{ty}.png"
            if not tile_path.exists():
                url = f"https://s3.amazonaws.com/elevation-tiles-prod/terrarium/{Z}/{tx}/{ty}.png"
                urllib.request.urlretrieve(url, tile_path)
            from PIL import Image
            rgb = np.asarray(Image.open(tile_path).convert("RGB"), dtype=np.float32)
            elev = rgb[:, :, 0] * 256.0 + rgb[:, :, 1] + rgb[:, :, 2] / 256.0 - 32768.0
            mosaic[iy * 256:(iy + 1) * 256, ix * 256:(ix + 1) * 256] = elev
    lon_w, lat_s, _, _ = _tile_bounds_lonlat(x0, y0 + ny - 1, Z)
    _, _, lon_e, lat_n = _tile_bounds_lonlat(x0 + nx - 1, y0, Z)
    west, north = lon_w, lat_n
    res_x = (lon_e - lon_w) / mosaic.shape[1]
    res_y = (lat_n - lat_s) / mosaic.shape[0]
    transform = from_origin(west, north, res_x, res_y)
    with rasterio.open(
        out, "w", driver="GTiff", height=mosaic.shape[0], width=mosaic.shape[1],
        count=1, dtype="float32", crs="EPSG:4326", transform=transform,
        compress="deflate",
    ) as dst:
        dst.write(mosaic, 1)
    return out


def ensure_natural_earth() -> Path:
    path = DIR_RAW / "vector" / "ne_110m_admin_0_countries.geojson"
    if not path.exists():
        url = "https://raw.githubusercontent.com/nvkelso/natural-earth-vector/master/geojson/ne_110m_admin_0_countries.geojson"
        path.parent.mkdir(parents=True, exist_ok=True)
        urllib.request.urlretrieve(url, path)
    return path


def main() -> None:
    plt.rcParams.update({
        "font.family": "sans-serif",
        "font.sans-serif": ["Arial", "Helvetica", "DejaVu Sans"],
        "font.size": 9.0,
        "axes.linewidth": 0.7,
        "pdf.fonttype": 42,
        "ps.fonttype": 42,
        "svg.fonttype": "none",
    })

    gdf_adm1 = gpd.read_file(DIR_RAW / "vector" / "paraguay_adm1_departamentos.geojson").to_crs("EPSG:4326")
    gdf_adm0 = gpd.read_file(DIR_RAW / "vector" / "paraguay_adm0.geojson").to_crs("EPSG:4326")
    chaco_deps = {"BOQUERON", "ALTO PARAGUAY", "PRESIDENTE HAYES"}
    gdf_adm1["departamento"] = gdf_adm1["shapeName"].str.upper().str.strip()
    gdf_adm1["region"] = np.where(gdf_adm1["departamento"].isin(chaco_deps), "Chaco", "Oriental")
    region_geoms = gdf_adm1.dissolve(by="region", as_index=False)
    if gdf_adm1.crs is None:
        gdf_adm1 = gdf_adm1.set_crs("EPSG:4326")

    dem_path = ensure_dem_tile_mosaic()
    with rasterio.open(dem_path) as src:
        dem = src.read(1)
        transform = src.transform
        src_bounds = src.bounds

    lon_min, lat_min, lon_max, lat_max = BBOX
    width_px = int(round((lon_max - lon_min) / abs(transform.a)))
    height_px = int(round((lat_max - lat_min) / abs(transform.e)))
    rows, cols = np.indices(dem.shape)
    xs = transform.c + (cols + 0.5) * transform.a
    ys = transform.f + (rows + 0.5) * transform.e
    in_bbox = (xs >= lon_min) & (xs <= lon_max) & (ys >= lat_min) & (ys <= lat_max)
    # Re-crop rasterio grid to the requested lon/lat window.
    col_idx = np.where(in_bbox.any(axis=0))[0]
    row_idx = np.where(in_bbox.any(axis=1))[0]
    dem_c = dem[row_idx[0]:row_idx[-1] + 1, col_idx[0]:col_idx[-1] + 1]
    x_c = xs[row_idx[0]:row_idx[-1] + 1, col_idx[0]:col_idx[-1] + 1]
    y_c = ys[row_idx[0]:row_idx[-1] + 1, col_idx[0]:col_idx[-1] + 1]
    x_min_c, x_max_c = float(x_c[0, 0]), float(x_c[0, -1])
    y_min_c, y_max_c = float(y_c[-1, 0]), float(y_c[0, 0])

    # Rasterize the country polygon to mask elevation outside Paraguay.
    transform_c = from_origin(x_c[0, 0] - abs(transform.a) / 2, y_c[0, 0] + abs(transform.e) / 2,
                              abs(transform.a), abs(transform.e))
    mask_inside = geometry_mask(
        [geom for geom in gdf_adm0.geometry], out_shape=dem_c.shape,
        transform=transform_c, invert=True, all_touched=False,
    )
    dem_masked = np.where(mask_inside, dem_c, np.nan)

    ls = LightSource(azdeg=315, altdeg=40)
    cmap = plt.get_cmap("cividis").copy()
    cmap.set_bad((1, 1, 1, 0))
    norm = Normalize(vmin=np.nanpercentile(dem_masked, 1), vmax=np.nanpercentile(dem_masked, 99))
    rgb = ls.shade(dem_masked, cmap=cmap, norm=norm, vert_exag=2.0, blend_mode="soft")

    fig = plt.figure(figsize=(7.0, 5.6), dpi=600)
    ax = fig.add_axes([0.10, 0.09, 0.80, 0.86])
    ax.imshow(rgb, extent=[x_min_c, x_max_c, y_min_c, y_max_c], origin="upper",
              interpolation="bilinear", zorder=1)

    # Internal departments: dashed lines.
    gdf_adm1.boundary.plot(ax=ax, color="#3a3a3a", linewidth=0.55, linestyle=(0, (3.2, 2.2)),
                           alpha=0.85, zorder=3)
    # Region boundary and national border: solid lines.
    region_geoms.boundary.plot(ax=ax, color="black", linewidth=1.55, zorder=4)
    gdf_adm0.boundary.plot(ax=ax, color="black", linewidth=1.7, zorder=5)

    # Region labels with readable halos.
    for region, xy in (("Dry Chaco", (-60.8, -23.4)), ("Oriental Region", (-56.0, -25.3))):
        ax.text(xy[0], xy[1], region, ha="center", va="center", fontsize=11.5,
                fontweight="bold", color="#111111", zorder=8,
                bbox=dict(boxstyle="round,pad=0.25", fc="white", ec="#555555", lw=0.55, alpha=0.88))

    ax.set_xlim(lon_min, lon_max)
    ax.set_ylim(lat_min, lat_max)
    ax.set_xlabel("Longitude (°)", fontsize=10)
    ax.set_ylabel("Latitude (°)", fontsize=10)
    ax.tick_params(labelsize=9, width=0.7, length=3.5)
    ax.xaxis.set_major_formatter(FuncFormatter(lambda v, _: f"{v:.0f}"))
    ax.yaxis.set_major_formatter(FuncFormatter(lambda v, _: f"{v:.0f}"))
    ax.grid(True, color="white", alpha=0.18, linewidth=0.5, zorder=0)
    for spine in ax.spines.values():
        spine.set_linewidth(0.9)

    # Scale bar (100 km) and north arrow.
    x0, x1 = ax.get_xlim(); y0, y1 = ax.get_ylim()
    lat_mid = 0.5 * (y0 + y1)
    km_per_deg = 111.32 * math.cos(math.radians(lat_mid))
    xa, xb = x0 + 0.06 * (x1 - x0), x0 + 0.06 * (x1 - x0) + 100.0 / km_per_deg
    ya = y1 - 0.14 * (y1 - y0)
    ax.plot([xa, xb], [ya, ya], color="black", lw=2.2, solid_capstyle="butt", zorder=10)
    ax.plot([xa, xa], [ya - 0.12, ya + 0.12], color="black", lw=1.2, zorder=10)
    ax.plot([xb, xb], [ya - 0.12, ya + 0.12], color="black", lw=1.2, zorder=10)
    ax.text((xa + xb) / 2, ya - 0.30, "100 km", ha="center", va="bottom", fontsize=8.5, zorder=10,
            bbox=dict(boxstyle="round,pad=0.18", fc="white", ec="none", alpha=0.85))
    ax.annotate("N", xy=(0.94, 0.965), xytext=(0.94, 0.875), xycoords="axes fraction",
                ha="center", va="center", fontsize=10, fontweight="bold",
                arrowprops=dict(arrowstyle="-|>", color="black", lw=1.4), zorder=10)

    # Elevation colorbar.
    sm = plt.cm.ScalarMappable(cmap=cmap, norm=norm)
    cax = fig.add_axes([0.915, 0.20, 0.022, 0.58])
    cb = fig.colorbar(sm, cax=cax)
    cb.set_label("Elevation (m a.s.l.)", fontsize=9)
    cb.ax.tick_params(labelsize=8)

    # Continental inset highlighting Paraguay.
    ne = gpd.read_file(ensure_natural_earth()).to_crs("EPSG:4326")
    south_america = ne[ne["CONTINENT"].str.contains("South America", case=False, na=False)]
    axins = fig.add_axes([0.105, 0.12, 0.225, 0.245], facecolor="#eef4f7")
    south_america.plot(ax=axins, color="#d9d9d9", edgecolor="#777777", linewidth=0.35)
    ne[ne["ADMIN"].str.lower() == "paraguay"].plot(ax=axins, color="#d55e00", edgecolor="#7a3300", linewidth=0.6)
    axins.add_patch(Rectangle((lon_min, lat_min), lon_max - lon_min, lat_max - lat_min,
                              fill=False, edgecolor="#d55e00", linewidth=0.8))
    axins.set_xlim(-83, -33)
    axins.set_ylim(-57, 14)
    axins.set_xticks([]); axins.set_yticks([])
    axins.set_xlabel(""); axins.set_ylabel("")
    for sp in axins.spines.values():
        sp.set_linewidth(0.7); sp.set_color("#555555")
    axins.annotate("Paraguay", xy=(-58.5, -23.0), xytext=(-47.0, -8.0), fontsize=6.8,
                   color="#7a3300", fontweight="bold",
                   arrowprops=dict(arrowstyle="-", color="#7a3300", lw=0.6))
    axins.set_title("Continental context", fontsize=7.5, pad=2.5)

    legend_handles = [
        Line2D([0], [0], color="black", lw=1.6, label="National / regional boundary (solid)"),
        Line2D([0], [0], color="#3a3a3a", lw=0.9, linestyle=(0, (3.2, 2.2)), label="Department boundary (dashed)"),
    ]
    ax.legend(handles=legend_handles, loc="lower right", fontsize=7.4, frameon=True,
              framealpha=0.9, edgecolor="#888888", borderpad=0.45, handlelength=2.4)

    fig.suptitle("Study domain: Dry Chaco and Oriental Region of Paraguay",
                 fontsize=12, fontweight="bold", y=0.985)
    out_png = DIR_FIGURAS / "fig01_macro_regiones_cobertura.png"
    out_pdf = DIR_FIGURAS / "fig01_macro_regiones_cobertura.pdf"
    DIR_FIGURAS.mkdir(parents=True, exist_ok=True)
    fig.savefig(out_png, dpi=600, bbox_inches="tight", pad_inches=0.04)
    fig.savefig(out_pdf, bbox_inches="tight", pad_inches=0.04)
    plt.close(fig)
    print(f"Saved {out_png} and {out_pdf}")


if __name__ == "__main__":
    main()
