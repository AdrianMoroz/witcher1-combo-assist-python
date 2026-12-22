import unittest

from cue_gate import CueGate


class CueGateTests(unittest.TestCase):
    def test_one_event_per_fresh_cue(self):
        gate = CueGate()
        sequence = [True, True, False, False, True, True, True, True,
                    False, False, True, True]
        events = [i for i, match in enumerate(sequence) if gate.update(match, i * .1)]
        self.assertEqual(events, [5, 11])

    def test_single_frame_noise_rejected(self):
        gate = CueGate()
        sequence = [False, False, True, False, True, False]
        self.assertFalse(any(gate.update(match, i * .1) for i, match in enumerate(sequence)))

    def test_cooldown(self):
        gate = CueGate()
        sequence = [False, False, True, True, False, False, True, True, True]
        events = [i for i, match in enumerate(sequence) if gate.update(match, i * .02)]
        self.assertEqual(events, [3])
