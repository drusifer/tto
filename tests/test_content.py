import os

import pytest

from tto.content import resolve


@pytest.fixture
def root(tmp_path):
    r = tmp_path / "gate"
    (r / "sub").mkdir(parents=True)
    (r / "index.html").write_text("home")
    (r / "a.txt").write_text("a")
    (r / "sub" / "index.html").write_text("sub home")
    (r / "sub" / "b.txt").write_text("b")
    (r / "bare").mkdir()
    (r / ".secret").write_text("nope")
    (r / ".git").mkdir()
    (r / ".git" / "config").write_text("nope")
    (tmp_path / "outside.txt").write_text("outside")
    return r.resolve()


def test_empty_path_serves_index(root):
    assert resolve(root, "") == root / "index.html"


def test_file_in_root_and_subfolder(root):
    assert resolve(root, "a.txt") == root / "a.txt"
    assert resolve(root, "sub/b.txt") == root / "sub" / "b.txt"


def test_folder_serves_its_index_with_or_without_slash(root):
    assert resolve(root, "sub") == root / "sub" / "index.html"
    assert resolve(root, "sub/") == root / "sub" / "index.html"


def test_folder_without_index_is_not_listed(root):
    assert resolve(root, "bare") is None
    assert resolve(root, "bare/") is None


def test_missing_file(root):
    assert resolve(root, "nope.txt") is None


@pytest.mark.parametrize(
    "rel",
    [
        "../outside.txt",
        "sub/../../outside.txt",
        "..",
        "../",
        "sub/..%2f..%2foutside.txt",
        "%2e%2e/outside.txt",
        "..\\outside.txt",
        "/etc/passwd",
        "//etc/passwd",
        "a.txt\x00.png",
        "sub/./../../outside.txt",
    ],
)
def test_escape_attempts(root, rel):
    assert resolve(root, rel) is None


def test_absolute_path_cannot_replace_root(root, tmp_path):
    assert resolve(root, str(tmp_path / "outside.txt")) is None


def test_symlink_pointing_outside_is_not_followed(root, tmp_path):
    os.symlink(tmp_path / "outside.txt", root / "link.txt")
    assert resolve(root, "link.txt") is None


def test_symlinked_folder_pointing_outside_is_not_followed(root, tmp_path):
    outside = tmp_path / "outdir"
    outside.mkdir()
    (outside / "x.txt").write_text("x")
    os.symlink(outside, root / "linkdir")
    assert resolve(root, "linkdir/x.txt") is None


def test_symlink_staying_inside_is_fine(root):
    os.symlink(root / "a.txt", root / "alias.txt")
    assert resolve(root, "alias.txt") == root / "a.txt"


def test_index_symlink_out_is_not_followed(root, tmp_path):
    (root / "bare" / "index.html").symlink_to(tmp_path / "outside.txt")
    assert resolve(root, "bare/") is None


@pytest.mark.parametrize("rel", [".secret", ".git/config", "sub/.hidden", ".git"])
def test_dotfiles_and_dot_folders_are_hidden(root, rel):
    assert resolve(root, rel) is None
