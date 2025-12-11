"""Tests for processing functions (resulting_z_setter, ny_havkote_beregner, konsekvens_beregner)."""

import numpy as np
import pytest

from dhm_hydro_qc.io import FeatureIterator
from dhm_hydro_qc.processing import (
    konsekvens_beregner,
    ny_havkote_beregner,
    resulting_z_setter,
)


class TestResultingZSetter:
    """Tests for resulting_z_setter function."""

    def test_dhm_mode(self):
        """Test resulting_z_setter with kotested='dhm'."""
        feature = {
            "type": "Feature",
            "geometry": {"type": "LineString", "coordinates": [(701000.0, 6152000.0), (701100.0, 6152100.0)]},
            "properties": {"kotested": "DHM"},
            "dtm_values": np.ma.array([1.0, 2.0]),
        }
        schema = {"geometry": "LineString", "properties": {"kotested": "str"}}
        features = FeatureIterator(iter([feature]), schema)
        result = list(resulting_z_setter(features))
        assert len(result) == 1
        assert "resulting_z" in result[0]
        np.testing.assert_array_equal(result[0]["resulting_z"], [1.0, 2.0])

    def test_kote_mode(self):
        """Test resulting_z_setter with kotested='kote'."""
        feature = {
            "type": "Feature",
            "geometry": {"type": "LineString", "coordinates": [(701000.0, 6152000.0), (701100.0, 6152100.0)]},
            "properties": {"kotested": "kote", "kote": 5.5},
        }
        schema = {"geometry": "LineString", "properties": {"kotested": "str", "kote": "float"}}
        features = FeatureIterator(iter([feature]), schema)
        result = list(resulting_z_setter(features))
        assert len(result) == 1
        assert "resulting_z" in result[0]
        np.testing.assert_array_equal(result[0]["resulting_z"], [5.5, 5.5])

    def test_objekt_mode(self):
        """Test resulting_z_setter with kotested='objekt'."""
        feature = {
            "type": "Feature",
            "geometry": {"type": "LineString", "coordinates": [[701000.0, 6152000.0, 3.0], [701100.0, 6152100.0, 7.0]]},
            "properties": {"kotested": "objekt"},
        }
        schema = {"geometry": "LineString", "properties": {"kotested": "str"}}
        features = FeatureIterator(iter([feature]), schema)
        result = list(resulting_z_setter(features))
        assert len(result) == 1
        assert "resulting_z" in result[0]
        np.testing.assert_array_equal(result[0]["resulting_z"], [3.0, 7.0])

    def test_invalid_kotested(self):
        """Test that invalid kotested value raises an error."""
        feature = {
            "type": "Feature",
            "geometry": {"type": "LineString", "coordinates": [(701000.0, 6152000.0), (701100.0, 6152100.0)]},
            "properties": {"kotested": "invalid"},
        }
        schema = {"geometry": "LineString", "properties": {"kotested": "str"}}
        features = FeatureIterator(iter([feature]), schema)
        with pytest.raises(ValueError, match="Unknown kotested value"):
            list(resulting_z_setter(features))


class TestNyHavkoteBeregner:
    """Tests for ny_havkote_beregner function."""

    def test_calculate_havkote(self):
        """Test sea level calculation."""
        feature = {
            "type": "Feature",
            "geometry": {"type": "LineString", "coordinates": [(701000.0, 6152000.0), (701100.0, 6152100.0)]},
            "properties": {},
            "resulting_z": np.array([1.0, 2.0]),
            "searise_values": np.ma.array([1.5, 2.5]),
        }
        schema = {"geometry": "LineString", "properties": {}}
        features = FeatureIterator(iter([feature]), schema)
        result = list(ny_havkote_beregner(features))
        assert len(result) == 1
        assert "terraen_0" in result[0]["properties"]
        assert "terraen_1" in result[0]["properties"]
        assert "havkote_0" in result[0]["properties"]
        assert "havkote_1" in result[0]["properties"]
        assert "ny_havkote_0" in result[0]["properties"]
        assert "ny_havkote_1" in result[0]["properties"]
        assert "max_delta_havkote" in result[0]["properties"]

    def test_havkote_values(self):
        """Test specific havkote calculation values."""
        feature = {
            "type": "Feature",
            "geometry": {"type": "LineString", "coordinates": [(701000.0, 6152000.0), (701100.0, 6152100.0)]},
            "properties": {},
            "resulting_z": np.array([1.0, 2.0]),
            "searise_values": np.ma.array([3.0, 4.0]),
        }
        schema = {"geometry": "LineString", "properties": {}}
        features = FeatureIterator(iter([feature]), schema)
        result = list(ny_havkote_beregner(features))[0]
        assert result["properties"]["terraen_0"] == 1.0
        assert result["properties"]["terraen_1"] == 2.0
        assert result["properties"]["havkote_0"] == 3.0
        assert result["properties"]["havkote_1"] == 4.0


