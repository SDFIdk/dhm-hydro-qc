"""Tests for geometry functions (horseshoe_exploder, vectorize_raster, bbox functions, etc.)."""

import numpy as np
import pytest
import rasterio
from affine import Affine

from dhm_hydro_qc.geometry import (
    get_raster_aligned_bbox,
    get_raster_in_bbox,
    horseshoe_exploder,
    vectorize_raster,
)
from dhm_hydro_qc.io import FeatureIterator


class TestHorseshoeExploder:
    """Tests for horseshoe_exploder function."""

    def test_explode_horseshoe(self, horseshoe_feature):
        """Test exploding a horseshoe into multiple lines."""
        schema = {"geometry": "LineString", "properties": {"id": "int"}}
        featureIterator = FeatureIterator(iter([horseshoe_feature]), schema)
        result = list(horseshoe_exploder(featureIterator, max_profile_sample_dist=100.0))
        # Should create at least 2 profile lines
        assert len(result) >= 2
        for feature in result:
            assert feature["geometry"]["type"] == "LineString"
            assert len(feature["geometry"]["coordinates"]) == 2
            assert "kotested" in feature["properties"]
            assert feature["properties"]["kotested"] == "DHM"
            assert "profile_index" in feature["properties"]

    def test_invalid_geometry_type(self):
        """Test that non-LineString geometries raise an error."""
        feature = {
            "type": "Feature",
            "geometry": {"type": "Point", "coordinates": [701000.0, 6152000.0]},
            "properties": {},
        }
        schema = {"geometry": "Point", "properties": {}}
        featureIterator = FeatureIterator(iter([feature]), schema)
        with pytest.raises(ValueError, match="Only LineString geometries are supported"):
            list(horseshoe_exploder(featureIterator, max_profile_sample_dist=100.0))

    def test_invalid_coordinate_count(self):
        """Test that LineStrings without exactly 4 coordinates raise an error."""
        feature = {
            "type": "Feature",
            "geometry": {"type": "LineString", "coordinates": [(701000.0, 6152000.0), (701100.0, 6152100.0)]},
            "properties": {},
        }
        schema = {"geometry": "LineString", "properties": {}}
        featureIterator = FeatureIterator(iter([feature]), schema)
        with pytest.raises(ValueError, match="exactly 4 coordinates"):
            list(horseshoe_exploder(featureIterator, max_profile_sample_dist=100.0))

    def test_invalid_distance_parameter(self, horseshoe_feature):
        """Test that invalid max_profile_sample_dist raises an error."""
        schema = {"geometry": "LineString", "properties": {"id": "int"}}
        featureIterator = FeatureIterator(iter([horseshoe_feature]), schema)
        with pytest.raises(ValueError, match="must be a number > 0"):
            list(horseshoe_exploder(featureIterator, max_profile_sample_dist=-1))


class TestVectorizeRaster:
    """Tests for vectorize_raster function."""

    def test_vectorize_simple_array(self):
        """Test vectorizing a simple boolean array."""
        bool_array = np.array([[True, True], [True, True]], dtype=bool)
        transform = Affine.translation(0, 2) * Affine.scale(1, -1)
        result = vectorize_raster(bool_array, transform)
        assert result["type"] == "MultiPolygon"
        assert "coordinates" in result
        assert len(result["coordinates"]) >= 1


class TestGetRasterAlignedBbox:
    """Tests for get_raster_aligned_bbox function."""

    def test_aligned_bbox(self, temp_dtm_file):
        """Test getting an aligned bounding box."""
        with rasterio.open(temp_dtm_file) as src:
            bbox = get_raster_aligned_bbox(src, (701000.0, 6152000.0), 100)
            assert len(bbox) == 4
            assert all(isinstance(x, float) for x in bbox)
            # Check that it's a valid bbox
            assert bbox[0] < bbox[2]  # xmin < xmax
            assert bbox[1] < bbox[3]  # ymin < ymax


class TestGetRasterInBbox:
    """Tests for get_raster_in_bbox function."""

    def test_get_raster_data(self, temp_dtm_file):
        """Test getting raster data in a bounding box."""
        with rasterio.open(temp_dtm_file) as src:
            bbox = (700000.0, 6150000.0, 700050.0, 6150050.0)
            array, transform = get_raster_in_bbox(src, bbox)
            assert isinstance(array, np.ma.MaskedArray)
            assert isinstance(transform, Affine)
            assert array.shape[0] > 0
            assert array.shape[1] > 0
