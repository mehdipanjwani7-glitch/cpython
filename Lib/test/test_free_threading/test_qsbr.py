import threading
import unittest

from test.support import import_helper, threading_helper


class TestContainsQuiescenceOptIn(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.capi = import_helper.import_module('_testinternalcapi')

    def test_reports_only_after_a_continuing_interval(self):
        for kind in (list, tuple):
            for size in (0, 1, 1023, 1024, 1025, 2048, 4097):
                for match in (False, True):
                    values = [1] * size
                    if match:
                        values.append(False)
                    with self.subTest(kind=kind, size=size, match=match):
                        progressed, result = self.capi.qsbr_contains_probe(
                            kind(values), 'optin')
                        self.assertEqual(result, match)
                        self.assertEqual(progressed, size >= 1024)

    def test_public_api_and_type_slot_do_not_opt_in(self):
        for kind in (list, tuple):
            for entry in ('public', 'slot'):
                with self.subTest(kind=kind, entry=entry):
                    progressed, result = self.capi.qsbr_contains_probe(
                        kind([1] * 4096 + [False]), entry)
                    self.assertTrue(result)
                    self.assertFalse(progressed)

    def test_argument_validation(self):
        with self.assertRaises(TypeError):
            self.capi.qsbr_contains_probe({}, 'optin')
        with self.assertRaises(ValueError):
            self.capi.qsbr_contains_probe([], 'unknown')


class Holder:
    pass


def make_shared(func, *args):
    t = threading.Thread(target=func, args=args)
    t.start()
    t.join()


@threading_helper.requires_working_threading()
class TestDelayedFreeReentrancy(unittest.TestCase):
    ROUNDS = 1000

    def queue_finalizers(self, callback, count=ROUNDS):
        class Finalizer:
            def __del__(self):
                callback()

        holders = [Holder() for _ in range(count)]
        for h in holders:
            h.__dict__ = {"f": Finalizer()}
        return holders

    def test_dict_resize(self):
        d = {}
        make_shared(d.get, 0)
        holders = self.queue_finalizers(lambda: d.__setitem__(object(), 0),
                                        count=100)
        for h in holders:
            h.__dict__ = {}
        for _ in range(self.ROUNDS):
            for k in list(d):
                del d[k]
            for i in range(6):
                d[i] = i
            self.assertEqual(len(d), sum(1 for _ in d))

    def test_list_resize(self):
        L = []
        make_shared(L.append, 0)
        holders = self.queue_finalizers(L.clear)
        for n, h in enumerate(holders):
            h.__dict__ = {}
            if n % 2:
                h.__dict__ = {}
            L.clear()
            for i in range(9):
                L.insert(len(L), i)
            self.assertEqual(len(L), len(list(L)))

    def test_type_cache_invalidation(self):
        class C:
            x = None

        holders = self.queue_finalizers(lambda: C.x)
        for h in holders:
            h.__dict__ = {}
            C.x
            new = object()
            C.x = new
            self.assertIs(C.x, new)


if __name__ == "__main__":
    unittest.main()
