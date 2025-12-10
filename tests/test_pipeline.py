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
    """Tests for full end-to-end pipeline execution."""

    def test_dhmlinje_pipeline_execution(self, temp_dhmlinje_file, temp_dtm_file, temp_simsearise_file, tmp_path):
        """Test executing the full pipeline end-to-end."""
        output_line_file = tmp_path / "final_output_dhmlinje.fgb"
        output_area_file = tmp_path / "final_output_area.fgb"

        # Execute the full pipeline
        pipeline = dhmlinje_pipeline(
            dhmlinje_file=temp_dhmlinje_file,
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
