// How a reader moves the 3D satellite view (plan 03). The canvas has CSS
// touch-action: pan-y, so the browser, not this file, owns every vertical
// swipe and scrolls the page at once. A one finger touch that starts sideways
// turns the mountain; one that starts up or down is left to the page. Two
// fingers pinch to zoom, or move up or down together to tilt. A mouse drag
// turns and tilts. The wheel scrolls the page; only Ctrl or Cmd with it, or a
// trackpad pinch (sent as Ctrl and wheel, or as Safari's gesture events),
// zooms. Arrow keys turn it when it has focus.

import {
  oneFingerIntent,
  TOUCH_INTENT,
  type TouchIntent,
  twoFingerIntent,
} from "../lib/mountain3d";
import { MOUNTAIN_3D } from "../lib/settings";

export interface Moves {
  stop: () => void; // a reader took hold: any animation stops
  turnBy: (degrees: number) => void;
  tiltBy: (degrees: number) => void;
  zoomBy: (factor: number) => void; // above 1 comes closer
  turnSmoothly: (degrees: number) => void;
}

interface TouchPoint {
  count: number;
  x: number;
  y: number;
  spread: number;
}

interface TouchHold {
  start: TouchPoint;
  last: TouchPoint;
  intent: TouchIntent;
}

const KEY = { LEFT: "ArrowLeft", RIGHT: "ArrowRight" } as const;
const MOUSE_MAIN_BUTTON = 0;
const POINTER_TOUCH = "touch";

function touchPoint(event: TouchEvent): TouchPoint | null {
  const [first, second] = [event.touches[0], event.touches[1]];
  if (first === undefined || event.touches.length > 2) return null;
  if (second === undefined) return { count: 1, x: first.clientX, y: first.clientY, spread: 0 };
  return {
    count: 2,
    x: (first.clientX + second.clientX) / 2,
    y: (first.clientY + second.clientY) / 2,
    spread: Math.hypot(first.clientX - second.clientX, first.clientY - second.clientY),
  };
}

function wireMouse(canvas: HTMLCanvasElement, moves: Moves): void {
  let drag: { x: number; y: number; id: number } | null = null;
  canvas.addEventListener("pointerdown", (event) => {
    if (event.pointerType === POINTER_TOUCH || event.button !== MOUSE_MAIN_BUTTON) return;
    moves.stop();
    drag = { x: event.clientX, y: event.clientY, id: event.pointerId };
    canvas.setPointerCapture(event.pointerId);
  });
  canvas.addEventListener("pointermove", (event) => {
    if (drag?.id !== event.pointerId) return;
    moves.turnBy((event.clientX - drag.x) * MOUNTAIN_3D.TURN_DEG_PER_PX);
    moves.tiltBy((event.clientY - drag.y) * MOUNTAIN_3D.TILT_DEG_PER_PX);
    drag = { ...drag, x: event.clientX, y: event.clientY };
  });
  const endDrag = (): void => {
    drag = null;
  };
  canvas.addEventListener("pointerup", endDrag);
  canvas.addEventListener("pointercancel", endDrag);
}

function decideIntent(hold: TouchHold, now: TouchPoint): TouchIntent {
  if (hold.intent !== TOUCH_INTENT.UNDECIDED) return hold.intent;
  if (now.count === 1) return oneFingerIntent(now.x - hold.start.x, now.y - hold.start.y);
  const spreadMoved = Math.abs(now.spread - hold.start.spread);
  const middleMoved = Math.abs(now.y - hold.start.y);
  return twoFingerIntent(spreadMoved, middleMoved, true);
}

function applyTouch(moves: Moves, hold: TouchHold, now: TouchPoint): void {
  if (hold.intent === TOUCH_INTENT.TURN) {
    moves.turnBy((now.x - hold.last.x) * MOUNTAIN_3D.TURN_DEG_PER_PX);
  } else if (hold.intent === TOUCH_INTENT.PINCH && now.spread > 0 && hold.last.spread > 0) {
    moves.zoomBy(now.spread / hold.last.spread);
  } else if (hold.intent === TOUCH_INTENT.TILT) {
    moves.tiltBy((now.y - hold.last.y) * MOUNTAIN_3D.TOUCH_TILT_DEG_PER_PX);
  }
}

// Two finger tilt has to stop the page scrolling under two fingers, so the
// touch listeners are not passive; a one finger swipe is never held up, since
// pan-y hands it to the browser before any script runs.
function wireTouch(canvas: HTMLCanvasElement, moves: Moves): void {
  let hold: TouchHold | null = null;
  const begin = (event: TouchEvent): void => {
    const now = touchPoint(event);
    hold = now === null ? null : { start: now, last: now, intent: TOUCH_INTENT.UNDECIDED };
  };
  canvas.addEventListener(
    "touchstart",
    (event) => {
      moves.stop();
      begin(event);
    },
    { passive: true },
  );
  canvas.addEventListener(
    "touchmove",
    (event) => {
      const now = touchPoint(event);
      if (hold === null || now === null) return;
      if (now.count !== hold.start.count) {
        begin(event);
        return;
      }
      if (now.count === 2 && event.cancelable) event.preventDefault();
      hold.intent = decideIntent(hold, now);
      applyTouch(moves, hold, now);
      hold.last = now;
    },
    { passive: false },
  );
  const end = (event: TouchEvent): void => {
    if (event.touches.length === 0) hold = null;
    else begin(event);
  };
  canvas.addEventListener("touchend", end);
  canvas.addEventListener("touchcancel", end);
}

// Safari's trackpad pinch: GestureEvent is not in the DOM types.
interface GestureLike extends Event {
  scale: number;
}

function wireWheelAndKeys(canvas: HTMLCanvasElement, moves: Moves): void {
  let pinchScale: number | null = null;
  canvas.addEventListener(
    "wheel",
    (event) => {
      if (!(event.ctrlKey || event.metaKey) || pinchScale !== null) return;
      event.preventDefault();
      moves.stop();
      const cap = MOUNTAIN_3D.WHEEL_DELTA_CAP;
      const delta = Math.min(cap, Math.max(-cap, event.deltaY));
      moves.zoomBy(Math.exp(-delta * MOUNTAIN_3D.WHEEL_ZOOM_PER_DELTA));
    },
    { passive: false },
  );
  canvas.addEventListener("gesturestart", (event) => {
    event.preventDefault();
    pinchScale = 1;
  });
  canvas.addEventListener("gesturechange", (event) => {
    event.preventDefault();
    const scale = (event as GestureLike).scale;
    if (pinchScale === null || scale <= 0) return;
    moves.zoomBy(scale / pinchScale);
    pinchScale = scale;
  });
  canvas.addEventListener("gestureend", (event) => {
    event.preventDefault();
    pinchScale = null;
  });
  canvas.addEventListener("keydown", (event) => {
    const turn = { [KEY.LEFT]: -MOUNTAIN_3D.KEY_TURN_DEG, [KEY.RIGHT]: MOUNTAIN_3D.KEY_TURN_DEG }[
      event.key
    ];
    if (turn === undefined) return;
    event.preventDefault();
    moves.turnSmoothly(turn);
  });
}

export function wireGestures(canvas: HTMLCanvasElement, moves: Moves): void {
  wireMouse(canvas, moves);
  wireTouch(canvas, moves);
  wireWheelAndKeys(canvas, moves);
}
