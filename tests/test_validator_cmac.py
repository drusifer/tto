"""The SDM CMAC check. Expected values were computed once with the tag-validator service in
GlobalHeadsOrTails (the code that already verifies the provisioned tags), so a port that drifts from it fails here."""

import pytest

from tto_validator.cmac import build_system_vector, calculate_sdm_cmac, truncate_cmac, verify_sdm_cmac

K3 = "99E88808ADC7885BC7065D739A25E1D0"
UID = "043F13E2151990"

VECTORS = [
    (UID, K3, 5, "2C9C0C5C0B257166"),
    (UID, K3, 1, "A89DF8E600AD2916"),
    ("04AABBCCDDEEFF", "00000000000000000000000000000000", 0, "4749C5CF80650AF3"),
    ("04AABBCCDDEEFF", "00112233445566778899AABBCCDDEEFF", 16777215, "0BB3AA54648E4A51"),
]


@pytest.mark.parametrize(("uid", "key", "counter", "expected"), VECTORS)
def test_matches_the_service_that_provisioned_the_tags(uid, key, counter, expected):
    assert calculate_sdm_cmac(uid, counter, key) == expected


def test_system_vector_layout():
    sv2 = build_system_vector(UID, 1)
    assert sv2[:6] == bytes.fromhex("3CC300010080")
    assert sv2[6:13] == bytes.fromhex(UID)
    assert sv2[13:] == bytes.fromhex("010000")  # counter is little-endian


def test_uid_and_key_formatting_is_forgiving():
    assert calculate_sdm_cmac("04-3f-13-e2-15-19-90", 5, K3.lower()) == "2C9C0C5C0B257166"


def test_truncation_takes_the_even_numbered_bytes():
    assert list(truncate_cmac(bytes(range(16)))) == [1, 3, 5, 7, 9, 11, 13, 15]


@pytest.mark.parametrize(
    ("uid", "counter", "key"),
    [("043F13E215", 1, K3), ("043F13E21519ZZ", 1, K3), (UID, -1, K3), (UID, 0x1000000, K3), (UID, 1, "00")],
)
def test_bad_input_is_a_value_error(uid, counter, key):
    with pytest.raises(ValueError):
        calculate_sdm_cmac(uid, counter, key)


def test_verify_accepts_only_the_exact_cmac():
    assert verify_sdm_cmac(UID, 5, K3, "2c9c0c5c0b257166")[0] is True
    assert verify_sdm_cmac(UID, 5, K3, "2C9C0C5C0B257167")[0] is False
    assert verify_sdm_cmac(UID, 6, K3, "2C9C0C5C0B257166")[0] is False
