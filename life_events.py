"""Life Event deck and the choices made while resolving its cards."""
from collections import Counter

import economy
import game as rules
import star_finances


PROJECT_EVENTS = {
    'minor_maintenance': ('Minor Maintenance', -1, False),
    'major_maintenance': ('Major Maintenance', -3, False),
    'catastrophic_maintenance': ('Catastrophic Maintenance', -3, True),
    'productivity': ('Productivity Boost', 1, False),
    'consumption': ('Consumption Boom', 3, False),
    'economic_boost': ('Economic Boost', 3, True),
}
TITLES = {
    'skill_bill': 'Skill Expense', 'skill_bonus': 'Skill Bonus',
    'tax_refund': 'Tax Refund', 'city_tax': 'City Taxes',
    'take_star': 'Take One Star', 'give_star': 'Give One Star',
    'project_grant': 'Project Grant',
}
DECK = (
    'skill_bill', 'skill_bill', 'skill_bonus', 'skill_bonus',
    'minor_maintenance', 'minor_maintenance', 'major_maintenance', 'major_maintenance',
    'catastrophic_maintenance', 'productivity', 'productivity', 'consumption', 'consumption',
    'economic_boost', 'tax_refund', 'tax_refund', 'city_tax', 'city_tax',
    'take_star', 'give_star', 'project_grant', 'project_grant',
)


def upgrade_deck(game):
    if not game.get('life_deck') and not game.get('event'):
        game.update(life_deck=1, deck=list(range(len(DECK))), discard=[])
        rules.rng(game).shuffle(game['deck'])


def completed_projects(game):
    return {key: slots for key, slots in game['projects'].items() if all(slots)}


def grant_options(game, player):
    hand = rules.hand(game, player)
    choices = []
    for key in rules.project_keys(game):
        if next(rules.build_sets(game, key, player), None):
            continue
        field = key.split('|')[0]
        seen = set()
        for pile in (field, rules.GENERAL):
            for card in game['piles'][pile]:
                skill = rules.skill(game, card)
                if skill in seen:
                    continue
                hand.append(card)
                try:
                    sets = list(rules.build_sets(game, key, player, required=card))
                finally:
                    hand.pop()
                if sets:
                    seen.add(skill)
                    protected = [{owned for _, owned in placements} for placements in sets]
                    returns = [owned for owned in hand if any(owned not in group for group in protected)]
                    choices.append((key, card, returns))
    return choices


def star_choices(game, kind, player):
    active = set(rules.active_players(game))
    choices = []
    for key, slots in completed_projects(game).items():
        founders = {slot['contributor'] for slot in slots} & active
        if player not in founders:
            continue
        partners = (founders & rules.owners(slots)) - {player}
        for slot in slots:
            if economy.pledged(game, slot['card']):
                continue
            if kind == 'take_star' and slot['owner'] in partners:
                choices.append((key, slot['card'], player))
            elif kind == 'give_star' and slot['owner'] == player:
                choices.extend((key, slot['card'], partner) for partner in sorted(partners))
    return choices


def options(game, kind):
    player = game['active']
    projects = completed_projects(game)
    if kind in PROJECT_EVENTS:
        active = set(rules.active_players(game))
        return sorted({key.split('|')[0] for key, slots in projects.items() if rules.owners(slots) & active})
    if kind in ('skill_bill', 'skill_bonus'):
        return sorted({rules.skill(game, slot['card']) for slots in projects.values()
                       for slot in slots if slot['owner'] in rules.active_players(game)})
    if kind == 'project_grant':
        return grant_options(game, player)
    if kind in ('take_star', 'give_star'):
        return star_choices(game, kind, player)
    if kind == 'city_tax':
        # Give players a way to cover the bill before City Taxes can be drawn.
        return game['players'][player]['coins'] >= 10 or bool(economy.available_stars(game, player))
    return kind == 'tax_refund'


