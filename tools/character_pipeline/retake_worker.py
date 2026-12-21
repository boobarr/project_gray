"""Only submit a replacement A-pose on an idle, verified Beast."""

import time

from definition import require
from visibility.worker import status
from workstation import Workstation


class RetakeWorker(Workstation):
    def upload(self, path, name):
        if not self.uploaded:
            deadline = time.monotonic() + 180
            info, busy = status(self, False)
            while busy:
                require(time.monotonic() < deadline, "The Beast is busy. Rerun the retake to resume.")
                print("Waiting for a free slot on The Beast.", flush=True)
                time.sleep(10)
                info, busy = status(self, False)
            print(f"Retake on {info['host']} / {info['device']}", flush=True)
        super().upload(path, name)

    def submit(self, state, graph, ticket):
        _, busy = status(self, False)
        require(not busy, "The Beast is busy. Rerun the retake to resume.")
        return super().submit(state, graph, ticket)
