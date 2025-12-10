"""Shared pytest fixtures for all test modules."""

import fiona
import numpy as np
import pytest
import rasterio
from affine import Affine
from rasterio.crs import CRS


@pytest.fixture
def sample_feature():
    """Create a sample GeoJSON feature."""
    return {
        "type": "Feature",
        "geometry": {"type": "LineString", "coordinates": [(700001.0, 6150001.0, 1.0), (700099.0, 6150001.0, 2.0)]},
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
def temp_dhmlinje_file(tmp_path):
    """Create a temporary vector file with test dhmlinje features."""
    file_path = tmp_path / "test_dhmlinje.fgb"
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
                # Cuts through dike in test DTM
                "coordinates": [
                    (700_010.0, 6_150_050.0, 1.0),
                    (700_090.0, 6_150_050.0, 2.0),
                ],
            },
            "properties": {"id": 1, "kotested": "dhm", "kote": None},
        },
        {
            "type": "Feature",
            "geometry": {
                "type": "LineString",
                "coordinates": [(700_001.0, 6_150_001.0, 3.0), (700_001.0, 6_150_099.0, 4.0)],
            },
            "properties": {"id": 2, "kotested": "kote", "kote": 5.5},
        },
    ]
    with fiona.open(file_path, "w", driver="FlatGeobuf", crs="EPSG:25832", schema=schema) as dst:
        for feature in features:
            dst.write(feature)
    return str(file_path)


@pytest.fixture
def temp_dhmhestesko_file(tmp_path):
    """Create a temporary vector file with test dhmhestesko features."""
    file_path = tmp_path / "test_dhmhestesko.fgb"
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
                # Cuts through dike in test DTM
                "coordinates": [
                    (700_010.0, 6_150_030.0, -999),
                    (700_090.0, 6_150_030.0, -999),
                    (700_090.0, 6_150_050.0, -999),
                    (700_010.0, 6_150_050.0, -999),
                ],
            },
            "properties": {"id": 1, "kotested": "dhm", "kote": None},
        }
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

    # Set top right cell to nodata
    data[0, 9] = -9999.0

    # Use UTM coordinates matching the test area: 700000, 6150000, 700100, 6150100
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
        nodata=-9999.0,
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
