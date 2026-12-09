import threading, time, unittest
from pairbench.pool import paid_pool


class PaidPool(unittest.TestCase):
    def test_crash_cancels_queued_jobs(self):
        ran, lock = [], threading.Lock()

        def job(i):
            time.sleep(0.05)
            with lock:
                ran.append(i)

        with self.assertRaises(RuntimeError):
            with paid_pool(2) as ex:
                futs = [ex.submit(job, i) for i in range(50)]
                futs[0].result()
                raise RuntimeError("grader crashed")
        time.sleep(0.3)
        self.assertLess(len(ran), 10)  # only in-flight jobs finish, not all 50

    def test_normal_exit_waits(self):
        with paid_pool(4) as ex:
            futs = [ex.submit(lambda i=i: i) for i in range(20)]
        self.assertEqual(sorted(f.result() for f in futs), list(range(20)))
