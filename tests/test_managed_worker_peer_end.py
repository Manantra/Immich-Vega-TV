# SPDX-License-Identifier: GPL-3.0-only
"""Regression for terminal TLS socket outcomes observed on Linux CI."""
import errno
import ssl
import unittest
from unittest.mock import Mock
from test_managed_worker_https import observe_peer_end


class PeerEndTest(unittest.TestCase):
    def test_terminal_peer_conditions(self):
        for error in (ConnectionResetError(errno.ECONNRESET, "reset"),
                      BrokenPipeError(errno.EPIPE, "broken pipe"),
                      ssl.SSLEOFError(ssl.SSL_ERROR_EOF, "TLS EOF")):
            with self.subTest(error=type(error).__name__):
                connection = Mock()
                connection.recv.side_effect = error
                self.assertTrue(observe_peer_end(connection))
                connection.recv.assert_called_once_with(1)

    def test_empty_read(self):
        connection = Mock()
        connection.recv.return_value = b""
        self.assertTrue(observe_peer_end(connection))

    def test_unexpected_bytes_and_timeout(self):
        connection = Mock()
        connection.recv.return_value = b"x"
        self.assertFalse(observe_peer_end(connection))
        connection.recv.side_effect = TimeoutError("still open")
        self.assertFalse(observe_peer_end(connection))

    def test_unrelated_errors_remain_failures(self):
        for error in (OSError(errno.EIO, "I/O error"),
                      ssl.SSLError(ssl.SSL_ERROR_SSL, "protocol error")):
            with self.subTest(error=type(error).__name__):
                connection = Mock()
                connection.recv.side_effect = error
                with self.assertRaises(type(error)):
                    observe_peer_end(connection)


if __name__ == "__main__":
    unittest.main()
