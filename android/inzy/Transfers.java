package org.chromium.chrome.browser.inzy;

import java.util.LinkedHashMap;
import java.util.Map;
import java.util.concurrent.atomic.AtomicBoolean;

/** Mutated on the service main thread. Workers only read their own cancellation flag. */
final class Transfers {
    static final class Job {
        final int id;
        final String document;
        final AtomicBoolean cancelled = new AtomicBoolean();
        int progress;
        long lastUpdate;
        Job(int id, String document) {
            this.id = id;
            this.document = document;
        }
    }

    final Map<Integer, Job> active = new LinkedHashMap<>();

    Job start(int id, String document) {
        if (active.size() >= 2 || active.containsKey(id)) return null;
        for (Job other : active.values()) {
            if (document != null && document.equals(other.document)) return null;
        }
        Job job = new Job(id, document);
        active.put(id, job);
        return job;
    }

    void cancel(int id) {
        Job job = active.get(id);
        if (job != null) job.cancelled.set(true);
    }

    void cancelAll() {
        for (Job job : active.values()) job.cancelled.set(true);
    }
}
