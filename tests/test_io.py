"""Tests for I/O functions (feature_reader, feature_sampler, feature_writer, etc.)."""

from typing import cast

import fiona
import numpy as np
import pytest

from dhm_hydro_qc.io import (
    FeatureIterator,
    _select_driver,
    feature_flooded_area_writer,
    feature_reader,
    feature_sampler,
    feature_writer,
)


class TestFeatureReader:
    """Tests for feature_reader function."""

    def test_read_features(self, temp_dhmlinje_file):
        """Test reading features from a file."""
        features = list(feature_reader(temp_dhmlinje_file))
        assert len(features) == 2
        assert all(f["type"] == "Feature" for f in features)
        feature_ids = [f["properties"]["id"] for f in features]
        assert sorted(feature_ids) == [1, 2]

    def test_read_geometry(self, temp_dhmlinje_file):
        """Test that geometries are correctly read."""
        features = list(feature_reader(temp_dhmlinje_file))
        assert features[0]["geometry"]["type"] == "LineString"
        assert len(features[0]["geometry"]["coordinates"]) == 2


class TestFeatureSampler:
    """Tests for feature_sampler function."""

    def test_sample_raster_values(self, temp_dtm_file, sample_feature, temp_dhmlinje_file):
        """Test sampling raster values at feature coordinates."""
        # Create a FeatureIterator with a schema
        with fiona.open(temp_dhmlinje_file, "r") as src:
            schema = src.schema.copy()
        features = FeatureIterator(iter([sample_feature]), schema)
        result = list(feature_sampler(temp_dtm_file, features, "raster_values"))
        assert len(result) == 1
        assert "raster_values" in result[0]
        assert isinstance(result[0]["raster_values"], np.ma.MaskedArray)

    def test_sample_raster_with_no_data_returns_masked(self, temp_dtm_file):
        """Test sampling raster values where some coordinates fall on nodata cells. These should be masked."""
        # Top left coordinate falls on nodata cell in test DTM
        feature = {
            "type": "Feature",
            "geometry": {"type": "LineString", "coordinates": [(700099, 6150099), (700050.0, 6150050.0)]},
            "properties": {"id": 3, "kotested": "dhm"},
        }
        # Create a FeatureIterator with a schema
        featureIterator = FeatureIterator(iter([feature]), {})
        result = list(feature_sampler(temp_dtm_file, featureIterator, "dtm_values"))
        assert len(result) == 1
        assert "dtm_values" in result[0]
        dtm_values = result[0]["dtm_values"]
        mask = cast(np.ndarray, dtm_values.mask)  # Tells mypy that this is an ndarray not a scalar
        assert isinstance(dtm_values, np.ma.MaskedArray)
        assert mask[0]  # First value should be masked (nodata) Ie mask is True
        assert not mask[1]  # Second value should be valid (Ie mask is False)

    def test_sample_raster_out_of_bounds_raises_error(self, temp_dtm_file):
        """Test sampling raster values where coordinates are outside raster bounds. This should raise an error."""
        feature = {
            "type": "Feature",
            "geometry": {"type": "LineString", "coordinates": [(800000, 6250000), (800100.0, 6250100.0)]},
            "properties": {"id": 4, "kotested": "dhm"},
        }
        # Create a FeatureIterator with a schema
        featureIterator = FeatureIterator(iter([feature]), {})
        # Should raise
        with pytest.raises(ValueError):
            _ = list(feature_sampler(temp_dtm_file, featureIterator, "dtm_values"))


