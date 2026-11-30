# processor.py

from models import MAX_CREDIT_CENTS, User, Game, OwnedGame

class TransactionProcessor:
    # Applies transactions to the users, games and collection
    def __init__(self, users, games, collection, error_log):
        # Store the data to change and the error log to report to.
        # data_files gives lists, so users and games are kept as dictionaries
        # (username -> User, game name -> Game) to find them quickly by name.
        self.users = {user.username: user for user in users}
        self.games = {game.name: game for game in games}
        self.collection = collection
        self.error_log = error_log

    # Reports a constraint error that names the transaction, e.g. "create newuser: username already exists."
    def _error(self, t, message):
        self.error_log.constraint(t.describe() + ": " + message)

    # True if adding the amount would take the user over the maximum credit.
    @staticmethod
    def _over_cap(user, amount_cents):
        return user.credit_cents + amount_cents > MAX_CREDIT_CENTS


    def process_all(self, transactions):
        # Sends each transaction to the right apply method 
        handlers = {
            "01": self.apply_create,
            "02": self.apply_delete,
            "03": self.apply_sell,
            "04": self.apply_buy,
            "05": self.apply_refund,
            "06": self.apply_addcredit,
        }

        for t in transactions:
            handler = handlers.get(t.code)
            if handler is not None:
                handler(t)

    def apply_create(self, t):
        # Check if the username already exists
        if t.username in self.users:
            self._error(t, "username already exists.")
            return

        self.users[t.username] = User(t.username, t.user_type, t.credit_cents)

    def apply_delete(self, t):
        # Remove the user, their games for sale and their collection
        if t.username not in self.users:
            self._error(t, "user does not exist.")
            return
        del self.users[t.username]

        # Remove the user's games for sale
        for name in [n for n, g in self.games.items()
                     if g.seller == t.username]:
            del self.games[name]

        # Remove the user's collection
        self.collection[:] = [o for o in self.collection
                              if o.owner != t.username]

    def apply_sell(self, t):
        # Add games to list
        seller = t.seller if t.seller else t.username

        # A game name that is already for sale can't be listed again
        if t.game_name in self.games:
            self._error(t, "game is already for sale.")
            return

        self.games[t.game_name] = Game(t.game_name, seller, t.price_cents)

    def apply_buy(self, t):
        # Move credit from buyer to seller and add the game to the buyer's collection
        buyer = self.users.get(t.buyer)
        seller = self.users.get(t.seller)
        if buyer is None or seller is None:
            self._error(t, "buyer and seller must be current users.")
            return

        # The game must be for sale by that seller
        listing = self.games.get(t.game_name)
        if listing is None or listing.seller != t.seller:
            self._error(t, "game is not for sale.")
            return

        # The buyer can't already own it
        if any(o.game_name == t.game_name and o.owner == t.buyer
               for o in self.collection):
            self._error(t, "buyer already owns this game.")
            return

        # The price must match the listing
        if t.price_cents != listing.price_cents:
            self._error(t, "price does not match the listing.")
            return

        # Check if the buyer can afford the game
        if not buyer.can_afford(t.price_cents):
            self._error(t, "insufficient credit.")
            return

        # The seller's credit can't go over the maximum
        if self._over_cap(seller, t.price_cents):
            self._error(t, "seller's credit would exceed the maximum.")
            return

        buyer.remove_credit(t.price_cents)
        seller.add_credit(t.price_cents)
        self.collection.append(OwnedGame(t.game_name, t.buyer))

    def apply_refund(self, t):
        # Move credit from seller to buyer
        buyer = self.users.get(t.buyer)
        seller = self.users.get(t.seller)
        if buyer is None or seller is None:
            self._error(t, "user does not exist.")
            return
        if not seller.can_afford(t.credit_cents):
            self._error(t, "insufficient credit.")
            return
        if self._over_cap(buyer, t.credit_cents):
            self._error(t, "buyer's credit would exceed the maximum.")
            return

        seller.remove_credit(t.credit_cents)
        buyer.add_credit(t.credit_cents)

    def apply_addcredit(self, t):
        # Add credit to the user, if they exist
        user = self.users.get(t.username)
        if user is None:
            self._error(t, "user does not exist.")
            return

        # Going over the maximum is an error, not a silent cap
        if self._over_cap(user, t.credit_cents):
            self._error(t, "credit would exceed the maximum.")
            return

        user.add_credit(t.credit_cents)
