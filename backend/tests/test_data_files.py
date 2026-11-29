# Statement coverage for data_files.py. Test IDs (DF-01 to DF-34) match
# the Phase 5 test report.

import os

import pytest

from data_files import (
    ACCOUNT_WIDTH,
    COLLECTION_WIDTH,
    GAME_WIDTH,
    AccountsFile,
    CollectionFile,
    GamesFile,
    _DataFile,
)
from models import Game, OwnedGame, User


BACKEND_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SAMPLE_DIR = os.path.join(BACKEND_DIR, "sample")


def _sample_lines(name):
    with open(os.path.join(SAMPLE_DIR, name), "r") as file:
        return file.read().splitlines()


def _write_lines(tmp_path, lines, name="data.txt"):
    path = tmp_path / name
    path.write_text("".join(line + "\n" for line in lines))
    return str(path)


def _expect_fatal(capsys, action, expected):
    with pytest.raises(SystemExit) as stopped:
        action()
    assert stopped.value.code == 1
    assert capsys.readouterr().out == expected


class TestDataFile:

    # DF-01: read valid sample accounts and return parsed records
    def test_read_valid_file(self):
        accounts = AccountsFile.read(os.path.join(SAMPLE_DIR, "accounts.txt"))
        assert [user.username for user in accounts] == [
            "admin", "fulluser", "buyuser", "selluser", "pooruser",
            "richuser", "abcdefghijklmno", "manager",
        ]

    # DF-02: opening a missing file is fatal
    def test_read_missing_file(self, tmp_path, capsys):
        path = str(tmp_path / "missing.txt")
        _expect_fatal(capsys, lambda: AccountsFile.read(path), "ERROR: " + path + ": cannot open file\n")

    # DF-03: read rejects a line with the wrong width
    def test_read_wrong_width(self, tmp_path, capsys):
        path = _write_lines(tmp_path, ["short", AccountsFile._end_record()])
        _expect_fatal(
            capsys,
            lambda: AccountsFile.read(path),
            "ERROR: " + path + ": line 1: line must be exactly "
            + str(ACCOUNT_WIDTH) + " characters\n",
        )

    # DF-04: read requires an END line
    def test_read_missing_end(self, tmp_path, capsys):
        path = _write_lines(tmp_path, [])
        _expect_fatal(
            capsys,
            lambda: AccountsFile.read(path),
            "ERROR: " + path + ": line 1: missing END line\n",
        )

    # DF-05: read rejects END before the last line
    def test_read_end_not_last(self, tmp_path, capsys):
        path = _write_lines(tmp_path, [AccountsFile._end_record(), _sample_lines("accounts.txt")[0]])
        _expect_fatal(capsys, lambda: AccountsFile.read(path),
                      "ERROR: " + path + ": line 1: END must be the last line\n")

    # DF-06: a repeated END marker before the final line is rejected
    def test_read_duplicate_end(self, tmp_path, capsys):
        end = AccountsFile._end_record()
        path = _write_lines(tmp_path, [end, end])
        _expect_fatal(capsys, lambda: AccountsFile.read(path),
                      "ERROR: " + path + ": line 1: END must be the last line\n")

    # DF-07: accounts with repeated usernames are fatal (regression test) ORIGINAL FAILED TEST CHECK DATAFILES UNIQUE_FIELD  = "Username "AND UNCOMMENT WHEN YOU NEED IT TO PASS.
    def test_read_duplicate_username_is_fatal(self, tmp_path, capsys):
        account = _sample_lines("accounts.txt")[0]
        path = _write_lines(tmp_path, [account, account, AccountsFile._end_record()])
        _expect_fatal(capsys, lambda: AccountsFile.read(path),
                      "ERROR: " + path + ": line 2: duplicate username\n")

    # DF-08: write emits all formatted records and END, then read returns the records
    @pytest.mark.parametrize("file_class,sample_name,width", [
        (AccountsFile, "accounts.txt", ACCOUNT_WIDTH),
        (GamesFile, "games.txt", GAME_WIDTH),
        (CollectionFile, "collection.txt", COLLECTION_WIDTH),
    ])
    def test_write_and_read_round_trip(self, tmp_path, file_class, sample_name, width):
        sample = _sample_lines(sample_name)
        record = file_class._parse(sample[0], sample_name, 1)
        path = str(tmp_path / sample_name)
        file_class.write(path, [record])

        with open(path, "r") as file:
            written = file.read().splitlines()
        assert written == [sample[0], file_class._end_record()]
        assert len(written[0]) == width
        reread = file_class.read(path)
        assert len(reread) == 1
        assert file_class._format(reread[0], path, 1) == sample[0]

    # DF-09: _fail reports file and line, then exits
    def test_fail_prints_and_exits(self, capsys):
        _expect_fatal(capsys, lambda: _DataFile._fail("accounts.txt", 4, "bad record"),
                      "ERROR: accounts.txt: line 4: bad record\n")

    # DF-10: _text_field removes right padding
    def test_text_field_returns_unpadded_text(self):
        assert _DataFile._text_field("alice          ", "f.txt", 1, "username", 15) == "alice"

    # DF-11: _text_field rejects blank, reserved, oversized, leading-space and tab values
    @pytest.mark.parametrize("field", [" " * 16, "END             ", "abcdefghijklmnop",
                                       " alice          ", "ali\tce          "])
    def test_text_field_rejects_bad_text(self, capsys, field):
        _expect_fatal(
            capsys,
            lambda: _DataFile._text_field(field, "f.txt", 2, "username", 15),
            "ERROR: f.txt: line 2: bad username field\n",
        )

    # DF-12: _money_field converts fixed-width dollars and cents to cents
    def test_money_field_returns_cents(self):
        assert _DataFile._money_field("001000.25", "f.txt", 1, "credit", 6) == 100025

    # DF-13: _money_field rejects wrong width, decimal placement and non-digits
    @pytest.mark.parametrize("field", ["1000.25", "001000,25", "00A000.25", "001000.2X"])
    def test_money_field_rejects_bad_amount(self, capsys, field):
        _expect_fatal(
            capsys,
            lambda: _DataFile._money_field(field, "f.txt", 3, "credit", 6),
            "ERROR: f.txt: line 3: bad credit field\n",
        )

    # DF-14: _format_text validates and pads a value to the requested width
    def test_format_text_pads_valid_text(self):
        assert _DataFile._format_text("alice", "f.txt", 1, "username", 16, 15) == "alice           "

    # DF-15: _format_text rejects invalid types, blank/reserved/long text and whitespace errors
    @pytest.mark.parametrize("value", [None, "", "END", "abcdefghijklmnop", " alice", "alice ",
                                       "ali\tce"])
    def test_format_text_rejects_bad_text(self, capsys, value):
        _expect_fatal(
            capsys,
            lambda: _DataFile._format_text(value, "f.txt", 2, "username", 16, 15),
            "ERROR: f.txt: line 2: bad username field\n",
        )

    # DF-16: _format_money zero-fills dollars and keeps two cents digits
    @pytest.mark.parametrize("amount,formatted", [(0, "000000.00"), (1500, "000015.00"),
                                                  (99999999, "999999.99")])
    def test_format_money_formats_cents(self, amount, formatted):
        assert _DataFile._format_money(amount, "f.txt", 1, "credit", 9) == formatted

    # DF-17: _format_money rejects non-integers, negative and out-of-range amounts
    @pytest.mark.parametrize("amount", [True, 1.5, -1, 100000000])
    def test_format_money_rejects_bad_amount(self, capsys, amount):
        _expect_fatal(
            capsys,
            lambda: _DataFile._format_money(amount, "f.txt", 5, "credit", 9),
            "ERROR: f.txt: line 5: bad credit field\n",
        )

    # DF-18: _end_line accepts blank or zero suffixes and rejects other lines
    @pytest.mark.parametrize("line,expected", [
        ("END             " + " " * 11, True),
        ("END             " + "  " + " " + "000000.00", True),
        ("alice           " + " " * 11, False),
        ("END             " + " " * 2 + " " + "000000.01", False),
        ("ENDX            " + " " * 11, False),
    ])
    def test_end_line(self, line, expected):
        assert _DataFile._end_line(line, 16, " " * 2 + " " + "000000.00") is expected


