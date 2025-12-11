"""Geometric operations for vector and raster data."""

from collections.abc import Iterator
from typing import Any

import numpy as np
import numpy.typing as npt
import rasterio
import rasterio.features
from affine import Affine
from rasterio import DatasetReader

from dhm_hydro_qc.io import FeatureIterator


def horseshoe_exploder(feature_source: FeatureIterator, max_profile_sample_dist: int | float) -> FeatureIterator:
    """Explode horse shoe shaped features into a set of separate line features.
    A horse shoe is defined as a horse shoe shaped linestring with exactly 4 points."""
    # See https://www.geodanmark.nu/Spec6/HTML5/DK/Spec602DK-ALT%20UPLOAD/StartHer.htm#GEDS6-DK/3.9.1%20DHMHestesko.htm?TocPath=3.9%2520DHMTilpasningslag%257C_____1
    # Based on https://github.com/SDFIdk/dhm-hydro-adjust

    def _generator() -> Iterator[dict[str, Any]]:
        if not isinstance(max_profile_sample_dist, (int | float)) or max_profile_sample_dist <= 0:
            raise ValueError("max_profile_sample_dist must be a number > 0")

        for feature in feature_source:
            # Assert linestring with exactly 4 coordinates
            if feature["geometry"]["type"] != "LineString":
                raise ValueError(
                    f"Only LineString geometries are supported for horse shoe exploder. "
                    f"Got type {feature['geometry']['type']} for feature {feature}"
                )
            coords = feature["geometry"]["coordinates"]
            if len(coords) != 4:
                raise ValueError(
                    f"Only LineString geometries with exactly 4 coordinates are supported "
                    f"for horse shoe exploder. Got length {len(feature['geometry']['coordinates'])} "
                    f"for feature {feature}"
                )
            # We just assume the horse shoe is well formed
            # We COULD check that A and D are on the same side of the line formed by B-C

            # We want to consider only the X and Y of the geometry
            horseshoe_xy = np.array(coords)[:, :2]

            # Length of (open) AD segment
            open_profile_length = np.hypot(
                horseshoe_xy[3, 0] - horseshoe_xy[0, 0],
                horseshoe_xy[3, 1] - horseshoe_xy[0, 1],
            )
            # Length of (closed) BC segment
            closed_profile_length = np.hypot(
                horseshoe_xy[2, 0] - horseshoe_xy[1, 0],
                horseshoe_xy[2, 1] - horseshoe_xy[1, 1],
            )

            # Determine number of samples to take along the profiles (at least 2)
            longest_profile_length = max(open_profile_length, closed_profile_length)
            num_profile_samples = max(2, int(np.ceil(longest_profile_length / max_profile_sample_dist)) + 1)

            # Along-profile coordinates
            profile_abscissa = np.linspace(
                0.0,
                1.0,
                num_profile_samples,
                endpoint=True,
            )

            # Interpolate (X, Y) along the two profiles
            open_profile_xy = horseshoe_xy[0, :] + profile_abscissa[:, np.newaxis] * (
                horseshoe_xy[3, :] - horseshoe_xy[0, :]
            )
            closed_profile_xy = horseshoe_xy[1, :] + profile_abscissa[:, np.newaxis] * (
                horseshoe_xy[2, :] - horseshoe_xy[1, :]
            )

            for i in range(num_profile_samples):
                line_feature = feature.copy()
                line_geometry = {
                    "type": "LineString",
                    "coordinates": [
                        (open_profile_xy[i, 0], open_profile_xy[i, 1]),
                        (closed_profile_xy[i, 0], closed_profile_xy[i, 1]),
                    ],
                }
                line_feature["geometry"] = line_geometry
                line_feature["properties"]["kotested"] = "DHM"  # Hack to make it work like DHMLinje
                line_feature["properties"]["profile_index"] = i
                yield line_feature

    # Generated geometries are LineString (not 3D LineString)
    updated_schema = feature_source.schema.copy()
    updated_schema["geometry"] = "LineString"
    updated_schema["properties"].update(
        {
            "kotested": "str",
            "profile_index": "int",
        }
    )
    return FeatureIterator(_generator(), updated_schema)


def vectorize_raster(bool_array: npt.NDArray[np.bool_], transform: Affine) -> dict[str, Any]:
    """Convert a raster numpy array to vector features."""
    int8_array = bool_array.astype(np.uint8)
    shapes = rasterio.features.shapes(int8_array, mask=bool_array, transform=transform)
    # We get an iterator of (polygon, value) tuples. We want to return a single multipolygon
    array_of_polygons = []
    for geom, _ in shapes:
        array_of_polygons.append(geom["coordinates"])
    multipolygon = {"type": "MultiPolygon", "coordinates": array_of_polygons}
    return multipolygon


def get_raster_aligned_bbox(
    raster_src: DatasetReader, center_coord: tuple[float, ...] | list[float], size: int | float
) -> tuple[float, float, float, float]:
    """Get a bbox around a center coordinate, aligned to raster pixels."""
    x_center, y_center = center_coord[:2]
    half_size = size / 2
    bbox = (
        x_center - half_size,
        y_center - half_size,
        x_center + half_size,
        y_center + half_size,
    )
    window = rasterio.windows.from_bounds(*bbox, transform=raster_src.transform)
    window = window.round()  # align to pixel boundaries
    return rasterio.windows.bounds(window, raster_src.transform)  # type: ignore


def get_raster_in_bbox(
    raster_src: DatasetReader, bbox: tuple[float, float, float, float]
) -> tuple[npt.NDArray[Any], Affine]:
    """Get raster values in a bbox.

    BBox is aligned to raster pixels. If bbox is outside raster bounds, data is masked."""
    window = rasterio.windows.from_bounds(*bbox, transform=raster_src.transform)
    window = window.round()
    array = raster_src.read(1, window=window, masked=True)
    return array, rasterio.windows.transform(window, raster_src.transform)
