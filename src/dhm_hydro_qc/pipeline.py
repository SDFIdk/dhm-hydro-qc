"""Pipeline for calculating consequences of sea level changes on hydro lines."""

from collections.abc import Generator, Iterator
from typing import Any

import fiona
import numpy as np
import numpy.typing as npt
import rasterio
import rasterio.features
from affine import Affine
from rasterio import DatasetReader
from tqdm import tqdm


def feature_reader(file_path: str) -> Generator[dict[str, Any], None, None]:
    """Read vector features from a file using fiona."""
    with fiona.open(file_path, "r") as src:
        for feature in src:
            yield feature.__geo_interface__


def horseshoe_exploder(
    feature_source: Iterator[dict[str, Any]], max_profile_sample_dist: int | float
) -> Generator[dict[str, Any], None, None]:
    """Explode horse shoe shaped features into a set of separate line features.
    A horse shoe is defined as a horse shoe shaped linestring with exactly 4 points."""
    # See https://www.geodanmark.nu/Spec6/HTML5/DK/Spec602DK-ALT%20UPLOAD/StartHer.htm#GEDS6-DK/3.9.1%20DHMHestesko.htm?TocPath=3.9%2520DHMTilpasningslag%257C_____1
    # Based on https://github.com/SDFIdk/dhm-hydro-adjust

    if not isinstance(max_profile_sample_dist, (int | float)) or max_profile_sample_dist <= 0:
        raise ValueError("max_profile_sample_dist must be a number > 0")

    for feature in feature_source:
        # Assert linestring with exactly 4 coordinates
        if feature["geometry"]["type"] != "LineString":
            raise ValueError(
                f"Only LineString geometries are supported for horse shoe exploder. "
                f"Got type {feature['geometry']['type']}"
            )
        coords = feature["geometry"]["coordinates"]
        if len(coords) != 4:
            raise ValueError(
                f"Only LineString geometries with exactly 4 coordinates are supported "
                f"for horse shoe exploder. Got length {len(feature['geometry']['coordinates'])}"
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
            yield line_feature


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


def resulting_z_setter(
    feature_source: Iterator[dict[str, Any]], attach_as: str = "resulting_z"
) -> Generator[dict[str, Any], None, None]:
    """Set resulting Z values from sampled data."""
    for feature in feature_source:
        kotested = feature["properties"]["kotested"].lower()
        if kotested == "dhm":
            resulting_z = feature["dtm_values"].filled(0)  # fill nodata with 0
        elif kotested == "kote":
            # Use property 'kote' and make nparray of same length as number of coordinates
            kote = feature["properties"]["kote"]
            if kote is None:
                print("ERROR: kote is None for feature:", feature)
                continue
            resulting_z = np.full(len(feature["geometry"]["coordinates"]), kote)
        elif kotested == "objekt":
            resulting_z = np.array(list(feature["geometry"]["coordinates"]))
        else:  # error
            raise ValueError(f"Unknown kotested value: {kotested}")

        feature[attach_as] = resulting_z
        yield feature


def ny_havkote_beregner(feature_source: Iterator[dict[str, Any]]) -> Generator[dict[str, Any], None, None]:
    """Calculate sea level (havkote) values for features."""
    for feature in feature_source:
        resulting_z = feature["resulting_z"]
        searise_values = feature["searise_values"].filled(0)  # sim-searise har nodata i havet. Sæt til kote 0.
        terraen_0 = resulting_z[0]
        terraen_1 = resulting_z[-1]
        havkote_0 = searise_values[0]
        havkote_1 = searise_values[-1]
        ny_havkote_0 = min(havkote_0, max(terraen_0, terraen_1, havkote_1))
        ny_havkote_1 = min(havkote_1, max(terraen_0, terraen_1, havkote_0))
        delta_havkote_0 = havkote_0 - ny_havkote_0
        delta_havkote_1 = havkote_1 - ny_havkote_1
        max_delta_havkote = max(delta_havkote_0, delta_havkote_1)

        # Tilføj konsekvens oplysninger til feature
        decimals = 2  # Round to 2 decimals
        feature["properties"]["terraen_0"] = round(float(terraen_0), decimals)
        feature["properties"]["terraen_1"] = round(float(terraen_1), decimals)
        feature["properties"]["havkote_0"] = round(float(havkote_0), decimals)
        feature["properties"]["havkote_1"] = round(float(havkote_1), decimals)
        feature["properties"]["ny_havkote_0"] = round(float(ny_havkote_0), decimals)
        feature["properties"]["ny_havkote_1"] = round(float(ny_havkote_1), decimals)
        feature["properties"]["delta_havkote_0"] = round(float(delta_havkote_0), decimals)
        feature["properties"]["delta_havkote_1"] = round(float(delta_havkote_1), decimals)
        feature["properties"]["max_delta_havkote"] = round(float(max_delta_havkote), decimals)
        yield feature


def konsekvens_beregner(
    feature_source: Iterator[dict[str, Any]], dtm_raster: str, searise_raster: str
) -> Generator[dict[str, Any], None, None]:
    """Estimate area and volume consequences for features."""
    bbox_size = 2000  # side length of bbox around line to sample raster
    with (
        rasterio.open(dtm_raster) as dtm_src,
        rasterio.open(searise_raster) as searise_src,
    ):
        for f in feature_source:
            # only calculate if max_delta_havkote > 0
            if f["properties"]["max_delta_havkote"] <= 0:
                f["properties"]["affected_area_m2"] = 0.0
                f["properties"]["affected_volume_m3"] = 0.0
                f["flooded_area_geom"] = None
                yield f
                continue
            # Array ix for den ende, som har den højeste havkote ændring
            ix = 0 if f["properties"]["delta_havkote_0"] >= f["properties"]["delta_havkote_1"] else -1
            # Coordinate for den ende
            coord = f["geometry"]["coordinates"][ix]
            # Eksisterende Havkote for den side, hvor der sker en ændring
            existing_havkote = f["searise_values"][ix]
            # Nye havkote for den side, hvor der sker en ændring
            new_havkote = f["properties"]["ny_havkote_0"] if ix == 0 else f["properties"]["ny_havkote_1"]
            # Hent eksisterende havkoter i "et område omkring" linjen
            aligned_bbox = get_raster_aligned_bbox(searise_src, coord, bbox_size)
            searise_array, searise_array_transform = get_raster_in_bbox(searise_src, aligned_bbox)
            # Hvor mange celler har havkote == existing_havkote
            # (vi antager, at alle områder med samme havkote som linjens havkote bliver påvirket)
            affected_cells = searise_array == existing_havkote
            # Areal pr celle
            cell_area = abs(searise_src.transform.a * searise_src.transform.e)  # pixel width * pixel height
            affected_area_m2 = np.sum(affected_cells) * cell_area
            # Hent eksisterende terrænkoter i samme område
            dtm_array, dtm_array_transform = get_raster_in_bbox(dtm_src, aligned_bbox)
            # Kontroller at transforms matcher og dermed giver mening at sammenligne arrays 1:1
            if not searise_array_transform.almost_equals(dtm_array_transform):
                raise ValueError(
                    f"Transforms for searise and dtm do not match {searise_array_transform} vs {dtm_array_transform}"
                )
            # Beregn volumen som sum af (gammel havkote - max(terrænkote, new_havkote)) for alle påvirkede celler
            affected_volume_m3 = np.sum(
                (searise_array - np.maximum(dtm_array, new_havkote))[affected_cells] * cell_area
            )

            # Vectoriser affected area
            flooded_area_geom = vectorize_raster(affected_cells, searise_array_transform)

            # Tilføj konsekvens oplysninger til feature
            f["properties"]["affected_area_m2"] = round(float(affected_area_m2), 2)
            f["properties"]["affected_volume_m3"] = round(float(affected_volume_m3), 2)

            # Rasteriser og tilføj til feature
            f["flooded_area_geom"] = flooded_area_geom

            yield f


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
    """Get raster values in a bbox. BBox is aligned to raster pixels."""
    window = rasterio.windows.from_bounds(*bbox, transform=raster_src.transform)
    window = window.round()
    array = raster_src.read(1, window=window, masked=True)
    return array, rasterio.windows.transform(window, raster_src.transform)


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


def execute_pipeline(feature_source: Iterator[dict[str, Any]]) -> None:
    """Execute the pipeline by consuming the feature source."""
    for _ in tqdm(feature_source, unit="features"):
        pass


# # Main execution block
# if __name__ == "__main__":
#     pipeline = feature_reader(DHMLINJE_FILE)
#     pipeline = feature_sampler(DTM_FILE, pipeline, "dtm_values")
#     pipeline = feature_sampler(SIMSEARISE_FILE, pipeline, "searise_values")
#     pipeline = resulting_z_setter(pipeline)
#     pipeline = ny_havkote_beregner(pipeline)
#     pipeline = konsekvens_beregner(pipeline, DTM_FILE, SIMSEARISE_FILE)
#     pipeline = feature_writer(OUTPUT_CONSEQUENCE_FILE, pipeline)
#     pipeline = feature_flooded_area_writer(OUTPUT_AREA_FILE, pipeline)
#     execute_pipeline(pipeline)
