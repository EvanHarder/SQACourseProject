# test_models.py
#
# Statement coverage for every method in models.py (User, Game, OwnedGame).
#
# Test IDs (MD-01 to MD-09) match the test report.

import pytest

from models import MAX_CREDIT_CENTS, Game, OwnedGame, User


class TestUser:

    # MD-01: the constructor stores its fields
    def test_constructor(self):
        user = User("alice", "FS", 1250)
        assert (user.username, user.user_type, user.credit_cents) == ("alice", "FS", 1250)

    # MD-02: can_afford is True for more and exact credit, False for less
    @pytest.mark.parametrize("amount, expected", [(999, True), (1000, True), (1001, False)])
    def test_can_afford(self, amount, expected):
        assert User("alice", "FS", 1000).can_afford(amount) is expected

    # MD-03: add_credit adds the amount
    def test_add_credit_normal(self):
        user = User("alice", "FS", 1000)
        user.add_credit(500)
        assert user.credit_cents == 1500

    # MD-04: add_credit reaching exactly the maximum is allowed
    def test_add_credit_exactly_max(self):
        user = User("alice", "FS", MAX_CREDIT_CENTS - 100)
        user.add_credit(100)
        assert user.credit_cents == MAX_CREDIT_CENTS

    # MD-05: add_credit past the maximum is capped
    def test_add_credit_over_cap(self):
        user = User("alice", "FS", MAX_CREDIT_CENTS - 100)
        user.add_credit(500)
        assert user.credit_cents == MAX_CREDIT_CENTS

    # MD-06: remove_credit subtracts the amount
    def test_remove_credit(self):
        user = User("alice", "FS", 1000)
        user.remove_credit(400)
        assert user.credit_cents == 600

    # MD-07: remove_credit can take the balance to exactly zero
    def test_remove_credit_to_zero(self):
        user = User("alice", "FS", 1000)
        user.remove_credit(1000)
        assert user.credit_cents == 0


class TestGame:

    # MD-08: the constructor stores its fields
    def test_constructor(self):
        game = Game("Hades", "selluser", 2500)
        assert (game.name, game.seller, game.price_cents) == ("Hades", "selluser", 2500)


class TestOwnedGame:

    # MD-09: the constructor stores its fields
    def test_constructor(self):
        owned = OwnedGame("Hades", "buyuser")
        assert (owned.game_name, owned.owner) == ("Hades", "buyuser")
