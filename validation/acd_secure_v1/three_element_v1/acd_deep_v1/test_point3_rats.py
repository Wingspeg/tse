#!/usr/bin/env python3
import unittest

from point3_rats import RATSFreshnessVerifier, make_case

SECRET = b'node-secret'


class RATSBaselineTests(unittest.TestCase):
    def setUp(self):
        self.v = RATSFreshnessVerifier()
        self.secret = SECRET
        self.now = 1000

    def run_case(self, kind, nonce='n1'):
        result, expected, t = make_case(kind, self.v, self.secret, 7, self.now, nonce)
        return self.v.verify(result, self.secret, expected, t, 7)

    def test_valid_accepted(self):
        self.assertEqual(self.run_case('valid'), (True, 'ok'))

    def test_replay_rejected(self):
        self.assertEqual(self.run_case('valid'), (True, 'ok'))
        # same nonce presented again
        self.assertEqual(self.run_case('valid')[1], 'nonce_replay')

    def test_expired_rejected(self):
        self.assertEqual(self.run_case('expired'), (False, 'iat_stale'))

    def test_tampered_rejected(self):
        self.assertEqual(self.run_case('tampered'), (False, 'signature'))

    def test_wrong_task_missed_by_rfc_freshness(self):
        # Documented miss: RFC freshness does not bind to task_id.
        self.assertEqual(self.run_case('wrong_task'), (True, 'ok'))

    def test_overcommit_missed(self):
        self.assertEqual(self.run_case('overcommit'), (True, 'ok'))

    def test_short_interval_missed(self):
        self.assertEqual(self.run_case('short_interval'), (True, 'ok'))

    def test_epoch_mismatch_rejected(self):
        # Result carries epoch 0; verifier has advanced to epoch 1.
        result, expected, t = make_case('valid', self.v, self.secret, 7, self.now, 'n1')
        self.v.current_epoch = 1
        self.assertEqual(self.v.verify(result, self.secret, expected, t, 7),
                         (False, 'epoch'))

    def test_nonce_mismatch_rejected(self):
        result, _, t = make_case('valid', self.v, self.secret, 7, self.now, 'n1')
        self.assertEqual(self.v.verify(result, self.secret, 'other', t, 7),
                         (False, 'nonce_mismatch'))

    def test_wrong_node_rejected(self):
        result, expected, t = make_case('valid', self.v, self.secret, 7, self.now, 'n1')
        self.assertEqual(self.v.verify(result, self.secret, expected, t, 99),
                         (False, 'ueid'))


if __name__ == '__main__':
    unittest.main()
