"""The key file: the same CSV the NTAG provisioner writes (uid and sdm_mac_key columns)."""

import pytest

from tto_validator.keys import KeyFileError, load_keys

UID, UID2 = "043F13E2151990", "04AABBCCDDEEFF"
K3, K3_2 = "99E88808ADC7885BC7065D739A25E1D0", "00112233445566778899AABBCCDDEEFF"
HEADER = "uid,picc_master_key,app_read_key,sdm_mac_key,outcome,coin_name\n"


def write(tmp_path, text):
    p = tmp_path / "keys.csv"
    p.write_text(text)
    return p


def test_reads_uid_and_sdm_mac_key_and_ignores_the_other_columns(tmp_path):
    p = write(tmp_path, HEADER + f"{UID},{'0' * 32},{'1' * 32},{K3},ok,Heads\n{UID2},,,{K3_2},ok,Tails\n")
    assert load_keys(p) == {UID: K3, UID2: K3_2}


def test_uid_and_key_are_normalised_to_upper_case_without_separators(tmp_path):
    p = write(tmp_path, HEADER + f"04-3f-13-e2-15-19-90,,,{K3.lower()},,\n")
    assert load_keys(p) == {UID: K3}


def test_blank_lines_and_comments_are_skipped(tmp_path):
    p = write(tmp_path, HEADER + f"\n# a note\n{UID},,,{K3},,\n")
    assert load_keys(p) == {UID: K3}


@pytest.mark.parametrize(
    ("text", "needle"),
    [
        ("uid,other\nabc,def\n", "sdm_mac_key"),  # required column missing
        (HEADER + f"{UID},,,not-hex,,\n", "line 2"),  # bad key, names the line
        (HEADER + f"{UID},,,{K3[:-2]},,\n", "line 2"),  # short key
        (HEADER + f"04112233,,,{K3},,\n", "line 2"),  # bad uid
        (HEADER + f"{UID},,,{K3},,\n{UID},,,{K3_2},,\n", "line 3"),  # same uid twice
        ("", "empty"),
    ],
)
def test_a_bad_file_is_refused_loudly_naming_the_problem(tmp_path, text, needle):
    with pytest.raises(KeyFileError, match=needle):
        load_keys(write(tmp_path, text))


def test_a_missing_file_is_an_error(tmp_path):
    with pytest.raises(KeyFileError, match="not found"):
        load_keys(tmp_path / "nope.csv")


def test_error_messages_never_contain_the_key(tmp_path):
    with pytest.raises(KeyFileError) as exc:
        load_keys(write(tmp_path, HEADER + f"{UID},,,{K3}ZZ,,\n"))
    assert K3 not in str(exc.value)
