"""Fast software checks for the workload qualified on the gate netlist and job 2443."""
import unittest

from experiments.protocol_swap.replay import images, sha, vectors
from experiments.protocol_swap.score import packet, uart_model


class ProtocolSwap(unittest.TestCase):
    def test_qualified_images_and_host_schedule(self):
        # Hash canonical LF text so Windows and Linux have the same reference.
        program = ''.join(f'{word:06x}\n' for words in images for word in words)
        schedule = '\n'.join(vectors()) + '\n'
        self.assertEqual([len(words) for words in images], [64, 29, 47, 64])
        self.assertEqual(images[0], images[-1])
        self.assertEqual(sha(program.encode()), 'b31631debe9a37461e44ff8570e7866d1bd8d36be335d29f9390166b0d83e316')
        self.assertEqual(sha(schedule.encode()), '544e9328a6175de8319f84355f7b31dc32c3709cf04c4cecb73f3245affaa805')

    def test_forwarding_model_against_pin_oracle(self):
        # Peer input, completion and STOP are fixed observations from the RTL trace.
        inputs = [(277, 0xa50101fb96e8), (36377, 0xa50101fb96e9)]
        pop = [(82754, 0xfb)]
        stop = 122728
        pins = uart_model(277, stop-1) + [(stop, 0, 0)]
        result = packet(pins, inputs, pop, stop)
        self.assertEqual(result['reply'], '5a0101fb96e9')
        self.assertEqual(result['overlap'], 8)
        with self.assertRaises(AssertionError):
            packet(pins, inputs, [(82754, 0xfa)], stop)
