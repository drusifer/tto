# Lessons

- **Flask `strict_slashes=False` hides 405s.** A route registered as `"/g/<x>/"` with `strict_slashes=False` answers a POST to `/g/x` with 404, not 405. Register both forms explicitly. (Sprint 1, caught by `test_only_get_is_allowed`.)
- **Dev-server access logs contain the secrets in the URL.** werkzeug logs the raw request line, so `uid` and `cmac` appeared unmasked even though the application logged masked values. Test log output, not only your own log calls; silence framework access logs and make production access logs omit query strings. (Sprint 1, SEC-001.)
- **Do not `pkill -f` a pattern that appears in your own command line.** It kills the invoking shell (exit 144). Use PIDs. (Sprint 1.)
- **Ported code kept near-verbatim (replay guard, validator client) came with its tests and worked first time**, apart from linter-only cleanups. Prefer porting tests with the code.
