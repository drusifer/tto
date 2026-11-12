import logging

from tto.devvalidator import DevValidator, sample_cmac

UID = "04AABBCCDDEEFF"


def test_accepts_the_sample_cmac_only():
    v = DevValidator()
    assert v.validate(UID, 7, sample_cmac(UID, 7)) == "valid"
    assert v.validate(UID, 8, sample_cmac(UID, 7)) == "invalid"
    assert v.validate("04112233445566", 7, sample_cmac(UID, 7)) == "invalid"
    assert v.validate(UID, 7, "0000000000000000") == "invalid"


def test_sample_cmac_shape():
    c = sample_cmac(UID, 1)
    assert len(c) == 16 and c == c.upper() and int(c, 16) >= 0


def test_warns_loudly_when_created(caplog):
    caplog.set_level(logging.WARNING, logger="tto")
    DevValidator()
    assert "NOT FOR PRODUCTION" in caplog.text
