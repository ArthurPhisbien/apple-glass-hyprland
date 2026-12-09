import io
from pathlib import Path
from subprocess import CalledProcessError
import tarfile
import tempfile
from unittest import TestCase
from unittest.mock import patch

import mise_a_jour as maj

def package(contents,link=None):
    target=io.BytesIO()
    with tarfile.open(fileobj=target,mode="w") as archive:
        for path,data in contents.items():
            entry=tarfile.TarInfo(path)
            entry.size=len(data)
            archive.addfile(entry,io.BytesIO(data))
        if link:
            entry=tarfile.TarInfo(link)
            entry.type=tarfile.SYMTYPE
            entry.linkname="/etc/passwd"
            archive.addfile(entry)
    return target.getvalue()

class Updates(TestCase):
    def test_refuses_links_outside_files_and_incomplete_packages(self):
        for files,link in [
            ({},None),
            ({"editions/NOEL/../../bad":b"x"},None),
            ({"editions/Normal/a":b"x"},None),
            ({},'editions/NOEL/unsafe'),
        ]:
            with tempfile.TemporaryDirectory() as d:
                with self.assertRaises(ValueError):
                    maj.unpack(package(files,link),Path(d))

    def test_stages_then_selects_and_keeps_old_on_failure(self):
        tree="b"*40
        commit="c"*40
        data={f"editions/NOEL/{p}":b"# contenu\n" for p in maj.REQUIRED}
        def git(repo,*args):
            if args[0]=="init": (repo/".git").mkdir()
            if args[0]=="rev-parse":
                return (commit if args[1]=="FETCH_HEAD^{commit}" else tree).encode()
            if args[0]=="ls-tree":
                return b"100644 blob abcd 10\tfile\n"
            if args[0]=="archive":
                return package(data)
            return b""
        with tempfile.TemporaryDirectory() as d:
            state=Path(d)/"state"
            with patch.object(maj,"git",side_effect=git):
                self.assertEqual(maj.choose(state),maj.ROOT)
                self.assertTrue(maj.check(state))
                self.assertEqual(maj.choose(state),state/tree)
                self.assertFalse(maj.check(state))
            with patch.object(maj,"git",side_effect=CalledProcessError(1,"git")):
                with self.assertRaises(CalledProcessError):
                    maj.check(state)
                self.assertEqual(maj.choose(state),state/tree)
            (state/"pause").touch()
            with patch.object(maj,"git",side_effect=AssertionError):
                self.assertFalse(maj.check(state))
