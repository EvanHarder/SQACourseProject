# test_processor.py
#
# Statement coverage for every method in processor.py (TransactionProcessor).
#
# Test IDs (PR-01 to PR-45) match the test report

from unittest.mock import Mock

import pytest

from models import MAX_CREDIT_CENTS, Game, OwnedGame, User
from processor import TransactionProcessor
from transaction_file import Transaction


class FakeErrorLog:
    def __init__(self):
        self.messages = []

    def constraint(self, message):
        self.messages.append(message)


# Builds a processor with the given data and returns it with its fake error log.
def make_processor(users=None, games=None, collection=None):
    log = FakeErrorLog()
    processor = TransactionProcessor(users or [], games or [], collection if collection is not None else [], log)
    return processor, log


# A buy setup: buyuser has $50.00, selluser has $10.00, Hades is listed at $25.00
def buy_setup(buyer_credit=5000, seller_credit=1000, listed=True, owned=False):
    users = [User("buyuser", "BS", buyer_credit), User("selluser", "SS", seller_credit)]
    games = [Game("Hades", "selluser", 2500)] if listed else []
    collection = [OwnedGame("Hades", "buyuser")] if owned else []
    return make_processor(users, games, collection)


def buy_transaction(price=2500):
    return Transaction("04", username="buyuser", game_name="Hades", seller="selluser",
                       buyer="buyuser", price_cents=price)


def refund_transaction(credit=1500):
    return Transaction("05", username="buyuser", seller="selluser", buyer="buyuser", credit_cents=credit)


# Checks that exactly one error was reported.
def assert_one_error(log):
    assert len(log.messages) == 1


class TestInit:

    # PR-01: users and games become dictionaries keyed by username and game name
    def test_lists_become_dictionaries(self):
        alice, bob = User("alice", "FS", 0), User("bob", "BS", 0)
        hades, celeste = Game("Hades", "alice", 100), Game("Celeste", "bob", 200)
        processor, _ = make_processor([alice, bob], [hades, celeste])
        assert processor.users == {"alice": alice, "bob": bob}
        assert processor.games == {"Hades": hades, "Celeste": celeste}

    # PR-02: the collection list and the error log are stored as given
    def test_stores_collection_and_log(self):
        collection = [OwnedGame("Hades", "alice")]
        log = FakeErrorLog()
        processor = TransactionProcessor([], [], collection, log)
        assert processor.collection is collection
        assert processor.error_log is log


class TestProcessAll:

    # PR-03: each code 01 to 06 reaches the right apply method
    @pytest.mark.parametrize("code, method", [
        ("01", "apply_create"), ("02", "apply_delete"), ("03", "apply_sell"),
        ("04", "apply_buy"), ("05", "apply_refund"), ("06", "apply_addcredit"),
    ])
    def test_code_reaches_right_method(self, code, method):
        processor, _ = make_processor()
        mocks = {name: Mock() for name in ("apply_create", "apply_delete", "apply_sell",
                                           "apply_buy", "apply_refund", "apply_addcredit")}
        for name, mock in mocks.items():
            setattr(processor, name, mock)
        t = Transaction(code)
        processor.process_all([t])
        for name, mock in mocks.items():
            if name == method:
                mock.assert_called_once_with(t)
            else:
                mock.assert_not_called()

    # PR-04: an unknown code does nothing
    @pytest.mark.parametrize("code", ["07", "00", "99"])
    def test_unknown_code_does_nothing(self, code):
        processor, log = make_processor([User("alice", "FS", 100)])
        processor.process_all([Transaction(code, username="alice")])
        assert list(processor.users) == ["alice"]
        assert processor.users["alice"].credit_cents == 100
        assert processor.games == {} and processor.collection == [] and log.messages == []

    # PR-05: transactions are applied in order
    def test_process_all_in_order(self):
        processor, log = make_processor()
        processor.process_all([
            Transaction("01", username="alice", user_type="FS", credit_cents=0),
            Transaction("06", username="alice", user_type="FS", credit_cents=500),
        ])
        assert processor.users["alice"].credit_cents == 500
        assert log.messages == []


class TestApplyCreate:

    # PR-06: a new user is added with the given type and credit
    def test_create_new_user(self):
        processor, log = make_processor()
        processor.apply_create(Transaction("01", username="newuser", user_type="FS", credit_cents=300))
        user = processor.users["newuser"]
        assert (user.username, user.user_type, user.credit_cents) == ("newuser", "FS", 300)
        assert log.messages == []

    # PR-07: an existing username gives an error and the user is unchanged
    def test_create_existing_user(self):
        processor, log = make_processor([User("alice", "FS", 100)])
        processor.apply_create(Transaction("01", username="alice", user_type="BS", credit_cents=999))
        assert_one_error(log)
        assert processor.users["alice"].user_type == "FS"
        assert processor.users["alice"].credit_cents == 100