class TestKonsekvensBeregner:
    """Tests for konsekvens_beregner function."""

    def test_vectorize_flooded_areas_false(self, temp_dtm_file, temp_simsearise_file):
        """Test that flooded_area_geom is not added when vectorize_flooded_areas=False."""
        feature = {
            "type": "Feature",
            "geometry": {"type": "LineString", "coordinates": [(700001.0, 6150050.0), (700099.0, 6150050.0)]},
            "properties": {
                "delta_havkote_0": 1.0,
                "delta_havkote_1": 0.0,
                "max_delta_havkote": 1.0,
                "ny_havkote_0": 2.0,
                "ny_havkote_1": 1.0,
            },
            "searise_values": np.ma.array([3.0, 1.0]),
        }
        schema = {
            "geometry": "LineString",
            "properties": {
                "delta_havkote_0": "float",
                "delta_havkote_1": "float",
                "max_delta_havkote": "float",
                "ny_havkote_0": "float",
                "ny_havkote_1": "float",
            },
        }
        features = FeatureIterator(iter([feature]), schema)
        result = list(
            konsekvens_beregner(features, temp_dtm_file, temp_simsearise_file, vectorize_flooded_areas=False)
        )[0]
        # Should still calculate consequences
        assert result["properties"]["affected_area_m2"] == 60 * 100
        assert result["properties"]["affected_volume_m3"] == 40 * 100 * 1
        # But should not add flooded_area_geom
        assert "flooded_area_geom" not in result

    def test_vectorize_flooded_areas_true(self, temp_dtm_file, temp_simsearise_file):
        """Test that flooded_area_geom is added when vectorize_flooded_areas=True."""
        feature = {
            "type": "Feature",
            "geometry": {"type": "LineString", "coordinates": [(700001.0, 6150050.0), (700099.0, 6150050.0)]},
            "properties": {
                "delta_havkote_0": 1.0,
                "delta_havkote_1": 0.0,
                "max_delta_havkote": 1.0,
                "ny_havkote_0": 2.0,
                "ny_havkote_1": 1.0,
            },
            "searise_values": np.ma.array([3.0, 1.0]),
        }
        schema = {
            "geometry": "LineString",
            "properties": {
                "delta_havkote_0": "float",
                "delta_havkote_1": "float",
                "max_delta_havkote": "float",
                "ny_havkote_0": "float",
                "ny_havkote_1": "float",
            },
        }
        features = FeatureIterator(iter([feature]), schema)
        result = list(konsekvens_beregner(features, temp_dtm_file, temp_simsearise_file, vectorize_flooded_areas=True))[
            0
        ]
        # Should calculate consequences
        assert result["properties"]["affected_area_m2"] == 60 * 100
        assert result["properties"]["affected_volume_m3"] == 40 * 100 * 1
        # And should add flooded_area_geom
        assert "flooded_area_geom" in result
        assert result["flooded_area_geom"] is not None
        assert result["flooded_area_geom"]["type"] == "MultiPolygon"

    def test_vectorize_flooded_areas_default(self, temp_dtm_file, temp_simsearise_file):
        """Test that vectorize_flooded_areas defaults to False."""
        feature = {
            "type": "Feature",
            "geometry": {"type": "LineString", "coordinates": [(700001.0, 6150050.0), (700099.0, 6150050.0)]},
            "properties": {
                "delta_havkote_0": 1.0,
                "delta_havkote_1": 0.0,
                "max_delta_havkote": 1.0,
                "ny_havkote_0": 2.0,
                "ny_havkote_1": 1.0,
            },
            "searise_values": np.ma.array([3.0, 1.0]),
        }
        schema = {
            "geometry": "LineString",
            "properties": {
                "delta_havkote_0": "float",
                "delta_havkote_1": "float",
                "max_delta_havkote": "float",
                "ny_havkote_0": "float",
                "ny_havkote_1": "float",
            },
        }
        features = FeatureIterator(iter([feature]), schema)
        # Call without vectorize_flooded_areas parameter
        result = list(konsekvens_beregner(features, temp_dtm_file, temp_simsearise_file))[0]
        # Should calculate consequences
        assert result["properties"]["affected_area_m2"] == 60 * 100
        # But should not add flooded_area_geom
        assert "flooded_area_geom" not in result

    def test_no_consequence_when_max_delta_zero(self, temp_dtm_file, temp_simsearise_file):
        """Test that no consequence is calculated when max_delta_havkote is 0."""
        feature = {
            "type": "Feature",
            "geometry": {"type": "LineString", "coordinates": [(700001.0, 6150050.0), (700099.0, 6150050.0)]},
            "properties": {
                "delta_havkote_0": 0.0,
                "delta_havkote_1": 0.0,
                "max_delta_havkote": 0.0,
                "ny_havkote_0": 3.0,
                "ny_havkote_1": 1.0,
            },
            "searise_values": np.ma.array([1.0, 1.0]),
        }
        schema = {
            "geometry": "LineString",
            "properties": {
                "delta_havkote_0": "float",
                "delta_havkote_1": "float",
                "max_delta_havkote": "float",
                "ny_havkote_0": "float",
                "ny_havkote_1": "float",
            },
        }
        features = FeatureIterator(iter([feature]), schema)
        result = list(
            konsekvens_beregner(features, temp_dtm_file, temp_simsearise_file, vectorize_flooded_areas=False)
        )[0]
        assert result["properties"]["affected_area_m2"] == 0.0
        assert result["properties"]["affected_volume_m3"] == 0.0
        # flooded_area_geom is always set to None when max_delta_havkote <= 0
        assert result["flooded_area_geom"] is None

    def test_consequence_calculation_when_delta(self, temp_dtm_file, temp_simsearise_file):
        """Test consequence calculation with real test data."""
        feature = {
            "type": "Feature",
            "geometry": {"type": "LineString", "coordinates": [(700001.0, 6150050.0), (700099.0, 6150050.0)]},
            "properties": {
                "delta_havkote_0": 1.0,  # From 3.0m to 2.0m
                "delta_havkote_1": 0.0,
                "max_delta_havkote": 1.0,
                "ny_havkote_0": 2.0,
                "ny_havkote_1": 1.0,
            },
            "searise_values": np.ma.array([3.0, 1.0]),
        }
        schema = {
            "geometry": "LineString",
            "properties": {
                "delta_havkote_0": "float",
                "delta_havkote_1": "float",
                "max_delta_havkote": "float",
                "ny_havkote_0": "float",
                "ny_havkote_1": "float",
            },
        }
        features = FeatureIterator(iter([feature]), schema)
        result = list(konsekvens_beregner(features, temp_dtm_file, temp_simsearise_file, vectorize_flooded_areas=True))[
            0
        ]
        assert result["properties"]["affected_area_m2"] == 60 * 100  # Top of dike is considered affected too
        assert result["properties"]["affected_volume_m3"] == 40 * 100 * 1
        assert result["flooded_area_geom"] is not None
        assert result["flooded_area_geom"]["type"] == "MultiPolygon"
        assert len(result["flooded_area_geom"]["coordinates"]) >= 1
