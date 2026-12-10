"""Local computer players. All moves go through the same rules as human moves."""
from random import Random

import game as rules
import economy


PRESETS = {
    'Cindy': 1, 'Christian': 1, 'Ludwig': 1,
    'Mark': 2, 'Mary': 2, 'Silvia': 2,
    'Jordan': 3, 'Jared': 3, 'Quinn': 3,
}

GOALS = {
    'Cindy': 'coins', 'Mary': 'coins', 'Jared': 'coins',
    'Christian': 'net_worth', 'Mark': 'net_worth', 'Quinn': 'net_worth',
    'Ludwig': 'terms', 'Silvia': 'terms', 'Jordan': 'terms',
}
DESCRIPTIONS = {
    'Cindy': 'I like a good deal that leaves me with coins to spare.',
    'Christian': 'I look for the skill I’m missing so I can build and earn stars.',
    'Ludwig': 'If I like your offer, I might still ask if you can make it a little better.',
    'Mark': 'I look for trades that help me build my next project and grow what I own.',
    'Mary': 'I’ll spend on a good deal, but I keep some coins ready for my next move.',
    'Silvia': 'I look at what we can each build after a trade and use that to bargain.',
    'Jordan': 'I figure out how much you need what I have before I name my price.',
    'Jared': 'I watch what’s coming due and decide when it pays to spend or keep my coins.',
    'Quinn': 'I look at what everyone owns and what could go wrong before I buy or build.',
}
PORTRAITS = {name: ((5, 50, 95)[index % 3], (2, 47, 93)[index // 3])
             for index, name in enumerate(PRESETS)}


def goal(game, player):
    return GOALS.get(game['players'][player]['name'])


def style_for(game, player):
    return game['players'][player].get('computer_style', 0)


def forecast_rounds(game, difficulty, *, selling=False):
    total = len(game['fields']) * rules.projects_per_industry(game)
    complete = sum(all(slots) for slots in game['projects'].values())
    baseline = {4: 8, 8: 16, 12: 32, 16: 64}.get(total, total * 2)
    factor = (1 if selling else 1.25) if difficulty == 1 else 1.125 if difficulty == 2 else (1.25 if selling else 1)
    return max(1, baseline * factor * (total - complete) / total)


def star_rate(game, item):
    if isinstance(item, str):
        return 1
    return 2 if game['cards'][item[1]]['pile'] == rules.GENERAL else 1


def asset_items(kind, item):
    if kind == 'stake':
        return [[item[0], card] for card in item[1]]
    return [item]


def forecast_asset_income(game, player, key, rate, rounds, difficulty):
    income = rate * rounds
    if difficulty > 1 and game.get('tax_season'):
        cash = game['players'][player]['coins']
        income -= rules.tax_on_coins(cash + int(income)) - rules.tax_on_coins(cash)
    if difficulty == 3:
        event_squares = sum(rules.board_square(game, i) == 'Life Event Card' for i in range(len(rules.BOARD)))
        draws_per_round = len(rules.active_players(game)) * event_squares / len(rules.BOARD)
        # Industry gains and expenses offset one another on average.
        income -= rounds * draws_per_round / len(rules.EVENTS)
        if len(rules.owners(game['projects'].get(key, []))) > 1:
            transfers = sum(event in ('mine', 'yours') for event in rules.EVENTS)
            exposure = rounds * draws_per_round * transfers / len(rules.EVENTS)
            income /= 1 + exposure / 2
    return max(0, income)


def asset_value(game, player, kind, item, difficulty, *, selling=False):
    profile = goal(game, player)
    style = style_for(game, player)
    items = asset_items(kind, item)
    rounds = forecast_rounds(game, difficulty, selling=selling)
    stars, _ = rules.star_income_counts(game)
    estimate = 0
    for asset in items:
        rate = star_rate(game, asset)
        key = asset if isinstance(asset, str) else asset[0]
        forecast = forecast_asset_income(game, player, key, rate, rounds, difficulty)
        # Future income is uncertain, and the final result also values ownership.
        value = .45 * forecast + .55 * rules.PROPERTY_VALUE_ROUNDS * rate
        if difficulty == 3:
            owners = rules.owners(game['projects'].get(key, []))
            if not selling and owners and max(stars[owner] for owner in owners) > stars[player] + 2:
                value += 1
        estimate += value
    preference = -1 if profile == 'coins' else 1 if profile == 'net_worth' else 0
    bargaining = int(profile == 'terms' and selling)
    return max(1, round(estimate + preference + bargaining + (style if selling else -style)))


def star_buy_value(game, player, item, difficulty):
    return asset_value(game, player, 'star', item, difficulty)


def cash_reserve(game, player, difficulty):
    if not game.get('real_world_costs'):
        return 0
    reserve = difficulty if goal(game, player) == 'coins' else 0
    if difficulty > 1:
        upcoming = sum(economy.schedule_for(loan)[0][0] for loan in game.get('loans', [])
                       if loan['borrower'] == player and loan['due'] <= game['round'] + 1)
        reserve = max(reserve, upcoming)
    return reserve


def repeated_offer(game, buyer, seller, kind, item, price):
    prior = game.get('rejected_offers', {}).get(repr([buyer, seller, kind, item]))
    if not prior or price > prior['price']:
        return False
    cash = game['players'][seller]['coins']
    debt = economy.balances(game, seller)[0]
    return not (style_for(game, buyer) > 0 and (cash < prior['cash'] or debt > prior['debt'])
                and cash < debt)


def purchase_bid(game, buyer, seller, kind, item, difficulty, *, counter=False):
    balance = game['players'][buyer]['coins'] - cash_reserve(game, buyer, difficulty)
    value = (incoming_skill_value(game, buyer, item, difficulty) - style_for(game, buyer) if kind == 'skill'
             else asset_value(game, buyer, kind, item, difficulty))
    if counter:
        return max(1, min(balance, value))
    concession = 1 + int(difficulty == 3) + int(goal(game, buyer) == 'terms')
    if kind != 'skill':
        value = min(round(value * .8), max(1, balance * 2 // 3))
    return max(1, min(balance, value - concession))


def current_skill_progress(game, cards, field):
    specialized = {rules.skill(game, card) for card in cards if game['cards'][card]['pile'] == field}
    general = {rules.skill(game, card) for card in cards if game['cards'][card]['pile'] == rules.GENERAL}
    return min(2, len(specialized)) + len(general)


def incoming_skill_value(game, player, card, difficulty):
    value = card_value(game, player, card, incoming=True)
    if difficulty == 1 or value <= 1:
        return value
    hand = rules.hand(game, player)
    fields = {key.split('|')[0] for key in rules.project_keys(game)}
    if any(current_skill_progress(game, [*hand, card], field) == rules.PROJECT_SIZE
           and current_skill_progress(game, hand, field) < rules.PROJECT_SIZE for field in fields):
        value += 1 + int(difficulty == 3)
    return value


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
    style = style_for(game, player)
    share = len(cards)
    fairness = max(0, -style) * abs(share - 2) * 2
    leverage = max(0, style) * (share - 2) * 1.6
    score = share * (4 if difficulty == 3 else 3) - value * .35 - fairness + leverage
    profile = goal(game, player)
    if profile == 'net_worth':
        general = sum(game['cards'][card]['pile'] == rules.GENERAL for card in cards)
        score += general * (1 + .25 * difficulty)
    elif profile == 'coins' and game.get('real_world_costs'):
        cost = 10 if share == rules.PROJECT_SIZE else share * 2
        cash = game['players'][player]['coins']
        score -= max(0, cost + cash_reserve(game, player, difficulty) - cash) * .35
    elif profile == 'terms' and share != rules.PROJECT_SIZE:
        score += (share - 2) * .75
    if difficulty > 1 and share < rules.PROJECT_SIZE:
        stars, _ = rules.star_income_counts(game)
        score += max(0, -style) * (1 if share == 2 else 0)
        if profile == 'net_worth':
            score += min(2, stars[player] / 4) * (share - 1)
        if difficulty == 3:
            partner = next((p for p in rules.active_players(game) if p != player
                            and any(card in rules.hand(game, p) for _, card in placements)), None)
            if partner is not None and style > 0 and stars[partner] > stars[player]:
                score -= 1 + int(share == 1)
            remaining = len(game['fields']) * rules.projects_per_industry(game) - sum(all(row) for row in game['projects'].values())
            if remaining == 1 and profile == 'coins' and game.get('real_world_costs'):
                score += 1 if game['players'][player]['coins'] >= max(p['coins'] for p in game['players']) else -2
    return score


def available_build(game, player, key):
    return (next(rules.build_sets(game, key, player), None) is not None
            or bool(rules.build_partners(game, key, player)))


def best_build_value(game, player, key, difficulty, partners):
    return max((build_value(game, player, placements, difficulty)
                for partner in partners
                for placements in rules.build_sets(game, key, player, partner)), default=-30)


def construction_finances(game, player):
    plan = game['financing']
    cost = plan['charges'][plan['index']][1]
    cash = economy.cash_after_offers(game, player)
    stars, general_stars = rules.star_income_counts(game)
    hand = rules.hand(game, player)
    committed = sum(card in hand for _, card in plan['placements'])
    income = 1 + stars[player] + general_stars[player] + committed
    income += sum(game['cards'][card]['pile'] == rules.GENERAL for card in hand)
    payments = sum(economy.schedule_for(loan)[0][0] for loan in game.get('loans', []) + plan['loans']
                   if loan['borrower'] == player)
    return cost - cash, income - payments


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
    if not available['trade'] and game.get('computer_trade_turn') != game['turn']:
        legal_options = rules.trade_options(game, player, True)
        options = [option[1] for _, option in legal_options
                   if option[0] == 'request_skill']
        if options:
            value = max(incoming_skill_value(game, player, card, difficulty) for card in options)
            worst = min((card_value(game, player, card) for card in rules.hand(game, player)), default=99)
            if value >= (5 if difficulty == 1 else 4) and (value > worst or rules.can_buy_skill(game, player)):
                return 'trade', None
        if any(option[0] in ('price_skill_or_star', 'buyout_menu') and option[3] in ('star', 'stake')
               and option_score(game, player, option, difficulty) >= 2 for _, option in legal_options):
            return 'trade', None
    return ('draw', None) if not available['draw'] else ('pass', None)


def sale_value(game, seller, kind, item, difficulty):
    style = style_for(game, seller)
    profile = goal(game, seller)
    if kind in ('star', 'stake'):
        return asset_value(game, seller, kind, item, difficulty, selling=True)
    return max(1, card_value(game, seller, item) - (3 - difficulty) + style)


def counter_target(game, seller, kind, item, difficulty):
    return sale_value(game, seller, kind, item, difficulty)


def option_score(game, player, option, difficulty):
    action, *args = option
    style = style_for(game, player)
    profile = goal(game, player)
    if action.startswith('economy_'):
        return economy_score(game, player, action, args, style)
    if action == 'make_room_random':
        return 8 - card_value(game, player, args[2])
    if action == 'keep':
        return card_value(game, player, args[1], incoming=True)
    if action == 'request_skill':
        return incoming_skill_value(game, player, args[0], difficulty)
    if action == 'consent':
        _, other, outgoing, _ = args
        score = 4 - card_value(game, player, outgoing)
        if difficulty > 1:
            benefit = incoming_skill_value(game, other, outgoing, difficulty)
            if benefit > 5:
                score += .35 * max(0, -style)
                if difficulty == 3 and style >= 0:
                    score -= 1 + style * .5
        return score
    if action in ('price_skill_or_star', 'buyout_menu'):
        buyer, seller, kind, item = args
        bid = purchase_bid(game, buyer, seller, kind, item, difficulty)
        if repeated_offer(game, buyer, seller, kind, item, bid):
            return -25
        if kind in ('star', 'stake'):
            budget = game['players'][player]['coins'] - cash_reserve(game, player, difficulty)
            value = min(budget, asset_value(game, player, kind, item, difficulty))
            return value * .65 - int(kind == 'stake') if value >= 2 else -2
        return 1
    if action == 'exchange':
        return 3 - card_value(game, player, args[1])
    if action == 'build_target':
        key = args[0]
        if difficulty == 1:
            return 8 if available_build(game, player, key) else -30
        return best_build_value(game, player, key, difficulty, [None, *rules.build_partners(game, key, player)])
    if action == 'build_partner':
        key, partner = args
        return 4 if difficulty == 1 else best_build_value(game, player, key, difficulty, [partner])
    if action in ('build_offer', 'send_build_counter'):
        return 5 + build_value(game, player, args[1], difficulty)
    if action in ('build_do', 'build_counter_do'):
        return build_value(game, player, args[1], difficulty) - max(0, style) * 1.5
    if action == 'build_counter':
        alternate = rules.build_counter_sets(game, args[0], args[1], args[2])
        return max(build_value(game, player, row, difficulty) for row in alternate) - 1 + style * .5 + .75 * (profile == 'terms')
    if action == 'trade_do':
        partner, _, incoming, outgoing = args
        if outgoing is None:
            return 5
        value = incoming_skill_value(game, player, incoming, difficulty) - card_value(game, player, outgoing)
        if difficulty > 1:
            other_benefit = incoming_skill_value(game, partner, outgoing, difficulty) - card_value(game, partner, incoming)
            value += max(0, -style) * max(0, other_benefit) * .3
            if difficulty == 3 and style >= 0 and other_benefit > 1:
                value -= other_benefit * (.6 + .25 * style)
        return value - style
    if action == 'purchase_do':
        buyer, seller, kind, item, price, *_ = args
        if player == seller:
            return price - sale_value(game, seller, kind, item, difficulty)
        reserve = cash_reserve(game, buyer, difficulty)
        shortfall = max(0, reserve + price - game['players'][buyer]['coins'])
        if kind == 'skill':
            return incoming_skill_value(game, buyer, item, difficulty) - price - style - shortfall
        return asset_value(game, buyer, kind, item, difficulty) - price - shortfall
    if action == 'purchase_counter_price':
        buyer, seller, kind, item, price = args
        desired = counter_target(game, seller, kind, item, difficulty)
        if not price < desired <= game['players'][buyer]['coins']:
            return -2
        return 1 + .75 * (profile == 'terms')
    if action == 'purchase_build':
        buyer, seller, _, item, price = args
        alternatives = rules.purchase_build_sets(game, buyer, seller, item)
        return max((build_value(game, seller, placements, difficulty) - price / 2 - style
                    for _, placements in alternatives), default=-10)
    if action in ('send_purchase_build', 'purchase_build_do'):
        return 4 + build_value(game, player, args[-1], difficulty)
    if action == 'send_purchase':
        buyer, seller, kind, item = args
        price = purchase_bid(game, buyer, seller, kind, item, difficulty)
        return -25 if repeated_offer(game, buyer, seller, kind, item, price) else 5
    if action == 'ask_buyout_price':
        return 2 if profile == 'terms' else 0
    if action == 'draft_buyout_quote':
        return 4
    if action == 'draft_buyer_counter':
        buyer, seller, kind, item, ask = args
        value = purchase_bid(game, buyer, seller, kind, item, difficulty, counter=True)
        return 1 if value < ask and not repeated_offer(game, buyer, seller, kind, item, value) else -25
    if action in ('send_counter_price', 'send_buyout_quote', 'send_buyer_counter', 'transfer'):
        return 5
    if action in ('trade_decline', 'decline_purchase', 'build_decline', 'build_counter_decline', 'skip'):
        return -.2
    return -50


def economy_score(game, player, action, args, style):
    profile = goal(game, player)
    if action == 'economy_bank_collateral':
        return 5 if game.get('life_bill') else -50
    if action in ('economy_bank_terms', 'economy_bank_fund'):
        return 5
    if action == 'economy_bank_contract':
        return 7 - args[-1] * .2 - (args[-2] * args[-1] - 10) * .25
    if action in ('economy_bill_sale', 'economy_bill_price', 'economy_bill_offer'):
        return 4
    if action == 'economy_bill_buy':
        key, card, _, amount = args
        return star_buy_value(game, player, [key, card], game['players'][player]['computer']) - amount
    if action in ('economy_bill_leave', 'economy_bill_leave_confirm'):
        return -5
    if action == 'economy_cash':
        return 10
    if action in ('economy_agree', 'economy_bank_review'):
        lender, principal, rounds, payment = args
        if lender == economy.BANK:
            shortfall, income = construction_finances(game, player)
            cushion = principal - shortfall + max(0, income)
            fee_weight = .5 if profile == 'coins' else 1 / 3
            return 8 - (rounds * payment - principal) * fee_weight - max(0, payment - cushion) * 3
        return 7 - (rounds * payment - principal) * .8
    if action == 'economy_peer':
        if game.get('life_bill'):
            return 6
        if not game.get('financing'):
            return -50
        shortfall, income = construction_finances(game, player)
        if shortfall <= 0 or economy.lending_limit(game, args[0]) < shortfall:
            return -20
        return 8 - shortfall * .18 - style - max(0, 2 - income)
    if action in ('economy_send_peer', 'economy_peer_send', 'economy_peer_review'):
        if not (game.get('financing') or game.get('life_bill')) and player == economy.draft_borrower(game):
            return -120
        return 5
    if action == 'economy_peer_agree':
        lender, (amount, fee, rounds) = args
        if player == lender:
            spare = game['players'][player]['coins'] - amount
            reserve = cash_reserve(game, player, game['players'][player]['computer'])
            return 5 + fee - rounds * .25 - style * .5 - 2 * max(0, reserve - spare)
        if game.get('life_bill'):
            return 6 - fee * .5
        if not game.get('financing'):
            return -25
        shortfall, income = construction_finances(game, player)
        if amount < shortfall:
            return -25
        payment = (amount + fee + rounds - 1) // rounds
        return 8 - fee - max(0, payment - income) * 2
    if action == 'economy_counter_draft':
        _, (_, fee, rounds) = args
        bargaining = 3 if profile == 'terms' and fee == 1 else 0
        return 3 + style + bargaining + .25 * min(rounds, 5)
    if action == 'economy_take_star':
        return 5
    if action == 'economy_offer':
        _, principal, rounds, payment, counter = args
        interest = rounds * payment - principal
        desired = 1 if counter else 2 + style
        return 6 - abs(interest - desired) - payment * .15
    if action == 'economy_counter':
        return 3
    if action in ('economy_extension', 'economy_extend'):
        return 6 - (args[0] if args else 0) - max(0, style)
    if action == 'economy_extension_offer':
        return 2 + style + args[0] * .1
    if action in ('economy_bid', 'economy_priority_buy'):
        auction = game['auction']
        difficulty = game['players'][player]['computer']
        key = auction['star']['key']
        value = sum(star_buy_value(game, player, [key, slot['card']], difficulty)
                    for slot in economy.lot_slots(game, auction['star']))
        amount = args[0] if args else auction['amount'] + 1
        reserve = cash_reserve(game, player, difficulty)
        return value - amount - max(0, amount + reserve - game['players'][player]['coins'])
    if action in ('economy_pass_bid', 'economy_priority_pass', 'economy_finance_back'):
        return .5
    return -20


def choose_price(game, option, difficulty):
    action, buyer, seller, kind, item, *extra = option
    balance = game['players'][buyer]['coins']
    if action == 'send_buyout_quote':
        return counter_target(game, seller, kind, item, difficulty)
    if action == 'send_counter_price':
        return min(balance, max(extra[0] + 1, counter_target(game, seller, kind, item, difficulty)))
    return purchase_bid(game, buyer, seller, kind, item, difficulty, counter=action == 'send_buyer_counter')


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
        price = None
        if option[0] == 'economy_bid':
            price = pending['price']['minimum']
        elif option[0] == 'economy_bill_offer':
            key, card, buyer = option[1:]
            bill = game['life_bill']
            shortage = bill['amount'] - game['players'][player]['coins']
            estimate = round(star_buy_value(game, buyer, [key, card], difficulty))
            price = min(pending['price']['maximum'], max(1, min(shortage, estimate)))
        elif pending.get('price') and option[0] in ('send_purchase', 'send_counter_price', 'send_buyout_quote', 'send_buyer_counter'):
            price = choose_price(game, option, difficulty)
        move = dict(move, action='choose', index=index, label=label, price=price)
        if option[0] == 'economy_peer_review':
            form = pending['loan_form']
            counter_price = max(1, style_for(game, player) + int(goal(game, player) == 'terms'))
            fee = form['fee'] + (counter_price if option[2] else 0)
            rounds = form['rounds']
            if game.get('financing') and not option[2]:
                _, income = construction_finances(game, player)
                capacity = max(1, income)
                rounds = max(1, min(5, (form['amount'] + fee + capacity - 1) // capacity))
            move['loan_terms'] = [form['amount'], fee, rounds]
        return move
    action, _ = choose_action(game, player, difficulty, random)
    return dict(move, action=action)


def apply_computer_move(game, move):
    action = move['action']
    if action in ('build', 'trade'):
        game[f'computer_{action}_turn'] = game['turn']
    start = len(game['history'])
    rules.command(game, action, index=move.get('index'), price=move.get('price'), loan_terms=move.get('loan_terms'))
    return [entry['text'] for entry in game['history'][start:] if entry['kind'] != 'info']