class TestApplyDelete:

    # PR-08: the user is removed, with their games for sale and collection entries
    def test_delete_removes_user_games_and_collection(self):
        processor, log = make_processor(
            [User("alice", "FS", 0), User("bob", "FS", 0)],
            [Game("Hades", "alice", 100)],
            [OwnedGame("Celeste", "alice")],
        )
        processor.apply_delete(Transaction("02", username="alice", user_type="FS"))
        assert "alice" not in processor.users
        assert "Hades" not in processor.games
        assert processor.collection == []
        assert log.messages == []

    # PR-09: other users' games, collection entries and accounts stay
    def test_delete_keeps_other_users_data(self):
        bob_game = Game("Celeste", "bob", 200)
        bob_owned = OwnedGame("Portal 2", "bob")
        processor, _ = make_processor(
            [User("alice", "FS", 0), User("bob", "FS", 0)],
            [Game("Hades", "alice", 100), bob_game],
            [OwnedGame("Hades", "alice"), bob_owned],
        )
        processor.apply_delete(Transaction("02", username="alice", user_type="FS"))
        assert list(processor.users) == ["bob"]
        assert processor.games == {"Celeste": bob_game}
        assert processor.collection == [bob_owned]

    # PR-10: a missing user gives an error and nothing changes
    def test_delete_missing_user(self):
        processor, log = make_processor([User("bob", "FS", 0)], [Game("Celeste", "bob", 200)])
        processor.apply_delete(Transaction("02", username="ghost", user_type="FS"))
        assert_one_error(log)
        assert list(processor.users) == ["bob"]
        assert list(processor.games) == ["Celeste"]


class TestApplySell:

    # PR-11: the game is added with its seller and price
    def test_sell_adds_game(self):
        processor, log = make_processor([User("alice", "SS", 0)])
        processor.apply_sell(Transaction("03", game_name="Hades", seller="alice", price_cents=2500))
        game = processor.games["Hades"]
        assert (game.name, game.seller, game.price_cents) == ("Hades", "alice", 2500)
        assert log.messages == []

    # PR-12: with no seller on the transaction, the username is used
    def test_sell_falls_back_to_username(self):
        processor, _ = make_processor([User("alice", "SS", 0)])
        processor.apply_sell(Transaction("03", username="alice", game_name="Hades", price_cents=2500))
        assert processor.games["Hades"].seller == "alice"

    # PR-13 (SHOULD FAIL): a game name already for sale gives an error and keeps the old listing
    def test_sell_game_already_for_sale(self):
        processor, log = make_processor(
            [User("alice", "SS", 0), User("bob", "SS", 0)], [Game("Hades", "alice", 2500)])
        processor.apply_sell(Transaction("03", game_name="Hades", seller="bob", price_cents=100))
        assert_one_error(log)
        assert processor.games["Hades"].seller == "alice"
        assert processor.games["Hades"].price_cents == 2500


