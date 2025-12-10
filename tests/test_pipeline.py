"""Tests for pipeline functions."""

import fiona
import numpy as np
import pytest
import rasterio
from affine import Affine
from rasterio.crs import CRS

from dhm_hydro_qc import dhmlinje_pipeline
from dhm_hydro_qc.geometry import (
    get_raster_aligned_bbox,
    get_raster_in_bbox,
    horseshoe_exploder,
    vectorize_raster,
)
from dhm_hydro_qc.io import (
    feature_flooded_area_writer,
    feature_reader,
    feature_sampler,
    feature_writer,
)
from dhm_hydro_qc.pipeline import execute_pipeline
from dhm_hydro_qc.processing import (
    konsekvens_beregner,
    ny_havkote_beregner,
    resulting_z_setter,
)


@pytest.fixture
def sample_feature():
    """Create a sample GeoJSON feature."""
    return {
        "type": "Feature",
        "geometry": {"type": "LineString", "coordinates": [(701000.0, 6152000.0, 1.0), (701100.0, 6152100.0, 2.0)]},
        "properties": {"id": 1, "kotested": "dhm", "kote": None},
    }


@pytest.fixture
def horseshoe_feature():
    """Create a horseshoe-shaped feature with exactly 4 coordinates."""
    return {
        "type": "Feature",
        "geometry": {
            "type": "LineString",
            "coordinates": [
                (701000.0, 6152000.0),  # A - open side start
                (701000.0, 6152100.0),  # B - closed side start
                (701100.0, 6152100.0),  # C - closed side end
                (701100.0, 6152000.0),  # D - open side end
            ],
        },
        "properties": {"id": 1},
    }


@pytest.fixture
def temp_vector_file(tmp_path):
    """Create a temporary vector file with test features."""
    file_path = tmp_path / "test_features.fgb"
    schema = {
        "geometry": "3D LineString",
        "properties": {
            "id": "int",
            "kotested": "str",
            "kote": "float",
        },
    }
    features = [
        {
            "type": "Feature",
            "geometry": {
                "type": "LineString",
                "coordinates": [(700_010.0, 6_150_050.0, 1.0), (700_090.0, 6_150_050.0, 2.0)],
            },
            "properties": {"id": 1, "kotested": "dhm", "kote": None},
        },
        {
            "type": "Feature",
            "geometry": {"type": "LineString", "coordinates": [(701200.0, 6152200.0, 3.0), (701300.0, 6152300.0, 4.0)]},
            "properties": {"id": 2, "kotested": "kote", "kote": 5.5},
        },
    ]
    with fiona.open(file_path, "w", driver="FlatGeobuf", crs="EPSG:25832", schema=schema) as dst:
        for feature in features:
            dst.write(feature)
    return str(file_path)


@pytest.fixture
def temp_dtm_file(tmp_path):
    """Create a temporary raster file with synthetic DTM data."""
    file_path = tmp_path / "test_dtm.tif"
    # Create a simple 10x10 raster
    data = np.ones((10, 10), dtype=np.float32)
    # Artificial dike structure (sea at right, then a dike, then land)
    # Columns 0-3 has Z = 2.0, columns 4 and 5 has Z = 3.0, columns 6-9 has Z = 1.0
    data[:, 0:4] = 2.0
    data[:, 4:6] = 3.0
    data[:, 6:10] = 1.0

    # Use UTM coordinates matching the test area: 700000, 6150000, 701000, 6150100
    transform = Affine.translation(700000.0, 6150100.0) * Affine.scale(10.0, -10.0)

    with rasterio.open(
        file_path,
        "w",
        driver="GTiff",
        height=10,
        width=10,
        count=1,
        dtype=data.dtype,
        crs=CRS.from_epsg(25832),
        transform=transform,
    ) as dst:
        dst.write(data, 1)
    return str(file_path)


@pytest.fixture
def temp_simsearise_file(tmp_path):
    """Create a temporary raster file with synthetic SIMsearise data."""
    file_path = tmp_path / "test_simsearise.tif"
    # Create a simple 10x10 raster
    data = np.ones((10, 10), dtype=np.float32)
    # Artificial dike structure (sea at right, then a dike, then land)
    # Columns 0-3 has Z = 3.0, columns 4 and 5 has Z = 3.0, columns 6-9 has Z = 1.0
    data[:, 0:4] = 3.0
    data[:, 4:6] = 3.0
    data[:, 6:10] = 1.0

    # Use UTM coordinates matching the test area: around 700000-700100, 6150000-6150100
    transform = Affine.translation(700000.0, 6150100.0) * Affine.scale(10.0, -10.0)

    with rasterio.open(
        file_path,
        "w",
        driver="GTiff",
        height=10,
        width=10,
        count=1,
        dtype=data.dtype,
        crs=CRS.from_epsg(25832),
        transform=transform,
    ) as dst:
        dst.write(data, 1)
    return str(file_path)


