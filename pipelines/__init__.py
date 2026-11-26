"""Data pipelines for Survey Control Cloud (Phase 2).

Pipelines USE the pure engine in ``survey_control_cloud``; they are not
part of it. Network access, raster file formats, and other heavy
dependencies live here so the engine stays importable and testable
standalone.
"""