class TestApplyBuy:

    # PR-14: success moves credit and adds the game to the buyer's collection
    def test_buy_success(self):
        processor, log = buy_setup()
        processor.apply_buy(buy_transaction())
        assert processor.users["buyuser"].credit_cents == 2500
        assert processor.users["selluser"].credit_cents == 3500
        assert [(o.game_name, o.owner) for o in processor.collection] == [("Hades", "buyuser")]
        assert log.messages == []

    # PR-15: a missing buyer gives an error and nothing changes
    def test_buy_missing_buyer(self):
        processor, log = buy_setup()
        del processor.users["buyuser"]
        processor.apply_buy(buy_transaction())
        assert_one_error(log)
        assert processor.users["selluser"].credit_cents == 1000
        assert processor.collection == []

    # PR-16: a missing seller gives an error and nothing changes
    def test_buy_missing_seller(self):
        processor, log = buy_setup()
        del processor.users["selluser"]
        processor.apply_buy(buy_transaction())
        assert_one_error(log)
        assert processor.users["buyuser"].credit_cents == 5000
        assert processor.collection == []

    # PR-17: a buyer who can't afford it gives an error and nothing changes
    def test_buy_cannot_afford(self):
        processor, log = buy_setup(buyer_credit=2499)
        processor.apply_buy(buy_transaction())
        assert_one_error(log)
        assert processor.users["buyuser"].credit_cents == 2499
        assert processor.users["selluser"].credit_cents == 1000
        assert processor.collection == []

    # PR-18: a buyer with exactly the price can buy
    def test_buy_exact_credit(self):
        processor, log = buy_setup(buyer_credit=2500)
        processor.apply_buy(buy_transaction())
        assert processor.users["buyuser"].credit_cents == 0
        assert len(processor.collection) == 1
        assert log.messages == []

    # PR-19 (SHOULD FAIL): a game that isn't for sale gives an error
    def test_buy_game_not_for_sale(self):
        processor, log = buy_setup(listed=False)
        processor.apply_buy(buy_transaction())
        assert_one_error(log)
        assert processor.users["buyuser"].credit_cents == 5000
        assert processor.users["selluser"].credit_cents == 1000
        assert processor.collection == []

    # PR-20 (SHOULD FAIL): a game the buyer already owns gives an error
    def test_buy_already_owned(self):
        processor, log = buy_setup(owned=True)
        processor.apply_buy(buy_transaction())
        assert_one_error(log)
        assert processor.users["buyuser"].credit_cents == 5000
        assert processor.users["selluser"].credit_cents == 1000
        assert len(processor.collection) == 1

    # PR-21 (SHOULD FAIL): a price that doesn't match the listing gives an error
    @pytest.mark.parametrize("price", [2400, 2600])
    def test_buy_price_mismatch(self, price):
        processor, log = buy_setup()
        processor.apply_buy(buy_transaction(price=price))
        assert_one_error(log)
        assert processor.users["buyuser"].credit_cents == 5000
        assert processor.users["selluser"].credit_cents == 1000
        assert processor.collection == []

    # PR-22 (SHOULD FAIL): a seller who would go over the maximum gives an error
    def test_buy_seller_over_cap(self):
        processor, log = buy_setup(seller_credit=MAX_CREDIT_CENTS - 100)
        processor.apply_buy(buy_transaction())
        assert_one_error(log)
        assert processor.users["buyuser"].credit_cents == 5000
        assert processor.users["selluser"].credit_cents == MAX_CREDIT_CENTS - 100
        assert processor.collection == []


class TestApplyRefund:

    # PR-23: success moves credit from the seller to the buyer
    def test_refund_success(self):
        processor, log = make_processor([User("buyuser", "BS", 1000), User("selluser", "SS", 2000)])
        processor.apply_refund(refund_transaction(1500))
        assert processor.users["buyuser"].credit_cents == 2500
        assert processor.users["selluser"].credit_cents == 500
        assert log.messages == []

    # PR-24: a missing buyer or seller gives an error and nothing changes
    @pytest.mark.parametrize("missing", ["buyuser", "selluser"])
    def test_refund_missing_user(self, missing):
        processor, log = make_processor([User("buyuser", "BS", 1000), User("selluser", "SS", 2000)])
        del processor.users[missing]
        processor.apply_refund(refund_transaction(1500))
        assert_one_error(log)
        for user in processor.users.values():
            assert user.credit_cents in (1000, 2000)

    # PR-25: a seller who can't afford it gives an error and nothing changes
    def test_refund_seller_cannot_afford(self):
        processor, log = make_processor([User("buyuser", "BS", 1000), User("selluser", "SS", 1499)])
        processor.apply_refund(refund_transaction(1500))
        assert_one_error(log)
        assert processor.users["buyuser"].credit_cents == 1000
        assert processor.users["selluser"].credit_cents == 1499

    # PR-26: a seller with exactly the refund amount can refund
    def test_refund_exact_credit(self):
        processor, log = make_processor([User("buyuser", "BS", 0), User("selluser", "SS", 1500)])
        processor.apply_refund(refund_transaction(1500))
        assert processor.users["selluser"].credit_cents == 0
        assert processor.users["buyuser"].credit_cents == 1500
        assert log.messages == []

    # PR-27 (SHOULD FAIL): a buyer who would go over the maximum gives an error
    def test_refund_buyer_over_cap(self):
        processor, log = make_processor(
            [User("buyuser", "BS", MAX_CREDIT_CENTS - 100), User("selluser", "SS", 2000)])
        processor.apply_refund(refund_transaction(1500))
        assert_one_error(log)
        assert processor.users["buyuser"].credit_cents == MAX_CREDIT_CENTS - 100
        assert processor.users["selluser"].credit_cents == 2000


