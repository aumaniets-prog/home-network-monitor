"""Run with: python -m unittest"""

import unittest

from monitor import parse_ping, update_state


class ParsePingTests(unittest.TestCase):
    def test_windows_reply(self):
        text = "Reply from 8.8.8.8: bytes=32 time=12ms TTL=117"
        self.assertEqual(parse_ping(text), 12.0)

    def test_windows_reply_in_russian(self):
        text = "Ответ от 192.168.1.1: число байт=32 время<1мс TTL=64"
        self.assertEqual(parse_ping(text), 1.0)

    def test_linux_reply(self):
        text = "64 bytes from 8.8.8.8: icmp_seq=1 ttl=117 time=12.3 ms"
        self.assertEqual(parse_ping(text), 12.3)

    def test_unreachable_is_down(self):
        text = "Reply from 192.168.1.5: Destination host unreachable."
        self.assertIsNone(parse_ping(text))


class UpdateStateTests(unittest.TestCase):
    def test_one_alert_down_and_one_alert_up(self):
        state = {"fails": 0, "down": False}
        pings = [True, False, False, False, False, True, True]
        changes = [update_state(state, is_up, 3) for is_up in pings]
        self.assertEqual(changes, [None, None, None, "down", None, "up", None])

    def test_single_lost_ping_is_ignored(self):
        state = {"fails": 0, "down": False}
        changes = [update_state(state, is_up, 3) for is_up in [False, True, False]]
        self.assertEqual(changes, [None, None, None])


if __name__ == "__main__":
    unittest.main()