class TestFeatureWriter:
    """Tests for feature_writer function."""

    def test_write_features(self, tmp_path, sample_feature, temp_dhmlinje_file):
        """Test writing features to a file."""
        output_file = tmp_path / "output.fgb"
        feature = sample_feature.copy()
        feature["properties"].update(
            {
                "terraen_0": 1.0,
                "terraen_1": 2.0,
                "havkote_0": 1.5,
                "havkote_1": 2.5,
                "ny_havkote_0": 1.5,
                "ny_havkote_1": 2.5,
                "delta_havkote_0": 0.0,
                "delta_havkote_1": 0.0,
                "max_delta_havkote": 0.0,
                "affected_area_m2": 0.0,
                "affected_volume_m3": 0.0,
            }
        )
        # Create a FeatureIterator with proper schema
        with fiona.open(temp_dhmlinje_file, "r") as src:
            schema = src.schema.copy()
            schema["properties"].update(
                {
                    "terraen_0": "float:6.2",
                    "terraen_1": "float:6.2",
                    "havkote_0": "float:6.2",
                    "havkote_1": "float:6.2",
                    "ny_havkote_0": "float:6.2",
                    "ny_havkote_1": "float:6.2",
                    "delta_havkote_0": "float:6.2",
                    "delta_havkote_1": "float:6.2",
                    "max_delta_havkote": "float:6.2",
                    "affected_area_m2": "float:10.2",
                    "affected_volume_m3": "float:12.2",
                }
            )
        features = FeatureIterator(iter([feature]), schema)
        result = list(feature_writer(str(output_file), features))
        assert len(result) == 1
        assert output_file.exists()

        # Verify written data
        with fiona.open(str(output_file)) as src:
            written_features = list(src)
            assert len(written_features) == 1


class TestFeatureFloodedAreaWriter:
    """Tests for feature_flooded_area_writer function."""

    def test_write_flooded_areas(self, tmp_path, sample_feature, temp_dhmlinje_file):
        """Test writing flooded area features."""
        output_file = tmp_path / "flooded_areas.fgb"
        feature = sample_feature.copy()
        feature["properties"].update(
            {
                "terraen_0": 1.0,
                "terraen_1": 2.0,
                "havkote_0": 1.5,
                "havkote_1": 2.5,
                "ny_havkote_0": 1.5,
                "ny_havkote_1": 2.5,
                "delta_havkote_0": 0.0,
                "delta_havkote_1": 0.0,
                "max_delta_havkote": 0.0,
                "affected_area_m2": 0.0,
                "affected_volume_m3": 0.0,
            }
        )
        feature["flooded_area_geom"] = {
            "type": "MultiPolygon",
            "coordinates": [
                [
                    [
                        (701000.0, 6152000.0),
                        (701100.0, 6152000.0),
                        (701100.0, 6152100.0),
                        (701000.0, 6152100.0),
                        (701000.0, 6152000.0),
                    ]
                ]
            ],
        }
        # Create a FeatureIterator with proper schema
        with fiona.open(temp_dhmlinje_file, "r") as src:
            schema = src.schema.copy()
            schema["properties"].update(
                {
                    "terraen_0": "float:6.2",
                    "terraen_1": "float:6.2",
                    "havkote_0": "float:6.2",
                    "havkote_1": "float:6.2",
                    "ny_havkote_0": "float:6.2",
                    "ny_havkote_1": "float:6.2",
                    "delta_havkote_0": "float:6.2",
                    "delta_havkote_1": "float:6.2",
                    "max_delta_havkote": "float:6.2",
                    "affected_area_m2": "float:10.2",
                    "affected_volume_m3": "float:12.2",
                }
            )
        features = FeatureIterator(iter([feature]), schema)
        result = list(feature_flooded_area_writer(str(output_file), features))
        assert len(result) == 1
        assert output_file.exists()

    def test_skip_null_flooded_areas(self, tmp_path, sample_feature, temp_dhmlinje_file):
        """Test that features with null flooded_area_geom are skipped."""
        output_file = tmp_path / "flooded_areas.fgb"
        feature = sample_feature.copy()
        feature["properties"].update(
            {
                "terraen_0": 1.0,
                "terraen_1": 2.0,
                "havkote_0": 1.5,
                "havkote_1": 2.5,
                "ny_havkote_0": 1.5,
                "ny_havkote_1": 2.5,
                "delta_havkote_0": 0.0,
                "delta_havkote_1": 0.0,
                "max_delta_havkote": 0.0,
                "affected_area_m2": 0.0,
                "affected_volume_m3": 0.0,
            }
        )
        feature["flooded_area_geom"] = None
        # Create a FeatureIterator with proper schema
        with fiona.open(temp_dhmlinje_file, "r") as src:
            schema = src.schema.copy()
            schema["properties"].update(
                {
                    "terraen_0": "float:6.2",
                    "terraen_1": "float:6.2",
                    "havkote_0": "float:6.2",
                    "havkote_1": "float:6.2",
                    "ny_havkote_0": "float:6.2",
                    "ny_havkote_1": "float:6.2",
                    "delta_havkote_0": "float:6.2",
                    "delta_havkote_1": "float:6.2",
                    "max_delta_havkote": "float:6.2",
                    "affected_area_m2": "float:10.2",
                    "affected_volume_m3": "float:12.2",
                }
            )
        features = FeatureIterator(iter([feature]), schema)
        result = list(feature_flooded_area_writer(str(output_file), features))
        assert len(result) == 1
        assert output_file.exists()

        # Verify no features were written
        with fiona.open(str(output_file)) as src:
            written_features = list(src)
            assert len(written_features) == 0


