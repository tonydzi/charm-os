"""Regression for charm-os#3 (second case): a lost hook offset must not re-read the transcript.

The hook keeps its per-session byte offset in the temp dir, which a reboot may clear. Before the
fix a missing offset file meant "start at byte 0", so the next turn re-read the whole transcript
(when under MAX_NEW_BYTES) and wrote one duplicate, oversized row whose ask was only the last user
message. The hook must instead resume from the ledger's own MAX(byte_end) for that session.
Does not cover: a transcript that was truncated or rewritten (ledger mark beyond EOF -> byte 0).
Run: python -m unittest modules/turnstate/test_lost_offset.py  (stdlib only)
updated: 2026-12-01
"""
import glob, json, os, sqlite3, subprocess, sys, tempfile, unittest

HERE = os.path.dirname(os.path.abspath(__file__))
HOOK = os.path.join(HERE, "turnstate_hook.py")


def turn(i):
    """One user + one assistant transcript record, as bytes."""
    u = {"type": "user", "message": {"role": "user", "content": "ask number %d" % i}}
    a = {"type": "assistant",
         "message": {"role": "assistant", "content": [{"type": "text", "text": "answer %d" % i}]}}
    return (json.dumps(u) + "\n" + json.dumps(a) + "\n").encode()


class LostOffset(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp()
        self.offdir = os.path.join(self.tmp, "off")       # the hook's temp dir, wiped by "reboot"
        os.makedirs(self.offdir)
        self.sid = "lostoff-%d" % os.getpid()
        self.tpath = os.path.join(self.tmp, self.sid + ".jsonl")
        self.db = os.path.join(self.tmp, "ts", "ledger.db")
        # TMPDIR is read on POSIX, TEMP/TMP on Windows: set all three so the offset lands in offdir
        self.env = dict(os.environ, CHARMOS_TURNSTATE_DB=self.db,
                        TMPDIR=self.offdir, TEMP=self.offdir, TMP=self.offdir)

    def hook(self):
        payload = json.dumps({"session_id": self.sid, "transcript_path": self.tpath, "cwd": self.tmp})
        subprocess.run([sys.executable, HOOK], input=payload.encode(), env=self.env, check=True)

    def rows(self):
        con = sqlite3.connect(self.db)
        try:
            return con.execute("SELECT byte_start, byte_end, ask FROM turns WHERE session_id=? "
                               "ORDER BY id", (self.sid,)).fetchall()
        finally:
            con.close()

    def test_lost_offset_resumes_from_ledger(self):
        for i in range(3):                                # three normal turns, hook after each
            with open(self.tpath, "ab") as f:
                f.write(turn(i))
            self.hook()
        before = self.rows()
        self.assertEqual(len(before), 3)
        offs = glob.glob(os.path.join(self.offdir, "charmos-turnstate-*.off"))
        self.assertEqual(len(offs), 1, "offset file must live in the redirected temp dir")
        os.remove(offs[0])                                # reboot cleared the temp dir
        with open(self.tpath, "ab") as f:
            f.write(turn(3))
        self.hook()
        after = self.rows()
        self.assertEqual(len(after), 4)
        covered = before[-1][1]
        self.assertEqual(after[-1][0], covered,
                         "lost offset must resume at the ledger's MAX(byte_end), not at byte 0")
        self.assertEqual(after[-1][1], os.path.getsize(self.tpath))
        self.assertEqual(after[-1][2], "ask number 3")
        # no byte of the transcript is covered by two rows
        for (_s1, e1, _a1), (s2, _e2, _a2) in zip(after, after[1:]):
            self.assertEqual(e1, s2)

    def test_no_ledger_rows_still_starts_at_zero(self):
        with open(self.tpath, "ab") as f:                 # brand-new session: no offset, no rows
            f.write(turn(0))
        self.hook()
        self.assertEqual([(r[0], r[1]) for r in self.rows()], [(0, os.path.getsize(self.tpath))])


if __name__ == "__main__":
    unittest.main()
