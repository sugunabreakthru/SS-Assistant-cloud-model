"""
Visualization module for Sakthi Sugars AI Assistant.
Provides automatic chart selection, data normalization, and chart metadata generation.
"""

from .chart_selector import ChartSelector, select_visualization, sanitize_data_for_json

__all__ = ["ChartSelector", "select_visualization", "sanitize_data_for_json"]