class TestSelectDriver:
    """Tests for _select_driver function."""

    def test_select_gpkg_driver(self):
        """Test that GPKG driver is selected for .gpkg files."""
        assert _select_driver("output.gpkg") == "GPKG"
        assert _select_driver("/path/to/output.gpkg") == "GPKG"

    def test_select_shapefile_driver(self):
        """Test that ESRI Shapefile driver is selected for .shp files."""
        assert _select_driver("output.shp") == "ESRI Shapefile"
        assert _select_driver("/path/to/output.shp") == "ESRI Shapefile"

    def test_select_flatgeobuf_driver(self):
        """Test that FlatGeobuf driver is selected for .fgb files."""
        assert _select_driver("output.fgb") == "FlatGeobuf"
        assert _select_driver("/path/to/output.fgb") == "FlatGeobuf"

    def test_unsupported_extension_raises_error(self):
        """Test that unsupported file extensions raise an error."""
        with pytest.raises(ValueError, match="Unsupported file extension"):
            _select_driver("output.geojson")
        with pytest.raises(ValueError, match="Unsupported file extension"):
            _select_driver("output.txt")
        with pytest.raises(ValueError, match="Unsupported file extension"):
            _select_driver("output")


class TestFeatureWriterOutputFormats:
    """Tests for feature_writer with different output formats."""

    def test_write_features_to_gpkg(self, tmp_path, sample_feature, temp_dhmlinje_file):
        """Test writing features to GeoPackage format."""
        output_file = tmp_path / "output.gpkg"
        feature = sample_feature.copy()
        feature["properties"].update(
            {
                "terraen_0": 1.0,
                "terraen_1": 2.0,
                "havkote_0": 1.5,
                "havkote_1": 2.5,
            }
        )
        # Create a FeatureIterator with proper schema
        with fiona.open(temp_dhmlinje_file, "r") as src:
            schema = src.schema.copy()
            schema["properties"].update(
                {
                    "terraen_0": "float:6.2",
                    "terraen_1": "float:6.2",
                    "havkote_0": "float:6.2",
                    "havkote_1": "float:6.2",
                }
            )
        features = FeatureIterator(iter([feature]), schema)
        result = list(feature_writer(str(output_file), features))
        assert len(result) == 1
        assert output_file.exists()

        # Verify written data
        with fiona.open(str(output_file)) as src:
            assert src.driver == "GPKG"
            written_features = list(src)
            assert len(written_features) == 1

    def test_write_features_to_shapefile(self, tmp_path, sample_feature, temp_dhmlinje_file):
        """Test writing features to Shapefile format."""
        output_file = tmp_path / "output.shp"
        feature = sample_feature.copy()
        feature["properties"].update(
            {
                "terraen_0": 1.0,
                "terraen_1": 2.0,
                "havkote_0": 1.5,
                "havkote_1": 2.5,
            }
        )
        # Create a FeatureIterator with proper schema
        with fiona.open(temp_dhmlinje_file, "r") as src:
            schema = src.schema.copy()
            schema["properties"].update(
                {
                    "terraen_0": "float:6.2",
                    "terraen_1": "float:6.2",
                    "havkote_0": "float:6.2",
                    "havkote_1": "float:6.2",
                }
            )
        features = FeatureIterator(iter([feature]), schema)
        result = list(feature_writer(str(output_file), features))
        assert len(result) == 1
        assert output_file.exists()

        # Verify written data
        with fiona.open(str(output_file)) as src:
            assert src.driver == "ESRI Shapefile"
            written_features = list(src)
            assert len(written_features) == 1

    def test_write_features_to_fgb(self, tmp_path, sample_feature, temp_dhmlinje_file):
        """Test writing features to FlatGeobuf format."""
        output_file = tmp_path / "output.fgb"
        feature = sample_feature.copy()
        feature["properties"].update(
            {
                "terraen_0": 1.0,
                "terraen_1": 2.0,
                "havkote_0": 1.5,
                "havkote_1": 2.5,
            }
        )
        # Create a FeatureIterator with proper schema
        with fiona.open(temp_dhmlinje_file, "r") as src:
            schema = src.schema.copy()
            schema["properties"].update(
                {
                    "terraen_0": "float:6.2",
                    "terraen_1": "float:6.2",
                    "havkote_0": "float:6.2",
                    "havkote_1": "float:6.2",
                }
            )
        features = FeatureIterator(iter([feature]), schema)
        result = list(feature_writer(str(output_file), features))
        assert len(result) == 1
        assert output_file.exists()

        # Verify written data
        with fiona.open(str(output_file)) as src:
            assert src.driver == "FlatGeobuf"
            written_features = list(src)
            assert len(written_features) == 1