class TestApplyAddCredit:

    # PR-28: success adds the credit
    def test_addcredit_success(self):
        processor, log = make_processor([User("alice", "FS", 1000)])
        processor.apply_addcredit(Transaction("06", username="alice", user_type="FS", credit_cents=500))
        assert processor.users["alice"].credit_cents == 1500
        assert log.messages == []

    # PR-29: a missing user gives an error
    def test_addcredit_missing_user(self):
        processor, log = make_processor([User("alice", "FS", 1000)])
        processor.apply_addcredit(Transaction("06", username="ghost", user_type="FS", credit_cents=500))
        assert_one_error(log)
        assert processor.users["alice"].credit_cents == 1000

    # PR-30: reaching exactly the maximum is allowed
    def test_addcredit_exactly_max(self):
        processor, log = make_processor([User("alice", "FS", MAX_CREDIT_CENTS - 500)])
        processor.apply_addcredit(Transaction("06", username="alice", user_type="FS", credit_cents=500))
        assert processor.users["alice"].credit_cents == MAX_CREDIT_CENTS
        assert log.messages == []

    # PR-31 (SHOULD FAIL): going over the maximum gives an error instead of a silent cap
    def test_addcredit_over_cap(self):
        processor, log = make_processor([User("alice", "FS", MAX_CREDIT_CENTS - 500)])
        processor.apply_addcredit(Transaction("06", username="alice", user_type="FS", credit_cents=501))
        assert_one_error(log)
        assert processor.users["alice"].credit_cents == MAX_CREDIT_CENTS - 500


class TestErrorMessagesNameTransaction:
    # (SHOULD FAIL) every error message must include t.describe()

    # Each scenario returns the processor, its log, the method to call and the transaction.
    @staticmethod
    def _create_exists():
        processor, log = make_processor([User("alice", "FS", 0)])
        return processor, log, processor.apply_create, Transaction("01", username="alice", user_type="FS")

    @staticmethod
    def _delete_missing():
        processor, log = make_processor()
        return processor, log, processor.apply_delete, Transaction("02", username="ghost", user_type="FS")

    @staticmethod
    def _sell_duplicate():
        processor, log = make_processor([User("alice", "SS", 0)], [Game("Hades", "alice", 100)])
        return processor, log, processor.apply_sell, Transaction("03", game_name="Hades", seller="alice", price_cents=100)

    @staticmethod
    def _buy_missing_user():
        processor, log = buy_setup()
        del processor.users["buyuser"]
        return processor, log, processor.apply_buy, buy_transaction()

    @staticmethod
    def _buy_cannot_afford():
        processor, log = buy_setup(buyer_credit=0)
        return processor, log, processor.apply_buy, buy_transaction()

    @staticmethod
    def _buy_not_for_sale():
        processor, log = buy_setup(listed=False)
        return processor, log, processor.apply_buy, buy_transaction()

    @staticmethod
    def _buy_already_owned():
        processor, log = buy_setup(owned=True)
        return processor, log, processor.apply_buy, buy_transaction()

    @staticmethod
    def _buy_price_mismatch():
        processor, log = buy_setup()
        return processor, log, processor.apply_buy, buy_transaction(price=1)

    @staticmethod
    def _buy_seller_over_cap():
        processor, log = buy_setup(seller_credit=MAX_CREDIT_CENTS)
        return processor, log, processor.apply_buy, buy_transaction()

    @staticmethod
    def _refund_missing_user():
        processor, log = make_processor([User("buyuser", "BS", 0)])
        return processor, log, processor.apply_refund, refund_transaction()

    @staticmethod
    def _refund_cannot_afford():
        processor, log = make_processor([User("buyuser", "BS", 0), User("selluser", "SS", 0)])
        return processor, log, processor.apply_refund, refund_transaction()

    @staticmethod
    def _refund_buyer_over_cap():
        processor, log = make_processor(
            [User("buyuser", "BS", MAX_CREDIT_CENTS), User("selluser", "SS", 2000)])
        return processor, log, processor.apply_refund, refund_transaction()

    @staticmethod
    def _addcredit_missing():
        processor, log = make_processor()
        return processor, log, processor.apply_addcredit, Transaction("06", username="ghost", user_type="FS", credit_cents=1)

    @staticmethod
    def _addcredit_over_cap():
        processor, log = make_processor([User("alice", "FS", MAX_CREDIT_CENTS)])
        return processor, log, processor.apply_addcredit, Transaction("06", username="alice", user_type="FS", credit_cents=1)

    # PR-32 to PR-45: one scenario per error message in processor.py
    @pytest.mark.parametrize("scenario", [
        "_create_exists", "_delete_missing", "_sell_duplicate", "_buy_missing_user",
        "_buy_cannot_afford", "_buy_not_for_sale", "_buy_already_owned", "_buy_price_mismatch",
        "_buy_seller_over_cap", "_refund_missing_user", "_refund_cannot_afford",
        "_refund_buyer_over_cap", "_addcredit_missing", "_addcredit_over_cap",
    ])

    def test_error_names_transaction(self, scenario):
        _, log, method, t = getattr(self, scenario)()
        method(t)
        assert len(log.messages) == 1
        assert t.describe() in log.messages[0]