def draw(game, force=None):
    upgrade_deck(game)
    eligibility = {kind: options(game, kind) for kind in dict.fromkeys(DECK)}
    if force is not None:
        rules.require(eligibility.get(force), 'That Life Event has no eligible target.')
    eligible = [card for card in game['deck'] if eligibility[DECK[card]] and (force is None or DECK[card] == force)]
    if not eligible:
        game['deck'].extend(game['discard'])
        game['discard'].clear()
        rules.rng(game).shuffle(game['deck'])
        eligible = [card for card in game['deck'] if eligibility[DECK[card]] and (force is None or DECK[card] == force)]
    if not eligible:
        return
    event_id = eligible[0]
    game['metrics']['ineligible'] += game['deck'].index(event_id)
    game['deck'].remove(event_id)
    kind = DECK[event_id]
    player = game['active']
    if kind in PROJECT_EVENTS:
        title, amount, all_fields = PROJECT_EVENTS[kind]
        field = None if all_fields else rules.rng(game).choice(eligibility[kind])
        if field:
            title = f'{title} · {field}'
    else:
        title = TITLES[kind]
    game['event'] = dict(id=event_id, title=title, history_index=len(game['history']))
    rules.log(game, f'{rules.name(game, player)} drew a Life Event Card.', 'event')
    game['queue'].insert(0, ['event_done'])
    if kind in PROJECT_EVENTS:
        project_effect(game, field, amount, title)
    elif kind in ('skill_bill', 'skill_bonus'):
        skill_effect(game, kind, rules.rng(game).choice(eligibility[kind]))
    elif kind == 'tax_refund':
        economy.pay(game, economy.BANK, player, 10, title)
    elif kind == 'city_tax':
        game['queue'].insert(0, ['life_bill', player, 10, title, []])
    elif kind == 'project_grant':
        rules.prompt(game, title, [
            [f'{rules.project_name(key)} · {rules.card_label(game, card)}',
             ['life_grant', player, card, returns]] for key, card, returns in eligibility[kind]
        ], 'Choose the missing skill for one project.')
    else:
        rules.prompt(game, title, [
            [f'{rules.project_name(key)} · {rules.card_label(game, card)} · {rules.name(game, recipient)}',
             ['life_star', key, card, recipient]] for key, card, recipient in eligibility[kind]
        ], 'Choose one star in a project you co-founded.')


def project_effect(game, field, amount, title):
    owned = {player: [] for player in rules.active_players(game)}
    for key, slots in completed_projects(game).items():
        if field is None or key.split('|')[0] == field:
            for slot in slots:
                if slot['owner'] in owned:
                    owned[slot['owner']].append([key, slot['card']])
    bills = []
    for player in rules.order(game, owned):
        stars = owned[player]
        if not stars:
            continue
        if amount < 0:
            bills.append(['life_bill', player, -amount * len(stars), title, stars])
        else:
            economy.pay(game, economy.BANK, player, amount * len(stars), title)
            for key, card in stars:
                star_finances.record(game, economy.find_slot(game, dict(key=key, card=card)),
                                     'Life Event Income', amount, title)
    game['queue'][0:0] = bills


def skill_effect(game, kind, skill):
    counts = Counter(slot['owner'] for slots in completed_projects(game).values() for slot in slots
                     if rules.skill(game, slot['card']) == skill)
    people = [p for p in rules.order(game, rules.active_players(game)) if counts[p]]
    if kind == 'skill_bill':
        game['queue'][0:0] = [['life_bill', p, 1, skill, []] for p in people]
    else:
        for player in people:
            economy.pay(game, economy.BANK, player, 1, skill)


def apply(game, action, args, price):
    if action == 'life_grant':
        player, card, returns = args
        if len(rules.hand(game, player)) == rules.CAP:
            rules.prompt(game, 'Make room for the grant', [
                [rules.card_label(game, owned), ['life_grant_receive', player, card, owned]]
                for owned in returns
            ], 'Return a skill you do not need for this project.', actor=player)
        else:
            apply(game, 'life_grant_receive', [player, card, None], price)
    elif action == 'life_grant_receive':
        player, card, returned = args
        if returned is not None:
            rules.hand(game, player).remove(returned)
            rules.return_card(game, returned)
        game['piles'][game['cards'][card]['pile']].remove(card)
        rules.receive(game, player, card)
    elif action == 'life_star':
        key, card, recipient = args
        slot = economy.find_slot(game, dict(key=key, card=card))
        owner = rules.name(game, slot['owner'])
        star_finances.transfer(game, slot, recipient, 'Life Event transfer')
        rules.log(game, f'{owner} gave one star to {rules.name(game, recipient)} in {rules.project_name(key)}.', 'stars')
