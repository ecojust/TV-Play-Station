package com.ecojust.tvplay;

import android.os.SystemClock;
import android.view.InputDevice;
import android.view.KeyEvent;
import android.view.MotionEvent;
import java.util.Arrays;

/** Android TV input mapped to the W3C standard 4 axes / 17 buttons. */
final class PadInput {
    private final float[] axes = new float[4];
    private final boolean[] keys = new boolean[17];
    private final long[] start = new long[17];
    private float lt, rt, hx, hy;
    private int device = -1;

    static boolean gameKey(KeyEvent e) {
        return e.isFromSource(InputDevice.SOURCE_GAMEPAD) || e.isFromSource(InputDevice.SOURCE_JOYSTICK);
    }

    boolean key(KeyEvent e) {
        int b = button(e.getKeyCode());
        if (b < 0 || (e.getAction() != KeyEvent.ACTION_DOWN && e.getAction() != KeyEvent.ACTION_UP)) return false;
        // A TV remote contributes only navigation; don't drop a physical pad's held axes.
        if (gameKey(e) || device < 0) select(e.getDeviceId());
        else if (b < 12 && b != 0) return false;
        if (e.getAction() == KeyEvent.ACTION_DOWN && !keys[b]) start[b] = SystemClock.uptimeMillis();
        keys[b] = e.getAction() == KeyEvent.ACTION_DOWN;
        return true;
    }

    boolean motion(MotionEvent e) {
        if (!e.isFromSource(InputDevice.SOURCE_JOYSTICK) || e.getActionMasked() != MotionEvent.ACTION_MOVE || e.getDevice() == null) return false;
        select(e.getDeviceId());
        axes[0] = axis(e, MotionEvent.AXIS_X, false);
        axes[1] = axis(e, MotionEvent.AXIS_Y, false);
        boolean standardRight = range(e, MotionEvent.AXIS_Z) != null && range(e, MotionEvent.AXIS_RZ) != null;
        axes[2] = axis(e, standardRight ? MotionEvent.AXIS_Z : MotionEvent.AXIS_RX, false);
        axes[3] = axis(e, standardRight ? MotionEvent.AXIS_RZ : MotionEvent.AXIS_RY, false);
        lt = axis(e, range(e, MotionEvent.AXIS_LTRIGGER) != null ? MotionEvent.AXIS_LTRIGGER : MotionEvent.AXIS_BRAKE, true);
        rt = axis(e, range(e, MotionEvent.AXIS_RTRIGGER) != null ? MotionEvent.AXIS_RTRIGGER : MotionEvent.AXIS_GAS, true);
        hx = axis(e, MotionEvent.AXIS_HAT_X, false);
        hy = axis(e, MotionEvent.AXIS_HAT_Y, false);
        return true;
    }

    private static InputDevice.MotionRange range(MotionEvent e, int axis) {
        InputDevice.MotionRange r = e.getDevice().getMotionRange(axis, e.getSource());
        return r != null ? r : e.getDevice().getMotionRange(axis);
    }
    private static float axis(MotionEvent e, int axis, boolean trigger) {
        InputDevice.MotionRange r = range(e, axis);
        if (r == null) return 0;
        float v = e.getAxisValue(axis);
        if (!Float.isFinite(v)) return 0;
        if (trigger) {
            float span = r.getRange();
            if (span <= 0) return 0;
            v = (v - r.getMin()) / span;
            return v <= .04f ? 0 : Math.min(1, v);
        }
        if (Math.abs(v) <= Math.min(.16f, r.getFlat())) return 0;
        float bound = v >= 0 ? r.getMax() : -r.getMin();
        return bound <= 0 ? 0 : Math.max(-1, Math.min(1, v / bound));
    }

    private void select(int id) {
        if (id != device) { clear(); device = id; }
    }
    void unplug(int id) { if (device == id) clear(); }
    void clear() {
        device=-1; Arrays.fill(axes, 0); Arrays.fill(keys,false); Arrays.fill(start,0);
        lt=rt=hx=hy=0;
    }

    String snapshot() {
        if (device == -1) return "null";
        long now = SystemClock.uptimeMillis();
        StringBuilder json = new StringBuilder("{\"index\":0,\"axes\":[");
        for (int i = 0; i < axes.length; i++) {
            if (i != 0) json.append(',');
            json.append(Math.round(axes[i] * 1000f) / 1000f);
        }
        json.append("],\"buttons\":[");
        for (int i = 0; i < 17; i++) {
            if (i != 0) json.append(',');
            boolean on = keys[i] || (start[i] > 0 && now - start[i] < 50);
            float analog = switch(i) {
                case 6 -> lt; case 7 -> rt; case 12 -> hy < -.5f ? 1 : 0;
                case 13 -> hy > .5f ? 1 : 0; case 14 -> hx < -.5f ? 1 : 0;
                case 15 -> hx > .5f ? 1 : 0; default -> 0;
            };
            json.append(on ? 1 : Math.round(analog * 1000f) / 1000f);
        }
        return json.append("]}").toString();
    }

    static int button(int key) {
        return switch (key) {
            case KeyEvent.KEYCODE_BUTTON_A, KeyEvent.KEYCODE_DPAD_CENTER -> 0;
            case KeyEvent.KEYCODE_BUTTON_B -> 1;
            case KeyEvent.KEYCODE_BUTTON_X -> 2;
            case KeyEvent.KEYCODE_BUTTON_Y -> 3;
            case KeyEvent.KEYCODE_BUTTON_L1 -> 4;
            case KeyEvent.KEYCODE_BUTTON_R1 -> 5;
            case KeyEvent.KEYCODE_BUTTON_L2 -> 6;
            case KeyEvent.KEYCODE_BUTTON_R2 -> 7;
            case KeyEvent.KEYCODE_BUTTON_SELECT -> 8;
            case KeyEvent.KEYCODE_BUTTON_START, KeyEvent.KEYCODE_MENU -> 9;
            case KeyEvent.KEYCODE_BUTTON_THUMBL -> 10;
            case KeyEvent.KEYCODE_BUTTON_THUMBR -> 11;
            case KeyEvent.KEYCODE_DPAD_UP -> 12;
            case KeyEvent.KEYCODE_DPAD_DOWN -> 13;
            case KeyEvent.KEYCODE_DPAD_LEFT -> 14;
            case KeyEvent.KEYCODE_DPAD_RIGHT -> 15;
            case KeyEvent.KEYCODE_BUTTON_MODE -> 16;
            default -> -1;
        };
    }
}
