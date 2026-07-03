export type BalanceState =
  | "green" | "yellow" | "red" | "dynamic" | "idle" | "no_pose" | "low_confidence";
export type BaseKind = "two_feet" | "one_foot" | "none";

export interface Landmark { name: string; x: number; y: number; v: number; }
export interface Point { x: number; y: number; }
export interface Contact { planted: boolean; x: number; y: number; }
export interface Contacts {
  left_foot: Contact; right_foot: Contact; left_hand: Contact; right_hand: Contact;
}
export interface BaseOfSupport { x_min: number; x_max: number; kind: BaseKind; }
export interface Balance { state: BalanceState; offset: number | null; }
export interface Frame {
  i: number; t: number; confidence: number; active: boolean;
  landmarks: Landmark[];
  cog: Point | null;
  contacts: Contacts | null;
  base_of_support: BaseOfSupport | null;
  balance: Balance;
}
export interface VideoMeta {
  path: string; width: number; height: number;
  fps: number; frame_count: number; duration_s: number;
}
export interface ClimbWindow { start_t: number; end_t: number; auto: boolean; }
export interface FloorInfo { y: number; auto: boolean; }
export interface Analysis {
  version: number; video: VideoMeta; params: Record<string, unknown>;
  floor: FloorInfo; climb_window: ClimbWindow; frames: Frame[];
}
export interface Thresholds { yellow: number; red: number; }
