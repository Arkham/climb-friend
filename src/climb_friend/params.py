"""Analysis parameters (every knob, for reproducibility). Matches the spec."""

from dataclasses import asdict, dataclass, field


@dataclass
class Params:
    pose_model: str = "mediapipe_pose_heavy"
    contact_speed_threshold: float = 0.3  # body-scale units / second (calibrated on real footage)
    contact_hysteresis_s: float = 0.15
    confidence_threshold: float = 0.6
    balance_thresholds: dict = field(default_factory=lambda: {"yellow": 0.15, "red": 0.35})
    floor: dict = field(
        default_factory=lambda: {"margin": 0.05, "min_climb_s": 1.0, "hysteresis_s": 0.3}
    )
    smoothing: dict = field(
        default_factory=lambda: {"min_cutoff": 1.0, "beta": 0.007, "d_cutoff": 1.0}
    )

    def as_dict(self) -> dict:
        return asdict(self)
