package org.chromium.chrome.browser.inzy;

import java.util.concurrent.TimeUnit;

/** Main-thread accumulator. Only the aggregate survives a pause, never input times or tab IDs. */
final class BrowserUsage {
    static final long TARGET = TimeUnit.MINUTES.toMillis(30);
    static final long IDLE = TimeUnit.MINUTES.toMillis(1);
    static final long SNOOZE = TimeUnit.DAYS.toMillis(7);
    static final long QUIET_MS = 2000;
    private long lastInput = -1;
    private long pending;

    static boolean eligible(boolean optedOut, long nextAsk, long wallTime) {
        return !optedOut && wallTime >= nextAsk;
    }

    void interact(long uptime) {
        pending = elapsed(uptime);
        lastInput = uptime;
    }

    private long elapsed(long uptime) {
        if (lastInput < 0) return pending;
        return Math.min(TARGET, pending + Math.min(IDLE, Math.max(0, uptime - lastInput)));
    }

    long remaining(long saved, long uptime) {
        return Math.max(0, TARGET - saved - elapsed(uptime));
    }

    /** Positive delay to recheck, zero to offer, negative to wait for more input. */
    long delay(long saved, long uptime) {
        if (lastInput < 0) return -1;
        long idle = uptime - lastInput;
        long needed = remaining(saved, uptime);
        if (needed == 0) return Math.max(0, QUIET_MS - idle);
        return idle >= IDLE ? -1 : Math.min(needed, IDLE - idle);
    }

    long stop(long saved, long uptime) {
        long total = TARGET - remaining(saved, uptime);
        lastInput = -1;
        pending = 0;
        return total;
    }
}
