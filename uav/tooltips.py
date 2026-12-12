"""Tooltip texts: which results change when an input changes."""


def _c(text):
    return f"Changing this field will change {text}."


_GEOMETRY_CHAIN = (
    "the design wing loading and wing area, and through them span, chords, tail sizes, "
    "every thrust and power result, battery use, Reynolds numbers, the drag buildup and the static margin"
)

TIPS = {
    # Sidebar / header
    "sync_mtow": "Copies the MTOW and payload mass from the mass sheet into Stage 1.",
    "eta_motor_esc": _c(
        "the P/W constraint curves, the design-point P/W and the required electrical power in Stage 2 "
        "(Stage 4 computes motor and ESC losses itself and does not use this value)"
    ),
    # 1.1 Speeds
    "v_stall": _c(_GEOMETRY_CHAIN + ", plus V_to (= takeoff factor x V_stall) and the V_stall speed used by segments"),
    "k_to": _c("V_to and V_to_avg, the takeoff constraint in Stage 2, the liftoff stall check, and the takeoff "
               "segment's thrust, power and energy"),
    "v_climb": _c(
        "the climb constraint and climb angle, and the distance, thrust, power and energy of segments flying at V_climb"
    ),
    "v_cruise": _c(
        "the cruise constraint, the turn constraint of turns flown at V_cruise, the cruise CL and section cl, Reynolds numbers, and the distance, "
        "thrust, power and energy of segments flying at V_cruise"
    ),
    "climb_rate": _c(
        "the climb constraint and climb angle, and for climbing segments the time needed to reach their end altitude, "
        "and so their fraction, distance, thrust and energy"
    ),
    "v_descent": _c(
        "for descending segments the time needed to reach their end altitude, and so their fraction, distance, "
        "thrust, energy and glide check"
    ),
    "custom_speed_name": "Name of a new speed. Once added it can be selected as v_forward or v_vert in any segment.",
    "custom_speed_value": _c("the value of the new speed; segments that select it will use this speed"),
    "custom_speed_edit": _c("every segment that uses this speed: its distance or climb time, thrust, power and energy"),
    # 1.2 Aircraft
    "target_mtow": _c("the wing area (and all wing and tail geometry), every thrust and power result, CL values, "
                      "stall checks and battery use"),
    "payload_mass_kg": _c("the mass after the drop, and so thrust, power, stall checks and energy of unloaded segments"),
    "s_g": _c("the takeoff constraint in Stage 2, and the takeoff segment's time, distance, thrust and energy"),
    "runway_friction": _c("the takeoff constraint in Stage 2 and the takeoff segment's required thrust"),
    "cl_max_est": _c(_GEOMETRY_CHAIN + ", plus every stall check and the required airfoil cl_max"),
    "rho": _c(_GEOMETRY_CHAIN + ", plus the air density in every segment"),
    "mu_air": _c("the Reynolds numbers in Stages 5, 6 and the drag buildup"),
    "g": _c("the weight, and so wing loading, wing area and every force and power result"),
    "cd0_active": _c("every P/W constraint, the thrust, power and energy of airborne segments, and the drag mismatch check"),
    "cd_to": _c("the takeoff constraint in Stage 2 and the takeoff segment's required thrust"),
    "cl_to": _c("the takeoff constraint in Stage 2 and the takeoff segment's required thrust (through runway friction)"),
    # 1.3 Mission
    "target_flight_time": _c(
        "the effective mission time, and so the time and distance of level segments and the battery use "
        "(climb and descent segments keep their end altitude)"
    ),
    "time_fos": _c(
        "the effective mission time, and so the time and distance of level segments and the battery use "
        "(climb and descent segments keep their end altitude)"
    ),
    "seg_name": "Segment label only. Changing it changes no results.",
    "seg_vfwd": _c("this segment's distance (its time stays), thrust, power, stall check and energy"),
    "seg_vvert": _c("whether this segment climbs or descends, its end altitude (its time stays), and the start "
                    "altitude, thrust and energy of the segments after it"),
    "seg_alt": _c("this segment's time, fraction and distance (the time needed to reach this altitude), "
                  "the start altitude of later segments, air density, thrust and energy"),
    "seg_alt_level": "A level segment ends at its start altitude. Set a vertical speed to climb or descend.",
    "seg_loaded": _c("the mass in this segment (checked = MTOW, unchecked = MTOW minus payload): "
                     "thrust, power, stall check and energy"),
    "seg_ground": _c("how thrust is computed for this segment (acceleration plus runway friction instead of "
                     "steady flight) and its time, which then comes from the takeoff run: 2 x S_g / V_to"),
    "seg_ground_time": "Set by the takeoff run: time = 2 x S_g / V_to and distance = S_g. "
                       "Change S_g, the takeoff factor or V_stall to change it.",
    "seg_frac": _c("this segment's time and distance, its end altitude if it climbs or descends, and its energy"),
    "seg_time": _c("this segment's fraction and distance, its end altitude if it climbs or descends, and its energy"),
    "seg_dist": _c("this segment's time and fraction, its end altitude if it climbs or descends, and its energy"),
    "seg_pbank": _c("this segment's induced drag, thrust, power, energy and stall check, and whether it counts as a "
                    "turn in the Stage 2 turn constraint"),
    "seg_bank": _c("this segment's load factor, induced drag, thrust, power, energy and stall check, and the Stage 2 "
                   "turn constraint if this is the hardest turn in the mission"),
    "seg_remove": "Removes this segment. Later segments then start from the altitude of the segment before it.",
    "add_segment": "Adds a level segment at the end of the mission.",
    "normalize": (
        "Scales the level segments so all fractions add up to 1. Climb and descent segments keep their end altitude."
    ),
    # Stage 2
    "ar": _c("the Oswald efficiency and induced drag factor, every P/W constraint, span and chords, tail sizes, "
             "segment thrust and power, and the airfoil requirements"),
    "max_ws_plot": "Plot axis only. Changing it changes no results.",
    "max_pw_plot": "Plot axis only. Changing it changes no results.",
    # Stage 3
    "batt_s": _c("the battery voltage, and so no-load RPM, every operating point (RPM, current, throttle) and battery use"),
    "batt_cap": _c("the pack energy, battery use and SOC results"),
    "motor_type": "Switches between motor values from the database and values you enter.",
    "motor_choice": _c("KV, resistance, no-load current, limits, the compatible propeller list and every operating point"),
    "kv": _c("the no-load RPM and every operating point (RPM, current, throttle, efficiency) and battery use"),
    "motor_weight": "Shown for reference only. Enter the motor in the mass sheet to include its weight.",
    "max_amp": _c("the motor current limit used in the segment checks and the current preview slider"),
    "max_power": _c("the motor power limit used in the segment checks"),
    "ir_mohm": _c("the motor's resistive losses, and so current, power, efficiency and throttle in every segment, and battery use"),
    "i0": _c("the motor's no-load losses, and so current, power and efficiency in every segment, and battery use"),
    "esc_max_current": _c("the most current the motor can draw, and so the thrust available in every segment, the "
                          "thrust checks and the ESC checks"),
    "eta_esc": _c("the battery-side power and current in every segment, and battery use"),
    "sim_current": "Preview only. Changing it changes no results outside this panel.",
    "prop_type": "Switches between propeller curves from the database and curves you enter.",
    "prop_choice": _c("the propeller diameter and CT/CP curves, and so every operating point and battery use"),
    "prop_dia": _c("the propeller diameter, and so every operating point (RPM, current, efficiency) and battery use"),
    "prop_pitch": "Shown for reference only. The CT and CP curves already describe the pitch.",
    "prop_coef": _c("the propeller curve, and so every operating point (RPM, current, efficiency) and battery use"),
    # Stage 4 / energy
    "thrust_override": _c("this segment's operating point, power, checks and energy (the other columns are calculated)"),
    "reserve_soc": _c("the reserve check, the per-segment battery checks and the reserve line in the plot"),
    "avionics_power": _c("the power, current and energy of every segment, and the final SOC"),
    # Stage 5
    "apply_taper": _c("the root and tip chords, MAC, Reynolds numbers, the spanwise cl distribution, "
                      "the horizontal tail area (through MAC), the wing AC and the static margin"),
    "taper": _c("the root and tip chords, MAC, Reynolds numbers, the spanwise cl distribution, "
                "the horizontal tail area (through MAC), the wing AC and the static margin"),
    "x_le_wing": _c("the wing aerodynamic center, the neutral point and the static margin"),
    "re_tip_threshold": "Warning threshold only. Changing it changes no results.",
    # Stage 7
    "l_h": _c("the horizontal tail area and chords, the neutral point, the static margin and the tail drag"),
    "v_h": _c("the horizontal tail area and chords, the neutral point, the static margin and the tail drag"),
    "ar_h": _c("the horizontal tail span and chords (its area stays the same)"),
    "b_h": _c("the horizontal tail aspect ratio and chords (its area stays the same)"),
    "taper_h": _c("the horizontal tail root and tip chords and MAC"),
    "l_v": _c("the vertical tail area and chords, and the tail drag"),
    "v_v": _c("the vertical tail area and chords, and the tail drag"),
    "ar_v": _c("the vertical tail height and chords (its area stays the same)"),
    "b_v": _c("the vertical tail aspect ratio and chords (its area stays the same)"),
    "taper_v": _c("the vertical tail root and tip chords and MAC"),
    # Competition
    "t1_altitude": _c("the Task 1 climb, the altitude check and the Task 1 time and battery use"),
    "t1_bank": _c("the Task 1 turn radius around the poles, the figure-eight lap length and number of laps, "
                  "the area check, and the Task 1 thrust, stall check and battery use"),
    # Stability
    "sm_range": "Pass/fail limits only. Changing them changes no results.",
    "tail_eff": _c("the neutral point and the static margin before and after the drop"),
    # Drag buildup
    "fuse_len": _c("the fuselage wetted area, Reynolds number, skin friction, fineness ratio, form factor and "
                   "fuselage CD0, and the total buildup CD0"),
    "fuse_dia": _c("the fuselage wetted area, fineness ratio, form factor and fuselage CD0, and the total buildup CD0"),
    "boom_len": _c("the tail boom's wetted area and Reynolds number, its CD0 and the total buildup CD0 (0 = no boom)"),
    "boom_dia": _c("the tail boom's wetted area and form factor, its CD0 and the total buildup CD0"),
    "wing_q": _c("the wing's CD0 and the total buildup CD0. Typical: 1.0 for a high or mid wing with a fillet, "
                 "1.1 to 1.4 for a low wing"),
    "tail_q": _c("the tails' CD0 and the total buildup CD0. Typical: 1.03 to 1.08 for a conventional tail"),
    "misc_drag_pct": _c("the allowance for antennas, pitot, camera, screws, gaps and leakage, and the total buildup "
                        "CD0. Typical for small UAVs: 10 to 25%"),
    "cd_wing_airfoil": _c("the wing profile CD0 and the total buildup CD0"),
    "cd_tail_airfoil": _c("the tail profile CD0 and the total buildup CD0"),
    "gear_area": _c("the landing gear CD and the total buildup CD0"),
    "update_cd0": "Copies the buildup CD0 into Stage 1. Every P/W, thrust, power and energy result then updates.",
}