class TestFeatureReader:
    """Tests for feature_reader function."""

    def test_read_features(self, temp_vector_file):
        """Test reading features from a file."""
        features = list(feature_reader(temp_vector_file))
        assert len(features) == 2
        assert all(f["type"] == "Feature" for f in features)
        feature_ids = [f["properties"]["id"] for f in features]
        assert sorted(feature_ids) == [1, 2]

    def test_read_geometry(self, temp_vector_file):
        """Test that geometries are correctly read."""
        features = list(feature_reader(temp_vector_file))
        assert features[0]["geometry"]["type"] == "LineString"
        assert len(features[0]["geometry"]["coordinates"]) == 2


class TestHorseshoeExploder:
    """Tests for horseshoe_exploder function."""

    def test_explode_horseshoe(self, horseshoe_feature):
        """Test exploding a horseshoe into multiple lines."""
        features = [horseshoe_feature]
        result = list(horseshoe_exploder(iter(features), max_profile_sample_dist=100.0))
        # Should create at least 2 profile lines
        assert len(result) >= 2
        for feature in result:
            assert feature["geometry"]["type"] == "LineString"
            assert len(feature["geometry"]["coordinates"]) == 2

    def test_invalid_geometry_type(self):
        """Test that non-LineString geometries raise an error."""
        feature = {
            "type": "Feature",
            "geometry": {"type": "Point", "coordinates": [701000.0, 6152000.0]},
            "properties": {},
        }
        with pytest.raises(ValueError, match="Only LineString geometries are supported"):
            list(horseshoe_exploder(iter([feature]), max_profile_sample_dist=100.0))

    def test_invalid_coordinate_count(self):
        """Test that LineStrings without exactly 4 coordinates raise an error."""
        feature = {
            "type": "Feature",
            "geometry": {"type": "LineString", "coordinates": [(701000.0, 6152000.0), (701100.0, 6152100.0)]},
            "properties": {},
        }
        with pytest.raises(ValueError, match="exactly 4 coordinates"):
            list(horseshoe_exploder(iter([feature]), max_profile_sample_dist=100.0))

    def test_invalid_distance_parameter(self, horseshoe_feature):
        """Test that invalid max_profile_sample_dist raises an error."""
        with pytest.raises(ValueError, match="must be a number > 0"):
            list(horseshoe_exploder(iter([horseshoe_feature]), max_profile_sample_dist=-1))


class TestFeatureSampler:
    """Tests for feature_sampler function."""

    def test_sample_raster_values(self, temp_dtm_file, sample_feature):
        """Test sampling raster values at feature coordinates."""
        features = [sample_feature]
        result = list(feature_sampler(temp_dtm_file, iter(features), "raster_values"))
        assert len(result) == 1
        assert "raster_values" in result[0]
        assert isinstance(result[0]["raster_values"], np.ma.MaskedArray)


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
        result = list(resulting_z_setter(iter([feature])))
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
        result = list(resulting_z_setter(iter([feature])))
        assert len(result) == 1
        assert "resulting_z" in result[0]
        np.testing.assert_array_equal(result[0]["resulting_z"], [5.5, 5.5])

    def test_objekt_mode(self):
        """Test resulting_z_setter with kotested='objekt'."""
        feature = {
            "type": "Feature",
            "geometry": {"type": "LineString", "coordinates": [[701000.0, 6152000.0, 1.0], [701100.0, 6152100.0, 2.0]]},
            "properties": {"kotested": "objekt"},
        }
        result = list(resulting_z_setter(iter([feature])))
        assert len(result) == 1
        assert "resulting_z" in result[0]

    def test_invalid_kotested(self):
        """Test that invalid kotested value raises an error."""
        feature = {
            "type": "Feature",
            "geometry": {"type": "LineString", "coordinates": [(701000.0, 6152000.0), (701100.0, 6152100.0)]},
            "properties": {"kotested": "invalid"},
        }
        with pytest.raises(ValueError, match="Unknown kotested value"):
            list(resulting_z_setter(iter([feature])))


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
        result = list(ny_havkote_beregner(iter([feature])))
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
        result = list(ny_havkote_beregner(iter([feature])))[0]
        assert result["properties"]["terraen_0"] == 1.0
        assert result["properties"]["terraen_1"] == 2.0
        assert result["properties"]["havkote_0"] == 3.0
        assert result["properties"]["havkote_1"] == 4.0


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


