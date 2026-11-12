# Lessons

- **Flask `strict_slashes=False` hides 405s.** A route registered as `"/g/<x>/"` with `strict_slashes=False` answers a POST to `/g/x` with 404, not 405. Register both forms explicitly. (Sprint 1, caught by `test_only_get_is_allowed`.)
- **Dev-server access logs contain the secrets in the URL.** werkzeug logs the raw request line, so `uid` and `cmac` appeared unmasked even though the application logged masked values. Test log output, not only your own log calls; silence framework access logs and make production access logs omit query strings. (Sprint 1, SEC-001.)
- **Do not `pkill -f` a pattern that appears in your own command line.** It kills the invoking shell (exit 144). Use PIDs. (Sprint 1.)
- **YAML config needs a strict loader and quoted hex ids.** PyYAML keeps the last of two duplicate keys without complaint (a repeated tag would silently override the first), and reads an unquoted all-digit uid such as `04112233445566` as an octal integer. Use a `SafeLoader` subclass that rejects duplicates, reject non-string keys with a "put it in quotes" hint, and test both. (YAML switch, ADR-0002 amendment.)
- **Ported code kept near-verbatim (replay guard, validator client) came with its tests and worked first time**, apart from linter-only cleanups. Prefer porting tests with the code.
