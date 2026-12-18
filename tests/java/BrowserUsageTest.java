package org.chromium.chrome.browser.inzy;

public final class BrowserUsageTest {
    private static void check(boolean result) {
        if (!result) throw new AssertionError();
    }

    public static void main(String[] args) {
        BrowserUsage clock = new BrowserUsage();
        check(clock.delay(0, 0) < 0);
        clock.interact(0);
        check(clock.delay(0, 1000) == 59000);
        clock.interact(30000);
        check(clock.delay(0, 60000) == 30000);
        check(clock.delay(0, 90000) < 0);
        // Neither a delayed timer nor an idle app can count the rest of the day.
        long saved = clock.stop(0, 86400000);
        check(saved == 90000);
        check(clock.stop(saved, 90000000) == saved);
        check(clock.delay(saved, 90000000) < 0);

        // Simulate a restart, then a long read with repeated gestures.
        clock = new BrowserUsage();
        long target = 30 * 60 * 1000;
        long due = target - saved;
        for (long time = 0; time < due; time += 30000) clock.interact(time);
        check(clock.delay(saved, due - 1) == 1);
        check(clock.delay(saved, due) == 0);
        // Don't interrupt continuous interaction. A blur at this point keeps the earned time.
        clock.interact(due);
        check(clock.delay(saved, due) == 2000);
        check(clock.delay(saved, due + 2000) == 0);
        check(clock.stop(saved, due + 70000) == target);
        check(clock.delay(target, due + 80000) < 0);
        clock.interact(due + 81000);
        check(clock.delay(target, due + 83000) == 0);

        long week = 7L * 24 * 3600 * 1000;
        check(BrowserUsage.SNOOZE == week);
        check(!BrowserUsage.eligible(false, week, week - 1));
        check(BrowserUsage.eligible(false, week, week));
        check(!BrowserUsage.eligible(true, 0, week * 4));
        System.out.println("Active browser time and reminder policy passed");
    }
}