class TestExecutePipeline:
    """Tests for execute_pipeline function."""

    def test_execute_simple_pipeline(self, sample_feature):
        """Test executing a simple pipeline."""
        features = [sample_feature]
        # Should consume the iterator without errors
        execute_pipeline(iter(features))


class TestFeatureWriter:
    """Tests for feature_writer function."""

    def test_write_features(self, tmp_path, sample_feature, temp_vector_file):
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
        result = list(feature_writer(str(output_file), iter([feature]), temp_vector_file))
        assert len(result) == 1
        assert output_file.exists()

        # Verify written data
        with fiona.open(str(output_file)) as src:
            features = list(src)
            assert len(features) == 1


class TestFeatureFloodedAreaWriter:
    """Tests for feature_flooded_area_writer function."""

    def test_write_flooded_areas(self, tmp_path, sample_feature, temp_vector_file):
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
        result = list(feature_flooded_area_writer(str(output_file), iter([feature]), temp_vector_file))
        assert len(result) == 1
        assert output_file.exists()

    def test_skip_null_flooded_areas(self, tmp_path, sample_feature, temp_vector_file):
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
        result = list(feature_flooded_area_writer(str(output_file), iter([feature]), temp_vector_file))
        assert len(result) == 1
        assert output_file.exists()

        # Verify no features were written
        with fiona.open(str(output_file)) as src:
            features = list(src)
            assert len(features) == 0


class TestKonsekvensBergner:
    """Tests for konsekvens_beregner function."""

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
        result = list(konsekvens_beregner(iter([feature]), temp_dtm_file, temp_simsearise_file))[0]
        assert result["properties"]["affected_area_m2"] == 0.0
        assert result["properties"]["affected_volume_m3"] == 0.0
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
        result = list(konsekvens_beregner(iter([feature]), temp_dtm_file, temp_simsearise_file))[0]
        assert result["properties"]["affected_area_m2"] == 60 * 100  # Top of dike is considered affected too
        assert result["properties"]["affected_volume_m3"] == 40 * 100 * 1
        assert result["flooded_area_geom"] is not None
        assert result["flooded_area_geom"]["type"] == "MultiPolygon"
        assert len(result["flooded_area_geom"]["coordinates"]) >= 1

    def test_combined_pipeline_with_test_data(self, temp_vector_file, temp_dtm_file, temp_simsearise_file):
        """Test running a subset of features through the full pipeline."""
        # Read first 3 features
        all_features = list(feature_reader(temp_vector_file))

        # Run through pipeline steps
        pipeline = iter(all_features)
        pipeline = feature_sampler(temp_dtm_file, pipeline, "dtm_values")
        pipeline = feature_sampler(temp_simsearise_file, pipeline, "searise_values")
        pipeline = resulting_z_setter(pipeline)
        pipeline = ny_havkote_beregner(pipeline)
        pipeline = konsekvens_beregner(pipeline, temp_dtm_file, temp_simsearise_file)

        results = list(pipeline)

        # Verify all features were processed
        assert len(results) == 2  # There are 2 features in the temp_vector_file

        # Check that all expected fields are present
        for result in results:
            assert "terraen_0" in result["properties"]
            assert "terraen_1" in result["properties"]
            assert "max_delta_havkote" in result["properties"]
            assert "affected_area_m2" in result["properties"]
            assert "affected_volume_m3" in result["properties"]
            assert "flooded_area_geom" in result


class TestPipelines:
    """Tests for full pipeline execution."""

    def test_dhmlinje_pipeline_execution(self, temp_vector_file, temp_dtm_file, temp_simsearise_file, tmp_path):
        """Test executing the full pipeline end-to-end."""
        output_line_file = tmp_path / "final_output_dhmlinje.fgb"
        output_area_file = tmp_path / "final_output_area.fgb"

        # Execute the full pipeline
        pipeline = dhmlinje_pipeline(
            dhmlinje_file=temp_vector_file,
            dtm_file=temp_dtm_file,
            simsearise_file=temp_simsearise_file,
            output_consequence_file=str(output_line_file),
            output_area_file=str(output_area_file),
        )
        execute_pipeline(pipeline)

        # Verify output file exist
        assert output_line_file.exists()
        assert output_area_file.exists()

        # Verify some content in the output file
        with fiona.open(str(output_line_file)) as src:
            features = list(src)
            assert len(features) == 2  # There are 2 features in the temp_vector_file
            for feature in features:
                assert "affected_area_m2" in feature["properties"]
                assert "affected_volume_m3" in feature["properties"]

        with fiona.open(str(output_area_file)) as src:
            features = list(src)
            assert len(features) == 1  # There is 1 feature which has flooded area
            for feature in features:
                assert feature["properties"]["affected_area_m2"] > 0.0
                assert feature["properties"]["affected_volume_m3"] > 0.0