@pytest.mark.parametrize("file_class,sample_name", [
    (AccountsFile, "accounts.txt"),
    (GamesFile, "games.txt"),
    (CollectionFile, "collection.txt"),
])
class TestEndRecords:

    # DF-19: each _is_end accepts its sample END and rejects a normal record
    def test_is_end(self, file_class, sample_name):
        lines = _sample_lines(sample_name)
        assert file_class._is_end(lines[-1]) is True
        assert file_class._is_end(lines[0]) is False

    # DF-20: each _end_record exactly matches the corresponding sample END
    def test_end_record_matches_sample(self, file_class, sample_name):
        assert file_class._end_record() == _sample_lines(sample_name)[-1]


class TestAccountsFile:

    # DF-21: _parse creates a User from a valid account line
    def test_parse_valid_account(self):
        user = AccountsFile._parse(_sample_lines("accounts.txt")[0], "accounts.txt", 1)
        assert (user.username, user.user_type, user.credit_cents) == ("admin", "AA", 100000)

    # DF-22: _parse rejects an unsupported user type
    def test_parse_bad_user_type(self, capsys):
        line = "alice           ZZ 000000.00"
        _expect_fatal(capsys, lambda: AccountsFile._parse(line, "accounts.txt", 2),
                      "ERROR: accounts.txt: line 2: bad user type field\n")

    # DF-23: _format serializes a valid User
    def test_format_valid_account(self):
        user = User("alice", "FS", 1250)
        assert AccountsFile._format(user, "accounts.txt", 1) == "alice           FS 000012.50"

    # DF-24: _format rejects an unsupported user type
    def test_format_bad_user_type(self, capsys):
        user = User("alice", "ZZ", 0)
        _expect_fatal(capsys, lambda: AccountsFile._format(user, "accounts.txt", 2),
                      "ERROR: accounts.txt: line 2: bad user type field\n")


