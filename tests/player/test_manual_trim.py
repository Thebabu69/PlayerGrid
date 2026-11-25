from pathlib import Path
import pytest
from src.runtime.video_trim import calculate_remove_intervals


def test_calculate_remove_intervals_remove_mode():
    """Im Modus 'remove' werden die angegebenen Abschnitte direkt zurückgegeben (inkl. Merging)."""
    total_duration = 100.0
    intervals = [(10.0, 20.0), (18.0, 30.0), (50.0, 60.0)]
    
    result = calculate_remove_intervals(total_duration, intervals, mode="remove")
    assert result == [(10.0, 30.0), (50.0, 60.0)]


def test_calculate_remove_intervals_keep_mode():
    """Im Modus 'keep' werden die Intervalle gegen [0.0, total_duration] invertiert."""
    total_duration = 100.0
    # Benutzer will behalten: [10.0 bis 30.0] und [60.0 bis 80.0]
    # Entfernt werden muss: [0.0 bis 10.0], [30.0 bis 60.0], [80.0 bis 100.0]
    intervals = [(10.0, 30.0), (60.0, 80.0)]
    
    result = calculate_remove_intervals(total_duration, intervals, mode="keep")
    assert result == [(0.0, 10.0), (30.0, 60.0), (80.0, 100.0)]


def test_calculate_remove_intervals_keep_entire_video():
    """Wenn im Modus 'keep' das gesamte Video markiert wird, gibt es keine Entfernungsabschnitte."""
    total_duration = 50.0
    intervals = [(0.0, 50.0)]
    
    result = calculate_remove_intervals(total_duration, intervals, mode="keep")
    assert result == []


def test_calculate_remove_intervals_clamps_to_duration():
    """Intervalle jenseits der Gesamtdauer oder unter 0 werden geclampt."""
    total_duration = 40.0
    intervals = [(-5.0, 15.0), (35.0, 50.0)]
    
    result = calculate_remove_intervals(total_duration, intervals, mode="remove")
    assert result == [(0.0, 15.0), (35.0, 40.0)]
