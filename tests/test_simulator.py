from app.main import VehicleIn
from app.simulator import simulate

V = VehicleIn().model_dump()


def test_zero_throttle_stays_still():
    assert simulate(V, 0.0, 10)["top_speed_kmh"] == 0


def test_full_throttle_reaches_100():
    r = simulate(V, 1.0, 30)
    assert r["time_0_100_s"] is not None and r["time_0_100_s"] < 15


def test_heavier_vehicle_is_slower():
    heavy = {**V, "mass_kg": 6000}
    assert simulate(heavy, 1.0, 30)["top_speed_kmh"] < simulate(V, 1.0, 30)["top_speed_kmh"]


def test_fractional_duration_does_not_drop_step():
    assert simulate(V, 1.0, 0.3)["distance_m"] > simulate(V, 1.0, 0.2)["distance_m"]
