"""Pipeline orchestration for calculating consequences of sea level changes on hydro lines."""

from tqdm import tqdm

from dhm_hydro_qc.geometry import horseshoe_exploder
from dhm_hydro_qc.io import (
    FeatureIterator,
    feature_flooded_area_writer,
    feature_reader,
    feature_sampler,
    feature_writer,
)
from dhm_hydro_qc.processing import (
    konsekvens_beregner,
    ny_havkote_beregner,
    resulting_z_setter,
)


def execute_pipeline(feature_source: FeatureIterator) -> None:
    """Execute the pipeline by consuming the feature source."""
    for _ in tqdm(feature_source, unit="features"):
        pass


def dhmlinje_pipeline(
    dhmlinje_file: str, dtm_file: str, simsearise_file: str, output: str, output_flooded_areas: str | None = None
) -> FeatureIterator:
    """Create a pipeline for processing DHM linje features.

    The pipeline reads features with schema, processes them through multiple steps
    that add properties and update the schema, then writes the results to output files.

    Pipeline is returned as a FeatureIterator and can be executed by iterating over it.

    Args:
        dhmlinje_file: Path to input DHM linje vector file.
        dtm_file: Path to DTM raster file for sampling terrain values.
        simsearise_file: Path to sim-searise raster file for sampling sea level values.
        output: Path to output vector file for processed features.
        output_flooded_areas: Optional path to output vector file for flooded area geometries.
    Returns:
        FeatureIterator for the processed features.
    """
    vectorize_flooded_areas = output_flooded_areas is not None

    pipeline = feature_reader(dhmlinje_file)
    pipeline = feature_sampler(dtm_file, pipeline, "dtm_values")
    pipeline = feature_sampler(simsearise_file, pipeline, "searise_values")
    pipeline = resulting_z_setter(pipeline)
    pipeline = ny_havkote_beregner(pipeline)
    pipeline = konsekvens_beregner(pipeline, dtm_file, simsearise_file, vectorize_flooded_areas)
    pipeline = feature_writer(output, pipeline)
    if vectorize_flooded_areas:
        assert output_flooded_areas is not None  # Ensure mypy knows this is not None. Sigh.
        pipeline = feature_flooded_area_writer(output_flooded_areas, pipeline)
    return pipeline


def dhmhestesko_pipeline(
    dhmhestesko_file: str,
    dtm_file: str,
    simsearise_file: str,
    max_profile_sample_dist: float,
    output: str,
    output_flooded_areas: str | None = None,
) -> FeatureIterator:
    """Create a pipeline for processing DHM hestesko features.

    The pipeline reads features with schema, processes them through multiple steps
    that add properties and update the schema, then writes the results to output files.

    Pipeline is returned as a FeatureIterator and can be executed by iterating over it.

    Args:
        dhmhestesko_file: Path to input DHM hestesko vector file.
        dtm_file: Path to DTM raster file for sampling terrain values.
        simsearise_file: Path to sim-searise raster file for sampling sea level values.
        max_profile_sample_dist: Maximum distance between samples along the horse shoe profile.
        output: Path to output vector file for processed features.
        output_flooded_areas: Optional path to output vector file for flooded area geometries.
    Returns:
        FeatureIterator for the processed features.
    """
    vectorize_flooded_areas = output_flooded_areas is not None

    pipeline = feature_reader(dhmhestesko_file)
    pipeline = horseshoe_exploder(pipeline, max_profile_sample_dist)
    pipeline = feature_sampler(dtm_file, pipeline, "dtm_values")
    pipeline = feature_sampler(simsearise_file, pipeline, "searise_values")
    pipeline = resulting_z_setter(pipeline)
    pipeline = ny_havkote_beregner(pipeline)
    pipeline = konsekvens_beregner(pipeline, dtm_file, simsearise_file, vectorize_flooded_areas)
    pipeline = feature_writer(output, pipeline)
    if vectorize_flooded_areas:
        assert output_flooded_areas is not None  # Ensure mypy knows this is not None
        pipeline = feature_flooded_area_writer(output_flooded_areas, pipeline)
    return pipeline
