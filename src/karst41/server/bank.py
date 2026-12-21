"""Hand and bank balances remain separate (game design 8.1 / death 5.4)."""

from karst41.server.players import Player


def exchange(hand: int, account: int, amount: int, deposit: bool) -> tuple[int, int]:
    if type(amount) is not int or amount <= 0:
        raise ValueError("Enter a positive whole number of chits.")
    if (hand if deposit else account) < amount:
        raise ValueError("You do not have that many chits.")
    return (hand-amount, account+amount) if deposit else (hand+amount, account-amount)


def transfer(player: Player, amount: int, deposit: bool) -> None:
    player.chits_hand, player.chits_bank = exchange(player.chits_hand, player.chits_bank, amount, deposit)


def statement(player: Player, choice: str) -> dict[str, str]:
    """Explain risk before an amount is entered. No forecast of a death."""
    hand, account = player.chits_hand, player.chits_bank
    options = {
        "deposit": ("Deposit", f"Up to {hand} from your hand.",
                    "You lose part of what you carry when you die. Your deposit stays here.",
                    "Count them out. Enter the amount to put away."),
        "withdraw": ("Withdraw", f"Up to {account} from your account.",
                     "Carry these chits to spend at a counter. Your hand is at risk when you die.",
                     "Enter the amount to take with you."),
        "impound": ("Personal impound", "Protected goods and chits",
                    "If you lose a lease, ask for your things here. Check the fee before you reclaim them.",
                    "Enter to see what the branch holds for you."),
        "market_delivery": ("Market deliveries", "Fee-free collection",
                            "Collect your purchases here. Make room in your bag first.",
                            "Enter to check the delivery shelf."),
    }
    name, offer, facts, note = options[choice]
    return {"mode": "bank", "summary": f"Hand {hand}    /    Bank {account}    /    Clone debt {player.clone_debt}",
            "art": "item-wicket", "name": name, "offer": offer, "facts": facts, "note": note,
            "handling": "A tray slides out between the bars. A small mirror shows your hands from the other side."}
