"""Simple longitudinal vehicle dynamics model (point-mass, forward Euler)."""
RHO_AIR = 1.225  # kg/m^3
G = 9.81         # m/s^2


def simulate(vehicle: dict, throttle: float, duration_s: float, dt: float = 0.1) -> dict:
    m = vehicle["mass_kg"]
    cd, area = vehicle["drag_coeff"], vehicle["frontal_area_m2"]
    crr = vehicle["rolling_resistance"]
    f_max, p_max = vehicle["max_force_n"], vehicle["max_power_w"]

    v = x = energy_j = 0.0
    t_to_100 = None
    trace = []
    for i in range(round(duration_s / dt)):
        t = i * dt
        # Motor: constant force at low speed, constant power at high speed
        f_drive = min(f_max, p_max / max(v, 1.0)) * throttle
        f_drag = 0.5 * RHO_AIR * cd * area * v * v
        f_roll = crr * m * G if v > 0 else 0.0
        a = (f_drive - f_drag - f_roll) / m
        v = max(0.0, v + a * dt)
        x += v * dt
        energy_j += f_drive * v * dt
        if t_to_100 is None and v * 3.6 >= 100:
            t_to_100 = round(t + dt, 2)
        if i % 10 == 0:
            trace.append({"t": round(t, 1), "speed_kmh": round(v * 3.6, 2), "dist_m": round(x, 1)})

    return {
        "top_speed_kmh": round(v * 3.6, 2),
        "distance_m": round(x, 1),
        "energy_kwh": round(energy_j / 3.6e6, 4),
        "time_0_100_s": t_to_100,
        "trace": trace,
    }