class TestGamesFile:

    # DF-25: _parse creates a Game from a valid line
    def test_parse_valid_game(self):
        game = GamesFile._parse(_sample_lines("games.txt")[0], "games.txt", 1)
        assert (game.name, game.seller, game.price_cents) == ("Stardew Valley", "selluser", 1500)

    # DF-26: _parse rejects a malformed price
    def test_parse_bad_price(self, capsys):
        line = "Stardew Valley             selluser        0X5.00"
        _expect_fatal(capsys, lambda: GamesFile._parse(line, "games.txt", 3),
                      "ERROR: games.txt: line 3: bad price field\n")

    # DF-27: _format serializes a valid Game
    def test_format_valid_game(self):
        game = Game("Hades", "seller", 2500)
        assert GamesFile._format(game, "games.txt", 1) == "Hades                      seller          025.00"

    # DF-28: _format rejects a malformed seller
    def test_format_bad_seller(self, capsys):
        game = Game("Hades", "bad\tseller", 2500)
        _expect_fatal(capsys, lambda: GamesFile._format(game, "games.txt", 4),
                      "ERROR: games.txt: line 4: bad seller field\n")


class TestCollectionFile:

    # DF-29: _parse creates an OwnedGame from a valid line
    def test_parse_valid_collection_record(self):
        owned = CollectionFile._parse(_sample_lines("collection.txt")[0], "collection.txt", 1)
        assert (owned.game_name, owned.owner) == ("Hades", "buyuser")

    # DF-30: _parse rejects a blank owner
    def test_parse_bad_owner(self, capsys):
        line = "Hades                      " + " " * 15
        _expect_fatal(capsys, lambda: CollectionFile._parse(line, "collection.txt", 5),
                      "ERROR: collection.txt: line 5: bad owner field\n")

    # DF-31: _format serializes a valid OwnedGame
    def test_format_valid_collection_record(self):
        owned = OwnedGame("Portal 2", "alice")
        assert CollectionFile._format(owned, "collection.txt", 1) == "Portal 2                   alice          "

    # DF-32: _format rejects an invalid owner
    def test_format_bad_owner(self, capsys):
        owned = OwnedGame("Portal 2", " alice")
        _expect_fatal(capsys, lambda: CollectionFile._format(owned, "collection.txt", 3),
                      "ERROR: collection.txt: line 3: bad owner field\n")


class TestDataFileExtra:

    # DF-33: write to a path that can't be opened is fatal
    def test_write_cannot_open(self, tmp_path, capsys):
        path = str(tmp_path)  # a folder, so it can't be opened as a file
        _expect_fatal(capsys, lambda: AccountsFile.write(path, []), "ERROR: " + path + ": cannot write file\n")

    # DF-34: _parse rejects a missing space between the user type and the credit
    def test_parse_bad_separator(self, capsys):
        line = "alice           FSX000000.00"
        _expect_fatal(capsys, lambda: AccountsFile._parse(line, "accounts.txt", 2), "ERROR: accounts.txt: line 2: bad account separator\n")
