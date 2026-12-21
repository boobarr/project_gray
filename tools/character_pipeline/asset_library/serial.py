"""Optional single pending job on the existing serial queue of the Windows studio."""

import time

from definition import require
from visibility.worker import status
from workstation import Workstation


class SerialWorker(Workstation):
    def slot(self):
        info, busy = status(self, False)
        if not busy:
            return info
        # Never overtake an existing waiter, interrupt an active job or set
        # priority. Only the server executes work, one prompt at a time.
        queue = self.request("/queue")
        if len(queue["queue_running"]) == 1 and not queue["queue_pending"]:
            if self.request("/system_stats")["devices"][0]["vram_free"] >= 128 * 1024**2:
                return info
        return None

    def submit(self, state, graph, ticket):
        require(self.slot(), "Queue changed. Rerun the study to resume.")
        return super().submit(state, graph, ticket)


def serial(wait):
    end = time.monotonic() + wait
    worker = SerialWorker(1)
    while True:
        info = worker.slot()
        if info:
            return worker, info
        remain = end - time.monotonic()
        require(remain > 0, "The studio queue has a waiting job")
        time.sleep(min(remain, 10))
