import pytest

from tto.tap import mask_uid, normalise, parse_tap

UID, CMAC = "04AABBCCDDEEFF", "0011223344556677"


def test_parses_and_normalises():
    assert parse_tap(f"uid=04:aa:bb:cc:dd:ee:ff&ctr=0a&cmac={CMAC.lower()}") == (UID, 10, CMAC)


def test_ctr_accepts_one_to_six_hex_digits():
    assert parse_tap(f"uid={UID}&ctr=1&cmac={CMAC}")[1] == 1
    assert parse_tap(f"uid={UID}&ctr=FFFFFF&cmac={CMAC}")[1] == 0xFFFFFF


@pytest.mark.parametrize(
    "query",
    [
        "",
        f"ctr=1&cmac={CMAC}",
        f"uid={UID}&cmac={CMAC}",
        f"uid={UID}&ctr=1",
        f"uid=04AABB&ctr=1&cmac={CMAC}",
        f"uid={UID}00&ctr=1&cmac={CMAC}",
        f"uid=ZZAABBCCDDEEFF&ctr=1&cmac={CMAC}",
        f"uid={UID}&ctr=&cmac={CMAC}",
        f"uid={UID}&ctr=1000000&cmac={CMAC}",
        f"uid={UID}&ctr=XY&cmac={CMAC}",
        f"uid={UID}&ctr=1&cmac=0011",
        f"uid={UID}&ctr=1&cmac={CMAC}00",
        f"uid={UID}&ctr=1&cmac=ZZ11223344556677",
        f"uid={UID}&ctr=-1&cmac={CMAC}",
    ],
)
def test_malformed_is_none(query):
    assert parse_tap(query) is None


def test_non_ascii_digits_rejected():
    assert parse_tap(f"uid={UID}&ctr=%EF%BC%91&cmac={CMAC}") is None


def test_first_value_wins_on_duplicates():
    assert parse_tap(f"uid={UID}&uid=04112233445566&ctr=1&cmac={CMAC}")[0] == UID


def test_mask_uid_hides_middle_bytes():
    assert mask_uid(UID) == "04:AA:••:••:••:EE:FF"


def test_normalise_matches_parse_tap_for_text_values():
    assert normalise("04:aa:bb:cc:dd:ee:ff", "0a", CMAC.lower()) == (UID, 10, CMAC)


@pytest.mark.parametrize(
    "args",
    [
        (UID, 1, CMAC),
        (None, "1", CMAC),
        (UID, "1", None),
        ([UID], "1", CMAC),
        (UID, "1", b"0011223344556677"),
    ],
)
def test_normalise_refuses_values_that_are_not_text(args):
    assert normalise(*args) is None
