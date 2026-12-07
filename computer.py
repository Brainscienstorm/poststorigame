"""Local computer players. All moves go through the same rules as human moves."""
from random import Random

import game as rules


PRESETS = {
    'Cindy': 1, 'Christian': 1, 'Ludvig': 1,
    'Mark': 2, 'Mary': 2, 'Silvia': 2,
    'Jordan': 3, 'Jared': 3, 'Quinn': 3,
}


def card_value(game, player, card, *, incoming=False):
    info = game['cards'][card]
    similar = [c for c in rules.hand(game, player)
               if c != card and game['cards'][c] == info]
    if similar:
        return 1
    pile = info['pile']
    if pile == rules.GENERAL:
        return 5
    if rules.field_complete(game, pile):
        return 0
    other = any(game['cards'][c]['pile'] == pile and c != card and c not in similar
                for c in rules.hand(game, player))
    return 4 if other or incoming else 3


def build_value(game, player, placements, difficulty):
    cards = [card for _, card in placements if card in rules.hand(game, player)]
    value = sum(card_value(game, player, card) for card in cards)
    style = game['players'][player].get('computer_style', 0)
    share = len(cards)
    fairness = max(0, -style) * abs(share - 2) * 2
    leverage = max(0, style) * (share - 2) * 1.6
    return share * (4 if difficulty == 3 else 3) - value * .35 - fairness + leverage


def available_build(game, player, key):
    return (next(rules.build_sets(game, key, player), None) is not None
            or bool(rules.build_partners(game, key, player)))


def choose_action(game, player, difficulty, random):
    available = rules.controls(game)
    if not available['roll']:
        return 'roll', None
    if game['phase'] == 'dice':
        return 'dice_continue', None
    if (not available['build'] and game.get('computer_build_turn') != game['turn']
            and any(available_build(game, player, key) for key in rules.project_keys(game))):
        if difficulty > 1 or available['draw'] or random.random() < .8:
            return 'build', None
    if difficulty > 1 and not available['trade'] and game.get('computer_trade_turn') != game['turn']:
        options = [option[1] for _, option in rules.trade_options(game, player, True)
                   if option[0] == 'request_skill']
        if options:
            requested = max(options, key=lambda card: card_value(game, player, card, incoming=True))
            value = card_value(game, player, requested, incoming=True)
            worst = min((card_value(game, player, card) for card in rules.hand(game, player)), default=99)
            if value >= 4 and (value > worst or rules.can_buy_skill(game, player)):
                return 'trade', None
    return ('draw', None) if not available['draw'] else ('pass', None)


def sale_value(game, seller, kind, item, difficulty):
    style = game['players'][seller].get('computer_style', 0)
    if kind == 'star':
        return max(1, difficulty + 2 + style)
    return max(1, card_value(game, seller, item) - (3 - difficulty) + style)


def option_score(game, player, option, difficulty):
    action, *args = option
    style = game['players'][player].get('computer_style', 0)
    if action == 'make_room_random':
        return 8 - card_value(game, player, args[2])
    if action == 'keep':
        return card_value(game, player, args[1], incoming=True)
    if action == 'request_skill':
        return card_value(game, player, args[0], incoming=True)
    if action == 'consent':
        return 4 - card_value(game, player, args[2])
    if action == 'price_skill_or_star':
        return 1
    if action == 'exchange':
        return 3 - card_value(game, player, args[1])
    if action == 'build_target':
        return 8 if available_build(game, player, args[0]) else -30
    if action == 'build_partner':
        return 4
    if action in ('build_offer', 'send_build_counter'):
        return 5 + build_value(game, player, args[1], difficulty)
    if action in ('build_do', 'build_counter_do'):
        return build_value(game, player, args[1], difficulty) - max(0, style) * 1.5
    if action == 'build_counter':
        alternate = rules.build_counter_sets(game, args[0], args[1], args[2])
        return max(build_value(game, player, row, difficulty) for row in alternate) - 1 + style * .5
    if action == 'trade_do':
        _, _, incoming, outgoing = args
        return 5 if outgoing is None else card_value(game, player, incoming, incoming=True) - card_value(game, player, outgoing) - style
    if action == 'purchase_do':
        buyer, seller, kind, item, price, *_ = args
        if player == seller:
            return price - sale_value(game, seller, kind, item, difficulty)
        value = card_value(game, buyer, item, incoming=True) if kind == 'skill' else difficulty + 3
        return value - price - style
    if action == 'purchase_counter_price':
        buyer, seller, kind, item, price = args
        desired = sale_value(game, seller, kind, item, difficulty)
        return 1 if price < desired <= game['players'][buyer]['coins'] else -2
    if action == 'purchase_build':
        buyer, seller, _, item, price = args
        alternatives = rules.purchase_build_sets(game, buyer, seller, item)
        return max((build_value(game, seller, placements, difficulty) - price / 2 - style
                    for _, placements in alternatives), default=-10)
    if action in ('send_purchase_build', 'purchase_build_do'):
        return 4 + build_value(game, player, args[-1], difficulty)
    if action in ('send_purchase', 'send_counter_price', 'transfer'):
        return 5
    if action in ('trade_decline', 'build_decline', 'build_counter_decline', 'skip'):
        return -.2
    return -50


def choose_price(game, option, difficulty):
    action, buyer, seller, kind, item, *extra = option
    balance = game['players'][buyer]['coins']
    if action == 'send_counter_price':
        return min(balance, max(extra[0] + 1, sale_value(game, seller, kind, item, difficulty)))
    value = card_value(game, buyer, item, incoming=True) if kind == 'skill' else 3
    style = game['players'][buyer].get('computer_style', 0)
    return max(1, min(balance, value - (1 if difficulty == 3 else 0) - style))


def computer_move(game):
    """Describe the next move without applying it, so the board can show the choice."""
    if game['phase'] == 'finished':
        return None
    pending = game['prompt']
    player = pending.get('actor', game['active']) if pending else game['active']
    difficulty = game['players'][player].get('computer')
    if not difficulty:
        return None
    random = Random(f"{game['seed']}:cpu:{game['turn']}:{game.get('revision', 0)}")
    move = {'player': player}
    if pending:
        variance = {1: .8, 2: .25, 3: 0}[difficulty]
        index = max(range(len(pending['options'])), key=lambda i:
                    (-100 if pending['options'][i][0] in ('Back', 'Back to projects')
                     else option_score(game, player, pending['options'][i][1], difficulty))
                    + random.random() * variance)
        label, option = pending['options'][index]
        price = (choose_price(game, option, difficulty)
                 if pending.get('price') and option[0] in ('send_purchase', 'send_counter_price') else None)
        return dict(move, action='choose', index=index, label=label, price=price)
    action, _ = choose_action(game, player, difficulty, random)
    return dict(move, action=action)


def apply_computer_move(game, move):
    action = move['action']
    if action in ('build', 'trade'):
        game[f'computer_{action}_turn'] = game['turn']
    start = len(game['history'])
    rules.command(game, action, index=move.get('index'), price=move.get('price'))
    return [entry['text'] for entry in game['history'][start:] if entry['kind'] != 'info']
