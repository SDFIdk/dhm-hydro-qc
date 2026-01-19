"""Input/Output operations for reading and writing vector and raster data."""

from collections.abc import Iterator
from typing import Any

import fiona
import numpy as np
import rasterio


class FeatureIterator:
    """Iterator wrapper that carries schema metadata alongside features.

    This allows the schema to be passed through the pipeline and modified
    by processing steps that add new properties to features.
    """

    def __init__(self, iterator: Iterator[dict[str, Any]], schema: dict[str, Any]):
        self.iterator = iterator
        self.schema = schema

    def __iter__(self) -> "FeatureIterator":
        return self

    def __next__(self) -> dict[str, Any]:
        return next(self.iterator)


def feature_reader(file_path: str) -> FeatureIterator:
    """Read vector features from a file using fiona, returning iterator with schema."""

    def _generator() -> Iterator[dict[str, Any]]:
        with fiona.open(file_path, "r") as src:
            for feature in src:
                yield feature.__geo_interface__

    # Open file once to get schema, then create iterator
    with fiona.open(file_path, "r") as src:
        schema = src.schema.copy()

    return FeatureIterator(_generator(), schema)


def feature_sampler(
    file_path: str, feature_source: FeatureIterator, attach_as: str, allow_out_of_bounds: bool = False
) -> FeatureIterator:
    """Sample raster values at feature geometries.

    Attaches sampled values directly to features ie. NOT in the feature properties. If sample falls on nodata,
    the value will be masked in the returned masked array.

    Coordinates outside raster bounds will raise an error unless allow_out_of_bounds is True in which case they will be
    treated as nodata ie. masked.
    """

    def _generator() -> Iterator[dict[str, Any]]:
        with rasterio.open(file_path) as src:
            bounds = src.bounds
            for feature in feature_source:
                geom = feature["geometry"]
                coords = geom["coordinates"]
                if not allow_out_of_bounds:
                    for coord in coords:
                        if not (bounds.left <= coord[0] <= bounds.right and bounds.bottom <= coord[1] <= bounds.top):
                            raise ValueError(f"Coordinate {coord} is out of bounds of {file_path}")
                feature[attach_as] = np.ma.concatenate(
                    list(src.sample(coords, masked=True))
                )  # sample returns generator of np array of size 1
                yield feature

    # Schema doesn't change - just pass through
    return FeatureIterator(_generator(), feature_source.schema)


def feature_writer(file_path: str, feature_source: FeatureIterator) -> FeatureIterator:
    """Write vector features with properties to a file using fiona. Returns the same features."""

    def _generator() -> Iterator[dict[str, Any]]:
        with fiona.open(
            file_path, "w", driver=_select_driver(file_path), crs="epsg:25832", schema=feature_source.schema
        ) as dst:
            for feature in feature_source:
                dst.write(feature)
                yield feature

    return FeatureIterator(_generator(), feature_source.schema)


def feature_flooded_area_writer(file_path: str, feature_source: FeatureIterator) -> FeatureIterator:
    """Write flooded area geometries to a file using fiona."""
    # Adjust schema for flooded_area_geom
    flooded_schema = feature_source.schema.copy()
    flooded_schema["geometry"] = "MultiPolygon"

    def _generator() -> Iterator[dict[str, Any]]:
        with fiona.open(
            file_path, "w", driver=_select_driver(file_path), crs="epsg:25832", schema=flooded_schema
        ) as dst:
            for feature in feature_source:
                if feature["flooded_area_geom"]:
                    # replace geometry with flooded_area_geom for vectorized output
                    vector_feature = feature.copy()
                    vector_feature["geometry"] = feature["flooded_area_geom"]
                    dst.write(vector_feature)
                yield feature

    return FeatureIterator(_generator(), feature_source.schema)  # original schema


def _select_driver(file_path: str) -> str:
    """Select fiona driver based on file extension."""
    if file_path.endswith(".gpkg"):
        return "GPKG"
    elif file_path.endswith(".shp"):
        return "ESRI Shapefile"
    elif file_path.endswith(".fgb"):
        return "FlatGeobuf"
    else:
        raise ValueError(f"Unsupported file extension for {file_path}")
