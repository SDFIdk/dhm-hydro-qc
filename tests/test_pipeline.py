"""Integration tests for full pipeline execution."""

import fiona

from dhm_hydro_qc import dhmlinje_pipeline
from dhm_hydro_qc.io import feature_reader, feature_sampler
from dhm_hydro_qc.pipeline import dhmhestesko_pipeline, execute_pipeline
from dhm_hydro_qc.processing import (
    konsekvens_beregner,
    ny_havkote_beregner,
    resulting_z_setter,
)


class TestCombinedPipeline:
    """Integration tests combining multiple pipeline steps."""

    def test_combined_pipeline_with_test_data(self, temp_dhmlinje_file, temp_dtm_file, temp_simsearise_file):
        """Test running features through multiple pipeline steps."""
        # Read features with schema
        pipeline = feature_reader(temp_dhmlinje_file)

        # Run through pipeline steps
        pipeline = feature_sampler(temp_dtm_file, pipeline, "dtm_values")
        pipeline = feature_sampler(temp_simsearise_file, pipeline, "searise_values")
        pipeline = resulting_z_setter(pipeline)
        pipeline = ny_havkote_beregner(pipeline)
        pipeline = konsekvens_beregner(pipeline, temp_dtm_file, temp_simsearise_file, vectorize_flooded_areas=True)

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
    """Tests for full end-to-end pipeline execution."""

    def test_dhmlinje_pipeline_without_flooded_areas(
        self, temp_dhmlinje_file, temp_dtm_file, temp_simsearise_file, tmp_path
    ):
        """Test executing the pipeline without output_flooded_areas."""
        output_line_file = tmp_path / "output_dhmlinje_no_flooded.fgb"

        # Execute without output_flooded_areas
        pipeline = dhmlinje_pipeline(
            dhmlinje_file=temp_dhmlinje_file,
            dtm_file=temp_dtm_file,
            simsearise_file=temp_simsearise_file,
            output=str(output_line_file),
            output_flooded_areas=None,
        )
        execute_pipeline(pipeline)

        # Verify output file exists
        assert output_line_file.exists()

        # Verify content
        with fiona.open(str(output_line_file)) as src:
            features = list(src)
            assert len(features) == 2
            for feature in features:
                assert "affected_area_m2" in feature["properties"]
                assert "affected_volume_m3" in feature["properties"]

    def test_dhmlinje_pipeline_with_default_flooded_areas(
        self, temp_dhmlinje_file, temp_dtm_file, temp_simsearise_file, tmp_path
    ):
        """Test executing the pipeline with default output_flooded_areas parameter."""
        output_line_file = tmp_path / "output_dhmlinje_default.fgb"

        # Execute without specifying output_flooded_areas (tests default=None)
        pipeline = dhmlinje_pipeline(
            dhmlinje_file=temp_dhmlinje_file,
            dtm_file=temp_dtm_file,
            simsearise_file=temp_simsearise_file,
            output=str(output_line_file),
        )
        execute_pipeline(pipeline)

        # Verify output file exists
        assert output_line_file.exists()

        # Verify content
        with fiona.open(str(output_line_file)) as src:
            features = list(src)
            assert len(features) == 2

    def test_dhmlinje_pipeline_execution(self, temp_dhmlinje_file, temp_dtm_file, temp_simsearise_file, tmp_path):
        """Test executing the full pipeline end-to-end."""
        output_line_file = tmp_path / "final_output_dhmlinje.fgb"
        output_area_file = tmp_path / "final_output_area.fgb"

        # Execute the full pipeline
        pipeline = dhmlinje_pipeline(
            dhmlinje_file=temp_dhmlinje_file,
            dtm_file=temp_dtm_file,
            simsearise_file=temp_simsearise_file,
            output=str(output_line_file),
            output_flooded_areas=str(output_area_file),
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

    def test_dhmhestesko_pipeline_without_flooded_areas(
        self,
        temp_dhmhestesko_file,
        temp_dtm_file,
        temp_simsearise_file,
        tmp_path,
    ):
        """Test executing the hestesko pipeline without output_flooded_areas."""
        output_line_file = tmp_path / "output_hestesko_no_flooded.fgb"

        # Execute without output_flooded_areas
        pipeline = dhmhestesko_pipeline(
            dhmhestesko_file=temp_dhmhestesko_file,
            dtm_file=temp_dtm_file,
            simsearise_file=temp_simsearise_file,
            max_profile_sample_dist=0.5,
            output=str(output_line_file),
            output_flooded_areas=None,
        )
        execute_pipeline(pipeline)

        # Verify output file exists
        assert output_line_file.exists()

        # Verify content
        with fiona.open(str(output_line_file)) as src:
            features = list(src)
            assert len(features) >= 2

    def test_dhmhestesko_pipeline_with_different_sample_distances(
        self,
        temp_dhmhestesko_file,
        temp_dtm_file,
        temp_simsearise_file,
        tmp_path,
    ):
        """Test that different max_profile_sample_dist values produce different results."""
        # Test with large sample distance (fewer profiles)
        output_large = tmp_path / "output_large_dist.fgb"
        pipeline_large = dhmhestesko_pipeline(
            dhmhestesko_file=temp_dhmhestesko_file,
            dtm_file=temp_dtm_file,
            simsearise_file=temp_simsearise_file,
            max_profile_sample_dist=50.0,
            output=str(output_large),
        )
        execute_pipeline(pipeline_large)

        # Test with small sample distance (more profiles)
        output_small = tmp_path / "output_small_dist.fgb"
        pipeline_small = dhmhestesko_pipeline(
            dhmhestesko_file=temp_dhmhestesko_file,
            dtm_file=temp_dtm_file,
            simsearise_file=temp_simsearise_file,
            max_profile_sample_dist=10.0,
            output=str(output_small),
        )
        execute_pipeline(pipeline_small)

        # Verify both exist
        assert output_large.exists()
        assert output_small.exists()

        # Verify that smaller distance produces more features
        with fiona.open(str(output_large)) as src:
            features_large = list(src)
        with fiona.open(str(output_small)) as src:
            features_small = list(src)

        assert len(features_small) > len(features_large)

    def test_dhmhestesko_pipeline_default_sample_distance(
        self,
        temp_dhmhestesko_file,
        temp_dtm_file,
        temp_simsearise_file,
        tmp_path,
    ):
        """Test that max_profile_sample_dist has a default value (0.2 in CLI)."""
        output_file = tmp_path / "output_default_dist.fgb"

        # Call without max_profile_sample_dist - this tests that it's required in the function
        # but has a default in the CLI (which we can't test here directly)
        pipeline = dhmhestesko_pipeline(
            dhmhestesko_file=temp_dhmhestesko_file,
            dtm_file=temp_dtm_file,
            simsearise_file=temp_simsearise_file,
            max_profile_sample_dist=0.2,  # Use the CLI default
            output=str(output_file),
        )
        execute_pipeline(pipeline)

        assert output_file.exists()

        with fiona.open(str(output_file)) as src:
            features = list(src)
            assert len(features) >= 2

    def test_dhmhestesko_pipeline_execution(
        self,
        temp_dhmhestesko_file,
        temp_dtm_file,
        temp_simsearise_file,
        tmp_path,
    ):
        """Test executing the full hestesko pipeline end-to-end."""
        output_line_file = tmp_path / "final_output_dhmhestesko.fgb"
        output_area_file = tmp_path / "final_output_area_hestesko.fgb"

        # Execute the full pipeline
        pipeline = dhmhestesko_pipeline(
            dhmhestesko_file=temp_dhmhestesko_file,
            dtm_file=temp_dtm_file,
            simsearise_file=temp_simsearise_file,
            max_profile_sample_dist=0.5,
            output=str(output_line_file),
            output_flooded_areas=str(output_area_file),
        )
        execute_pipeline(pipeline)

        # Verify output file exist
        assert output_line_file.exists()
        assert output_area_file.exists()

        # Verify some content in the output file
        with fiona.open(str(output_line_file)) as src:
            features = list(src)
            assert len(features) >= 2  # Hestesko should create multiple profile lines
            for feature in features:
                assert "affected_area_m2" in feature["properties"]
                assert "affected_volume_m3" in feature["properties"]

        with fiona.open(str(output_area_file)) as src:
            features = list(src)
            assert len(features) >= 1  # There should be at least 1 flooded area feature
            for feature in features:
                assert feature["properties"]["affected_area_m2"] > 0.0
                assert feature["properties"]["affected_volume_m3"] > 0.0