class TestFeatureFloodedAreaWriterOutputFormats:
    """Tests for feature_flooded_area_writer with different output formats."""

    def test_write_flooded_areas_to_gpkg(self, tmp_path, sample_feature, temp_dhmlinje_file):
        """Test writing flooded areas to GeoPackage format."""
        output_file = tmp_path / "flooded_areas.gpkg"
        feature = sample_feature.copy()
        feature["properties"].update(
            {
                "terraen_0": 1.0,
                "terraen_1": 2.0,
            }
        )
        feature["flooded_area_geom"] = {
            "type": "MultiPolygon",
            "coordinates": [
                [
                    [
                        (701000.0, 6152000.0),
                        (701100.0, 6152000.0),
                        (701100.0, 6152100.0),
                        (701000.0, 6152100.0),
                        (701000.0, 6152000.0),
                    ]
                ]
            ],
        }
        # Create a FeatureIterator with proper schema
        with fiona.open(temp_dhmlinje_file, "r") as src:
            schema = src.schema.copy()
            schema["properties"].update(
                {
                    "terraen_0": "float:6.2",
                    "terraen_1": "float:6.2",
                }
            )
        features = FeatureIterator(iter([feature]), schema)
        result = list(feature_flooded_area_writer(str(output_file), features))
        assert len(result) == 1
        assert output_file.exists()

        # Verify written data
        with fiona.open(str(output_file)) as src:
            assert src.driver == "GPKG"
            written_features = list(src)
            assert len(written_features) == 1
            assert written_features[0]["geometry"]["type"] == "MultiPolygon"

    def test_write_flooded_areas_to_shapefile(self, tmp_path, sample_feature, temp_dhmlinje_file):
        """Test writing flooded areas to Shapefile format."""
        output_file = tmp_path / "flooded_areas.shp"
        feature = sample_feature.copy()
        feature["properties"].update(
            {
                "terraen_0": 1.0,
                "terraen_1": 2.0,
            }
        )
        feature["flooded_area_geom"] = {
            "type": "MultiPolygon",
            "coordinates": [
                [
                    [
                        (701000.0, 6152000.0),
                        (701100.0, 6152000.0),
                        (701100.0, 6152100.0),
                        (701000.0, 6152100.0),
                        (701000.0, 6152000.0),
                    ]
                ]
            ],
        }
        # Create a FeatureIterator with proper schema
        with fiona.open(temp_dhmlinje_file, "r") as src:
            schema = src.schema.copy()
            schema["properties"].update(
                {
                    "terraen_0": "float:6.2",
                    "terraen_1": "float:6.2",
                }
            )
        features = FeatureIterator(iter([feature]), schema)
        result = list(feature_flooded_area_writer(str(output_file), features))
        assert len(result) == 1
        assert output_file.exists()

        # Verify written data
        with fiona.open(str(output_file)) as src:
            assert src.driver == "ESRI Shapefile"
            written_features = list(src)
            assert len(written_features) == 1
            # Shapefiles may convert single-polygon MultiPolygons to Polygons
            assert written_features[0]["geometry"]["type"] in ["Polygon", "MultiPolygon"]
