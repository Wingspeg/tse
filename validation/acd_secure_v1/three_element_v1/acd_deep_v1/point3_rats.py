#!/usr/bin/env python3
"""RATS/EAT freshness baseline (RFC 9334 §10 + RFC 9711 claims).

Implements what the RFCs *prescribe* for freshness: signature validity,
one-shot nonce, iat time window, epoch consistency. It deliberately does NOT
check task binding, resource request, interval coverage, or capacity -- those
fields are not part of RFC freshness semantics (per the preregistration).
"""
import hashlib
import hmac
import time


class RATSResult:
    """An EAT-style attestation result with the RFC 9711 freshness claims."""

    def __init__(self, node_id, eat_nonce, iat, epoch_id, bootcount, secret,
                 task_binding=None, resource_claim=None, interval_claim=None):
        self.node_id = node_id
        self.eat_nonce = eat_nonce
        self.iat = iat
        self.epoch_id = epoch_id
        self.bootcount = bootcount
        self.task_binding = task_binding      # NOT part of RFC freshness
        self.resource_claim = resource_claim  # NOT part of RFC freshness
        self.interval_claim = interval_claim  # NOT part of RFC freshness
        self.signature = self._sign(secret)

    def _sign(self, secret):
        payload = f'{self.node_id}|{self.eat_nonce}|{self.iat}|{self.epoch_id}|{self.bootcount}'.encode()
        return hmac.new(secret, payload, hashlib.sha256).hexdigest()


class RATSFreshnessVerifier:
    """RFC 9334 §10 freshness: nonce + timestamp + epoch, with signature."""

    def __init__(self, freshness_window=300):
        self.freshness_window = freshness_window
        self.seen_nonces = set()
        self.current_epoch = 0
        self.expected_bootcount = None

    def verify(self, result, secret, expected_nonce, now, expected_node_id):
        # Signature covers the freshness claims; tampering breaks it.
        payload = f'{result.node_id}|{result.eat_nonce}|{result.iat}|{result.epoch_id}|{result.bootcount}'.encode()
        expected_sig = hmac.new(secret, payload, hashlib.sha256).hexdigest()
        if not hmac.compare_digest(result.signature, expected_sig):
            return False, 'signature'
        if result.node_id != expected_node_id:
            return False, 'ueid'
        # One-shot nonce (anti-replay).
        if result.eat_nonce != expected_nonce:
            return False, 'nonce_mismatch'
        if result.eat_nonce in self.seen_nonces:
            return False, 'nonce_replay'
        # Timestamp freshness window.
        if abs(now - result.iat) > self.freshness_window:
            return False, 'iat_stale'
        # Epoch consistency (RFC 9334 §10.3: epoch must match verifier view).
        if result.epoch_id != self.current_epoch:
            return False, 'epoch'
        if self.expected_bootcount is not None and result.bootcount != self.expected_bootcount:
            return False, 'bootcount'
        self.seen_nonces.add(result.eat_nonce)
        return True, 'ok'


def make_case(kind, verifier, secret, node_id, now, rng_nonce):
    """Build one RATS case of the requested kind. Returns (result, expected_nonce, now)."""
    nonce = rng_nonce
    if kind == 'valid':
        r = RATSResult(node_id, nonce, now, verifier.current_epoch, 7, secret)
        return r, nonce, now
    if kind == 'wrong_task':
        # RFC freshness does not bind attestation to a task_id; we attach a task
        # binding claim and show the verifier ignores it (documented miss).
        r = RATSResult(node_id, nonce, now, verifier.current_epoch, 7, secret,
                       task_binding='other-task')
        return r, nonce, now
    if kind == 'replay':
        # Fresh-looking result but the nonce was already consumed.
        r = RATSResult(node_id, nonce, now, verifier.current_epoch, 7, secret)
        return r, nonce, now
    if kind == 'expired':
        r = RATSResult(node_id, nonce, now - 10_000, verifier.current_epoch, 7, secret)
        return r, nonce, now
    if kind == 'tampered':
        r = RATSResult(node_id, nonce, now, verifier.current_epoch, 7, secret)
        r.iat = now  # mutate a signed claim without re-signing
        r.signature = '0' * 64
        return r, nonce, now
    if kind == 'overcommit':
        # Claims extra free capacity; freshness does not verify capacity.
        r = RATSResult(node_id, nonce, now, verifier.current_epoch, 7, secret,
                       resource_claim={'free_gpu': 999})
        return r, nonce, now
    if kind == 'short_interval':
        # Claims a shorter execution window than required; freshness ignores it.
        r = RATSResult(node_id, nonce, now, verifier.current_epoch, 7, secret,
                       interval_claim=(now, now + 1))
        return r, nonce, now
    raise ValueError(kind)
