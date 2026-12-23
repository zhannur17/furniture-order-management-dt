"""Explicit, artificial inventories for isolated scheduler tests only.

These numbers are not production defaults and are not observations from a
research dataset. Tests which require a calendar must opt in to this fixture.
"""
from app.factory_resources import ACTIVE_STATIONS, describe_resources


def documented_test_resources(*, drying_racks=2, units_per_rack=1):
    return describe_resources({
        'stations': {stage: {'machines': 1, 'workers': 1} for stage in ACTIVE_STATIONS},
        'drying_racks': drying_racks,
        'units_per_rack': units_per_rack,
        'confirmed_by_manager': True,
        'evidence_note': 'TEST FIXTURE ONLY: artificial inventory for isolated scheduler assertions; not real factory data.',
    })
