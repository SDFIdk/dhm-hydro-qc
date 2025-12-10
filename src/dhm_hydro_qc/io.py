"""Input/Output operations for reading and writing vector and raster data."""

from collections.abc import Generator, Iterator
from typing import Any

import fiona
import numpy as np
import rasterio


def feature_reader(file_path: str) -> Generator[dict[str, Any], None, None]:
    """Read vector features from a file using fiona."""
    with fiona.open(file_path, "r") as src:
        for feature in src:
            yield feature.__geo_interface__


def feature_sampler(
    file_path: str, feature_source: Iterator[dict[str, Any]], attach_as: str
) -> Generator[dict[str, Any], None, None]:
    """Sample raster values at feature geometries."""
    with rasterio.open(file_path) as src:
        for feature in feature_source:
            geom = feature["geometry"]
            coords = geom["coordinates"]
            feature[attach_as] = np.ma.concatenate(
                list(src.sample(coords, masked=True))
            )  # sample returns generator of np array of size 1
            yield feature


def get_output_schema(dhmtilpasning_file: str, geometry_type: str = "3D LineString") -> dict[str, Any]:
    """Get schema for konsekvens features."""
    # Copy schema from dhmlinje_file and add new fields
    kote_type = "float:6.2"  # float with 3 digits and 2 decimals
    with fiona.open(dhmtilpasning_file, "r") as src:
        base_schema = src.schema.copy()
        base_schema["properties"].update(
            {
                "terraen_0": kote_type,
                "terraen_1": kote_type,
                "havkote_0": kote_type,
                "havkote_1": kote_type,
                "ny_havkote_0": kote_type,
                "ny_havkote_1": kote_type,
                "delta_havkote_0": kote_type,
                "delta_havkote_1": kote_type,
                "max_delta_havkote": kote_type,
                "affected_area_m2": "float:10.2",
                "affected_volume_m3": "float:12.2",
            }
        )
    base_schema["geometry"] = geometry_type
    return base_schema  # type: ignore


def feature_writer(
    file_path: str,
    feature_source: Iterator[dict[str, Any]],
    dhmtilpasning_file: str,
    geometry_type: str = "3D LineString",
) -> Generator[dict[str, Any], None, None]:
    """Write vector features with properties to a file using fiona."""
    schema = get_output_schema(dhmtilpasning_file, geometry_type=geometry_type)
    with fiona.open(file_path, "w", driver="FlatGeobuf", crs="epsg:25832", schema=schema) as dst:
        for feature in feature_source:
            dst.write(feature)
            yield feature


def feature_flooded_area_writer(
    file_path: str, feature_source: Iterator[dict[str, Any]], dhmtilpasning_file: str
) -> Generator[dict[str, Any], None, None]:
    """Write flooded area geometries to a file using fiona."""
    # Adjust schema for flooded_area_geom
    flooded_schema = get_output_schema(dhmtilpasning_file, geometry_type="MultiPolygon")
    with fiona.open(file_path, "w", driver="FlatGeobuf", crs="epsg:25832", schema=flooded_schema) as dst:
        for feature in feature_source:
            if feature["flooded_area_geom"]:
                # replace geometry with flooded_area_geom for vectorized output
                vector_feature = feature.copy()
                vector_feature["geometry"] = feature["flooded_area_geom"]
                dst.write(vector_feature)
            yield feature
