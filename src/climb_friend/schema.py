"""Pydantic models for analysis.json — the contract with the viewer/export."""

from typing import Literal

from pydantic import BaseModel

BalanceState = Literal["green", "yellow", "red", "dynamic", "idle", "no_pose", "low_confidence"]
BaseKind = Literal["two_feet", "one_foot", "none"]


class Point(BaseModel):
    x: float
    y: float


class Contact(BaseModel):
    planted: bool
    x: float
    y: float


class Contacts(BaseModel):
    left_foot: Contact
    right_foot: Contact
    left_hand: Contact
    right_hand: Contact


class BaseOfSupport(BaseModel):
    x_min: float
    x_max: float
    kind: BaseKind


class Balance(BaseModel):
    state: BalanceState
    offset: float | None = None


class Frame(BaseModel):
    i: int
    t: float
    confidence: float
    active: bool
    # Per-frame [x, y] in normalized coords, ordered to match `landmark_names`.
    landmarks: list[tuple[float, float]]
    cog: Point | None
    contacts: Contacts | None
    base_of_support: BaseOfSupport | None
    balance: Balance


class VideoMeta(BaseModel):
    path: str
    width: int
    height: int
    fps: float
    frame_count: int
    duration_s: float


class FloorInfo(BaseModel):
    y: float
    auto: bool = True


class ClimbWindow(BaseModel):
    start_t: float
    end_t: float
    auto: bool = True


class Analysis(BaseModel):
    version: int = 1
    video: VideoMeta
    params: dict
    floor: FloorInfo
    climb_window: ClimbWindow
    # Body-part name for each landmark index, declared once (not per frame).
    landmark_names: list[str]
    frames: list[Frame]
