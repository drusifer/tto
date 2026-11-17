"""tto's own tag validator: checks an NTAG 424 DNA SDM CMAC and records each counter once.

Runs beside tto as a separate process and speaks the contract in docs/VALIDATOR_CONTRACT.md. The tag keys
live only here; tto never reads them. There is deliberately no key-management API."""
